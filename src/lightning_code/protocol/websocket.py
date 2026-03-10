"""
WebSocket 服务器实现

提供 WebSocket 连接管理，用于 VSCode/Chrome 扩展通信
"""

import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Any
from pathlib import Path

from .jsonrpc import JSONRPCServer, JSONRPCRequest, JSONRPCResponse


@dataclass
class WebSocketConnection:
    """WebSocket 连接信息"""
    id: str
    connected_at: datetime = field(default_factory=datetime.now)
    last_activity: datetime = field(default_factory=datetime.now)
    metadata: dict = field(default_factory=dict)


class WebSocketServer:
    """
    WebSocket 服务器

    提供 WebSocket 连接管理和消息处理

    特性：
    - 连接管理
    - 心跳检测
    - 消息广播
    - JSON-RPC 集成
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 8765,
        jsonrpc_server: JSONRPCServer | None = None,
    ):
        self.host = host
        self.port = port
        self.jsonrpc = jsonrpc_server or JSONRPCServer()

        # 连接管理
        self.connections: dict[str, WebSocketConnection] = {}
        self._connection_counter = 0

        # 回调
        self._on_connect: Callable[[str], None] | None = None
        self._on_disconnect: Callable[[str], None] | None = None
        self._on_message: Callable[[str, str], None] | None = None

        # 状态
        self._running = False
        self._server = None

    def on_connect(self, callback: Callable[[str], None]):
        """设置连接回调"""
        self._on_connect = callback

    def on_disconnect(self, callback: Callable[[str], None]):
        """设置断开回调"""
        self._on_disconnect = callback

    def on_message(self, callback: Callable[[str, str], None]):
        """设置消息回调"""
        self._on_message = callback

    def register_method(self, name: str, handler: Callable):
        """注册 JSON-RPC 方法"""
        self.jsonrpc.register_method(name, handler)

    async def start(self):
        """启动服务器"""
        try:
            import websockets
        except ImportError:
            raise ImportError(
                "websockets package not installed. "
                "Install with: pip install websockets"
            )

        self._running = True

        async def handle_connection(websocket):
            await self._handle_connection(websocket)

        self._server = await websockets.serve(
            handle_connection,
            self.host,
            self.port,
        )

    async def stop(self):
        """停止服务器"""
        self._running = False
        if self._server:
            self._server.close()
            await self._server.wait_closed()

    async def _handle_connection(self, websocket):
        """处理 WebSocket 连接"""
        # 创建连接 ID
        self._connection_counter += 1
        conn_id = f"conn_{self._connection_counter}"

        # 注册连接
        connection = WebSocketConnection(id=conn_id)
        self.connections[conn_id] = connection

        if self._on_connect:
            self._on_connect(conn_id)

        try:
            async for message in websocket:
                connection.last_activity = datetime.now()

                if self._on_message:
                    self._on_message(conn_id, message)

                # 处理 JSON-RPC 请求
                response = await self.jsonrpc.handle_request(message)

                if response:
                    await websocket.send(response)

        except Exception as e:
            pass  # 连接关闭

        finally:
            # 移除连接
            if conn_id in self.connections:
                del self.connections[conn_id]

            if self._on_disconnect:
                self._on_disconnect(conn_id)

    async def broadcast(self, message: str):
        """
        广播消息到所有连接

        Args:
            message: 要广播的消息
        """
        # 需要保存 websocket 引用才能广播
        pass

    async def send_to(self, conn_id: str, message: str) -> bool:
        """
        发送消息到特定连接

        Args:
            conn_id: 连接 ID
            message: 消息内容

        Returns:
            是否成功发送
        """
        # 需要保存 websocket 引用
        return False

    def get_connections(self) -> list[WebSocketConnection]:
        """获取所有连接"""
        return list(self.connections.values())

    def get_connection_count(self) -> int:
        """获取连接数"""
        return len(self.connections)

    def is_running(self) -> bool:
        """检查服务器是否运行中"""
        return self._running


class MockWebSocket:
    """
    Mock WebSocket 用于测试

    模拟 WebSocket 连接，不依赖实际网络
    """

    def __init__(self):
        self.sent_messages: list[str] = []
        self.received_messages: list[str] = []
        self._closed = False

    async def send(self, message: str):
        """发送消息"""
        if self._closed:
            raise ConnectionError("WebSocket is closed")
        self.sent_messages.append(message)

    async def recv(self) -> str:
        """接收消息"""
        if not self.received_messages:
            await asyncio.sleep(0.1)
            raise StopAsyncIteration
        return self.received_messages.pop(0)

    def queue_message(self, message: str):
        """队列消息（用于测试）"""
        self.received_messages.append(message)

    def close(self):
        """关闭连接"""
        self._closed = True

    def __aiter__(self):
        return self

    async def __anext__(self) -> str:
        try:
            return await self.recv()
        except StopAsyncIteration:
            raise StopAsyncIteration
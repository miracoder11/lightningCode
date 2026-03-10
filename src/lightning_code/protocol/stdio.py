"""
Stdio 传输实现

通过标准输入/输出进行通信，适用于 CLI 和进程间通信
"""

import asyncio
import json
import sys
from dataclasses import dataclass
from typing import Callable, Any
from pathlib import Path


@dataclass
class StdioConfig:
    """Stdio 配置"""
    input_stream: Any = None      # 默认 sys.stdin
    output_stream: Any = None     # 默认 sys.stdout
    message_separator: str = "\n"  # 消息分隔符
    encoding: str = "utf-8"


class StdioTransport:
    """
    Stdio 传输

    通过标准输入/输出进行 JSON-RPC 通信

    特性：
    - 进程间通信
    - 管道支持
    - 流式处理
    """

    def __init__(
        self,
        config: StdioConfig | None = None,
    ):
        self.config = config or StdioConfig()
        self._input = self.config.input_stream or sys.stdin
        self._output = self.config.output_stream or sys.stdout

        # 消息处理器
        self._message_handler: Callable[[str], str] | None = None

        # 状态
        self._running = False

    def set_message_handler(self, handler: Callable[[str], str]):
        """
        设置消息处理器

        Args:
            handler: 处理函数，接收消息字符串，返回响应字符串
        """
        self._message_handler = handler

    async def start(self):
        """启动传输"""
        self._running = True

        try:
            while self._running:
                message = await self._read_message()

                if message is None:
                    break

                if self._message_handler:
                    response = self._message_handler(message)
                    if response:
                        await self._write_message(response)

        except KeyboardInterrupt:
            pass
        finally:
            self._running = False

    def stop(self):
        """停止传输"""
        self._running = False

    async def _read_message(self) -> str | None:
        """读取消息"""
        try:
            # 使用线程池读取，避免阻塞
            loop = asyncio.get_event_loop()
            line = await loop.run_in_executor(None, self._input.readline)

            if not line:
                return None

            return line.strip()

        except Exception:
            return None

    async def _write_message(self, message: str):
        """写入消息"""
        try:
            self._output.write(message + self.config.message_separator)
            self._output.flush()
        except Exception:
            pass

    def send(self, message: str):
        """
        同步发送消息

        Args:
            message: 消息内容
        """
        self._output.write(message + self.config.message_separator)
        self._output.flush()

    def receive(self) -> str | None:
        """
        同步接收消息

        Returns:
            消息内容或 None
        """
        try:
            line = self._input.readline()
            return line.strip() if line else None
        except Exception:
            return None


class StdioClient:
    """
    Stdio 客户端

    用于与 Stdio 服务器通信的客户端封装

    用法：
        client = StdioClient()
        response = client.request("method", {"param": "value"})
    """

    def __init__(self, transport: StdioTransport | None = None):
        self.transport = transport or StdioTransport()
        self._request_id = 0

    def request(self, method: str, params: dict | None = None) -> dict:
        """
        发送请求

        Args:
            method: 方法名
            params: 参数

        Returns:
            响应结果
        """
        self._request_id += 1

        request = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params or {},
            "id": self._request_id,
        }

        # 发送请求
        self.transport.send(json.dumps(request))

        # 接收响应
        response_line = self.transport.receive()
        if response_line:
            response = json.loads(response_line)
            return response

        return {"error": "No response"}

    def notify(self, method: str, params: dict | None = None):
        """
        发送通知（无响应）

        Args:
            method: 方法名
            params: 参数
        """
        notification = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params or {},
        }

        self.transport.send(json.dumps(notification))
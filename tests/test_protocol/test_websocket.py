"""
WebSocket 测试
"""

import pytest
import asyncio

from lightning_code.protocol.websocket import (
    WebSocketServer,
    WebSocketConnection,
    MockWebSocket,
)
from lightning_code.protocol.jsonrpc import JSONRPCServer


@pytest.fixture
def ws_server():
    """创建 WebSocket 服务器实例"""
    return WebSocketServer(host="localhost", port=8765)


def test_server_initial_state(ws_server):
    """测试初始状态"""
    assert not ws_server.is_running()
    assert len(ws_server.connections) == 0


def test_register_method(ws_server):
    """测试注册方法"""
    ws_server.register_method("test", lambda p: {"ok": True})

    assert "test" in ws_server.jsonrpc.list_methods()


def test_connection_dataclass():
    """测试连接数据类"""
    conn = WebSocketConnection(id="test_conn")

    assert conn.id == "test_conn"
    assert conn.connected_at is not None
    assert conn.metadata == {}


def test_mock_websocket():
    """测试 Mock WebSocket"""
    ws = MockWebSocket()

    ws.queue_message("test message")

    assert len(ws.received_messages) == 1


@pytest.mark.asyncio
async def test_mock_websocket_send():
    """测试 Mock WebSocket 发送"""
    ws = MockWebSocket()

    await ws.send("outgoing message")

    assert "outgoing message" in ws.sent_messages


@pytest.mark.asyncio
async def test_mock_websocket_recv():
    """测试 Mock WebSocket 接收"""
    ws = MockWebSocket()
    ws.queue_message("incoming message")

    msg = await ws.recv()

    assert msg == "incoming message"


def test_mock_websocket_close():
    """测试 Mock WebSocket 关闭"""
    ws = MockWebSocket()
    ws.close()

    assert ws._closed


def test_on_connect_callback(ws_server):
    """测试连接回调"""
    called = []

    ws_server.on_connect(lambda conn_id: called.append(conn_id))

    # 手动触发
    ws_server._on_connect("test_conn")

    assert "test_conn" in called


def test_on_disconnect_callback(ws_server):
    """测试断开回调"""
    called = []

    ws_server.on_disconnect(lambda conn_id: called.append(conn_id))

    ws_server._on_disconnect("test_conn")

    assert "test_conn" in called


def test_on_message_callback(ws_server):
    """测试消息回调"""
    messages = []

    ws_server.on_message(lambda conn_id, msg: messages.append((conn_id, msg)))

    ws_server._on_message("conn_1", "test message")

    assert ("conn_1", "test message") in messages


def test_get_connections(ws_server):
    """测试获取连接列表"""
    ws_server.connections["conn_1"] = WebSocketConnection(id="conn_1")
    ws_server.connections["conn_2"] = WebSocketConnection(id="conn_2")

    connections = ws_server.get_connections()

    assert len(connections) == 2


def test_get_connection_count(ws_server):
    """测试获取连接数"""
    ws_server.connections["conn_1"] = WebSocketConnection(id="conn_1")

    assert ws_server.get_connection_count() == 1


def test_with_custom_jsonrpc():
    """测试使用自定义 JSONRPC 服务器"""
    jsonrpc = JSONRPCServer()
    jsonrpc.register_method("custom", lambda p: "custom result")

    server = WebSocketServer(jsonrpc_server=jsonrpc)

    assert "custom" in server.jsonrpc.list_methods()
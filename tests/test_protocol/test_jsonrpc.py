"""
JSON-RPC 测试
"""

import pytest
import asyncio

from lightning_code.protocol.jsonrpc import (
    JSONRPCServer,
    JSONRPCRequest,
    JSONRPCResponse,
    JSONRPCError,
    ErrorCode,
)


@pytest.fixture
def jsonrpc_server():
    """创建 JSON-RPC 服务器实例"""
    server = JSONRPCServer()
    return server


def test_request_to_dict():
    """测试请求序列化"""
    request = JSONRPCRequest(
        method="test_method",
        params={"key": "value"},
        id=1
    )

    data = request.to_dict()

    assert data["jsonrpc"] == "2.0"
    assert data["method"] == "test_method"
    assert data["params"] == {"key": "value"}
    assert data["id"] == 1


def test_request_from_dict():
    """测试请求反序列化"""
    data = {
        "jsonrpc": "2.0",
        "method": "test",
        "params": {"a": 1},
        "id": "abc"
    }

    request = JSONRPCRequest.from_dict(data)

    assert request.method == "test"
    assert request.params == {"a": 1}
    assert request.id == "abc"


def test_response_to_dict():
    """测试响应序列化"""
    response = JSONRPCResponse(
        result={"status": "ok"},
        id=1
    )

    data = response.to_dict()

    assert data["jsonrpc"] == "2.0"
    assert data["result"] == {"status": "ok"}
    assert "error" not in data


def test_error_response():
    """测试错误响应"""
    response = JSONRPCResponse.error_response(
        id=1,
        code=-32600,
        message="Invalid Request"
    )

    data = response.to_dict()

    assert "error" in data
    assert data["error"]["code"] == -32600
    assert "result" not in data


def test_server_register_method(jsonrpc_server):
    """测试注册方法"""
    def test_handler(params):
        return {"result": "success"}

    jsonrpc_server.register_method("test", test_handler)

    assert "test" in jsonrpc_server.list_methods()


def test_server_unregister_method(jsonrpc_server):
    """测试取消注册方法"""
    jsonrpc_server.register_method("test", lambda p: None)

    result = jsonrpc_server.unregister_method("test")

    assert result is True
    assert "test" not in jsonrpc_server.list_methods()


@pytest.mark.asyncio
async def test_handle_request(jsonrpc_server):
    """测试处理请求"""
    jsonrpc_server.register_method("add", lambda p: p["a"] + p["b"])

    request_data = {
        "jsonrpc": "2.0",
        "method": "add",
        "params": {"a": 1, "b": 2},
        "id": 1
    }

    response = await jsonrpc_server.handle_request(request_data)

    import json
    data = json.loads(response)

    assert data["result"] == 3


@pytest.mark.asyncio
async def test_handle_method_not_found(jsonrpc_server):
    """测试方法不存在"""
    request_data = {
        "jsonrpc": "2.0",
        "method": "nonexistent",
        "id": 1
    }

    response = await jsonrpc_server.handle_request(request_data)

    import json
    data = json.loads(response)

    assert "error" in data
    assert data["error"]["code"] == ErrorCode.METHOD_NOT_FOUND.value


@pytest.mark.asyncio
async def test_handle_notification(jsonrpc_server):
    """测试通知（无响应）"""
    jsonrpc_server.register_method("notify", lambda p: None)

    request_data = {
        "jsonrpc": "2.0",
        "method": "notify",
        "params": {}
        # 没有 id，这是通知
    }

    response = await jsonrpc_server.handle_request(request_data)

    # 通知没有响应
    assert response == ""


@pytest.mark.asyncio
async def test_handle_batch_request(jsonrpc_server):
    """测试批量请求"""
    jsonrpc_server.register_method("add", lambda p: p["a"] + p["b"])

    request_data = [
        {"jsonrpc": "2.0", "method": "add", "params": {"a": 1, "b": 2}, "id": 1},
        {"jsonrpc": "2.0", "method": "add", "params": {"a": 3, "b": 4}, "id": 2},
    ]

    response = await jsonrpc_server.handle_request(request_data)

    import json
    data = json.loads(response)

    assert len(data) == 2
    assert data[0]["result"] == 3
    assert data[1]["result"] == 7


@pytest.mark.asyncio
async def test_ping_method(jsonrpc_server):
    """测试内置 ping 方法"""
    request_data = {
        "jsonrpc": "2.0",
        "method": "ping",
        "id": 1
    }

    response = await jsonrpc_server.handle_request(request_data)

    import json
    data = json.loads(response)

    assert data["result"]["status"] == "ok"


@pytest.mark.asyncio
async def test_async_handler(jsonrpc_server):
    """测试异步处理函数"""
    async def async_handler(params):
        await asyncio.sleep(0.01)
        return {"async": True}

    jsonrpc_server.register_method("async_test", async_handler)

    request_data = {
        "jsonrpc": "2.0",
        "method": "async_test",
        "id": 1
    }

    response = await jsonrpc_server.handle_request(request_data)

    import json
    data = json.loads(response)

    assert data["result"]["async"] is True


def test_jsonrpc_error():
    """测试 JSON-RPC 错误"""
    error = JSONRPCError(-32600, "Invalid Request", {"detail": "test"})

    assert error.code == -32600
    assert error.message == "Invalid Request"
    assert error.data == {"detail": "test"}
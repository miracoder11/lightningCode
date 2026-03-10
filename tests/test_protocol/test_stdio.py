"""
Stdio 传输测试
"""

import io
import pytest

from lightning_code.protocol.stdio import StdioConfig, StdioTransport, StdioClient


@pytest.fixture
def mock_input():
    """创建模拟输入"""
    return io.StringIO("test message\n")


@pytest.fixture
def mock_output():
    """创建模拟输出"""
    return io.StringIO()


@pytest.fixture
def stdio_transport(mock_input, mock_output):
    """创建 Stdio 传输实例"""
    config = StdioConfig(
        input_stream=mock_input,
        output_stream=mock_output,
    )
    return StdioTransport(config)


def test_stdio_config_defaults():
    """测试配置默认值"""
    config = StdioConfig()

    assert config.message_separator == "\n"
    assert config.encoding == "utf-8"


def test_send_message(stdio_transport, mock_output):
    """测试发送消息"""
    stdio_transport.send("hello world")

    output = mock_output.getvalue()
    assert "hello world" in output


def test_receive_message(stdio_transport):
    """测试接收消息"""
    message = stdio_transport.receive()

    assert message == "test message"


def test_set_message_handler(stdio_transport):
    """测试设置消息处理器"""
    handler_called = []

    def handler(msg):
        handler_called.append(msg)
        return "response"

    stdio_transport.set_message_handler(handler)

    assert stdio_transport._message_handler is not None


def test_stdio_client_request():
    """测试客户端请求"""
    mock_input = io.StringIO('{"jsonrpc": "2.0", "result": "ok", "id": 1}\n')
    mock_output = io.StringIO()

    config = StdioConfig(
        input_stream=mock_input,
        output_stream=mock_output,
    )
    transport = StdioTransport(config)
    client = StdioClient(transport)

    response = client.request("test_method", {"param": "value"})

    assert response["result"] == "ok"


def test_stdio_client_notify():
    """测试客户端通知"""
    mock_input = io.StringIO()
    mock_output = io.StringIO()

    config = StdioConfig(
        input_stream=mock_input,
        output_stream=mock_output,
    )
    transport = StdioTransport(config)
    client = StdioClient(transport)

    client.notify("test_notify", {"data": "test"})

    output = mock_output.getvalue()
    assert "test_notify" in output


def test_stdio_client_no_response():
    """测试客户端无响应"""
    mock_input = io.StringIO("")  # 空输入
    mock_output = io.StringIO()

    config = StdioConfig(
        input_stream=mock_input,
        output_stream=mock_output,
    )
    transport = StdioTransport(config)
    client = StdioClient(transport)

    response = client.request("test_method")

    assert "error" in response


def test_transport_stop(stdio_transport):
    """测试停止传输"""
    stdio_transport._running = True
    stdio_transport.stop()

    assert not stdio_transport._running


def test_request_id_increment():
    """测试请求 ID 递增"""
    mock_input = io.StringIO('{"result": 1}\n{"result": 2}\n')
    mock_output = io.StringIO()

    config = StdioConfig(
        input_stream=mock_input,
        output_stream=mock_output,
    )
    transport = StdioTransport(config)
    client = StdioClient(transport)

    id1 = client._request_id
    client.request("method1")
    id2 = client._request_id

    assert id2 > id1
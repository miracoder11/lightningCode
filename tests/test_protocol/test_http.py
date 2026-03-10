"""
HTTP 服务器测试
"""

import pytest
import asyncio

from lightning_code.protocol.http import (
    HTTPConfig,
    HTTPServer,
    HTTPRequest,
    HTTPResponse,
)


@pytest.fixture
def http_server():
    """创建 HTTP 服务器实例"""
    return HTTPServer()


@pytest.fixture
def http_config():
    """创建 HTTP 配置"""
    return HTTPConfig(host="localhost", port=8080)


def test_http_config_defaults():
    """测试配置默认值"""
    config = HTTPConfig()

    assert config.host == "localhost"
    assert config.port == 8080
    assert "*" in config.cors_origins


def test_http_response_to_bytes():
    """测试响应序列化"""
    response = HTTPResponse(
        status_code=200,
        body='{"status": "ok"}'
    )

    data = response.to_bytes()

    assert b"200 OK" in data
    assert b'"status": "ok"' in data


def test_http_response_status_codes():
    """测试状态码"""
    response_404 = HTTPResponse(status_code=404, body="Not Found")
    data = response_404.to_bytes()
    assert b"404 Not Found" in data

    response_500 = HTTPResponse(status_code=500, body="Error")
    data = response_500.to_bytes()
    assert b"500 Internal Server Error" in data


def test_route_registration(http_server):
    """测试路由注册"""
    @http_server.route("/test", "GET")
    def test_handler(request):
        return {"test": True}

    assert "/test" in http_server.routes
    assert "GET" in http_server.routes["/test"]


def test_get_decorator(http_server):
    """测试 GET 装饰器"""
    @http_server.get("/users")
    def get_users(request):
        return {"users": []}

    assert "GET" in http_server.routes["/users"]


def test_post_decorator(http_server):
    """测试 POST 装饰器"""
    @http_server.post("/users")
    def create_user(request):
        return {"created": True}

    assert "POST" in http_server.routes["/users"]


def test_put_decorator(http_server):
    """测试 PUT 装饰器"""
    @http_server.put("/users/1")
    def update_user(request):
        return {"updated": True}

    assert "PUT" in http_server.routes["/users/1"]


def test_delete_decorator(http_server):
    """测试 DELETE 装饰器"""
    @http_server.delete("/users/1")
    def delete_user(request):
        return {"deleted": True}

    assert "DELETE" in http_server.routes["/users/1"]


def test_health_check_route(http_server):
    """测试健康检查路由"""
    assert "/health" in http_server.routes
    assert "GET" in http_server.routes["/health"]


def test_parse_request(http_server):
    """测试解析请求"""
    request_str = "GET /test?key=value HTTP/1.1\r\nHost: localhost\r\n\r\n"

    request = http_server._parse_request(request_str)

    assert request.method == "GET"
    assert request.path == "/test"
    assert request.query_params == {"key": "value"}


def test_parse_post_request(http_server):
    """测试解析 POST 请求"""
    request_str = (
        "POST /api/users HTTP/1.1\r\n"
        "Content-Type: application/json\r\n"
        "\r\n"
        '{"name": "test"}'
    )

    request = http_server._parse_request(request_str)

    assert request.method == "POST"
    assert request.path == "/api/users"
    assert '"name": "test"' in request.body


@pytest.mark.asyncio
async def test_process_request_not_found(http_server):
    """测试处理不存在的路由"""
    request = HTTPRequest(
        method="GET",
        path="/nonexistent"
    )

    response = await http_server._process_request(request)

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_process_request_cors(http_server):
    """测试 CORS headers"""
    request = HTTPRequest(
        method="OPTIONS",
        path="/test"
    )

    response = await http_server._process_request(request)

    assert "Access-Control-Allow-Origin" in response.headers


def test_middleware_registration(http_server):
    """测试中间件注册"""
    @http_server.middleware
    def test_middleware(request):
        return request

    assert len(http_server._middleware) == 1


def test_server_not_running_initially(http_server):
    """测试服务器初始未运行"""
    assert not http_server.is_running()


def test_http_request_dataclass():
    """测试 HTTPRequest 数据类"""
    request = HTTPRequest(
        method="POST",
        path="/api/test",
        headers={"Content-Type": "application/json"},
        body='{"data": "test"}',
        query_params={"key": "value"}
    )

    assert request.method == "POST"
    assert request.path == "/api/test"
    assert request.headers["Content-Type"] == "application/json"


@pytest.mark.asyncio
async def test_health_check_handler(http_server):
    """测试健康检查处理器"""
    request = HTTPRequest(method="GET", path="/health")

    response = await http_server._process_request(request)

    assert response.status_code == 200
    assert "healthy" in response.body
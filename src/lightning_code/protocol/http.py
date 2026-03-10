"""
HTTP 服务器实现

提供 REST API 接口，用于 HTTP 客户端通信
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Any
import asyncio
import inspect


@dataclass
class HTTPConfig:
    """HTTP 服务器配置"""
    host: str = "localhost"
    port: int = 8080
    cors_origins: list[str] = field(default_factory=lambda: ["*"])
    api_prefix: str = "/api/v1"


@dataclass
class HTTPRequest:
    """HTTP 请求"""
    method: str
    path: str
    headers: dict = field(default_factory=dict)
    body: str | None = None
    query_params: dict = field(default_factory=dict)


@dataclass
class HTTPResponse:
    """HTTP 响应"""
    status_code: int = 200
    headers: dict = field(default_factory=dict)
    body: str = ""

    def to_bytes(self) -> bytes:
        """转换为 HTTP 响应字节"""
        status_text = {
            200: "OK",
            201: "Created",
            400: "Bad Request",
            401: "Unauthorized",
            403: "Forbidden",
            404: "Not Found",
            500: "Internal Server Error",
        }.get(self.status_code, "Unknown")

        headers = {
            "Content-Type": "application/json",
            "Content-Length": str(len(self.body)),
            **self.headers,
        }

        header_str = "\r\n".join(f"{k}: {v}" for k, v in headers.items())
        response = f"HTTP/1.1 {self.status_code} {status_text}\r\n{header_str}\r\n\r\n{self.body}"

        return response.encode("utf-8")


class HTTPServer:
    """
    HTTP 服务器

    提供 REST API 接口

    特性：
    - 路由注册
    - CORS 支持
    - JSON 请求/响应
    - 中间件支持
    """

    def __init__(self, config: HTTPConfig | None = None):
        self.config = config or HTTPConfig()
        self.routes: dict[str, dict[str, Callable]] = {}
        self._middleware: list[Callable] = []
        self._running = False
        self._server = None

        # 注册内置路由
        self._register_builtin_routes()

    def _register_builtin_routes(self):
        """注册内置路由"""
        self.route("/health", "GET")(self._health_check)

    def route(self, path: str, method: str = "GET"):
        """
        注册路由装饰器

        用法：
            @server.route("/users", "GET")
            async def get_users(request):
                return {"users": []}
        """
        def decorator(handler: Callable):
            if path not in self.routes:
                self.routes[path] = {}
            self.routes[path][method.upper()] = handler
            return handler
        return decorator

    def get(self, path: str):
        """GET 路由装饰器"""
        return self.route(path, "GET")

    def post(self, path: str):
        """POST 路由装饰器"""
        return self.route(path, "POST")

    def put(self, path: str):
        """PUT 路由装饰器"""
        return self.route(path, "PUT")

    def delete(self, path: str):
        """DELETE 路由装饰器"""
        return self.route(path, "DELETE")

    def middleware(self, func: Callable):
        """注册中间件"""
        self._middleware.append(func)
        return func

    async def start(self):
        """启动服务器"""
        try:
            import aiohttp
        except ImportError:
            # 使用内置的简单服务器
            await self._start_simple_server()

    async def _start_simple_server(self):
        """启动简单的 TCP 服务器"""
        async def handle_client(reader, writer):
            await self._handle_request(reader, writer)

        self._server = await asyncio.start_server(
            handle_client,
            self.config.host,
            self.config.port,
        )
        self._running = True

        async with self._server:
            await self._server.serve_forever()

    async def _handle_request(self, reader, writer):
        """处理 HTTP 请求"""
        try:
            # 读取请求
            data = await reader.read(4096)
            request_str = data.decode("utf-8")

            # 解析请求
            request = self._parse_request(request_str)

            # 处理请求
            response = await self._process_request(request)

            # 发送响应
            writer.write(response.to_bytes())
            await writer.drain()

        except Exception as e:
            error_response = HTTPResponse(
                status_code=500,
                body=json.dumps({"error": str(e)})
            )
            writer.write(error_response.to_bytes())
            await writer.drain()

        finally:
            writer.close()

    def _parse_request(self, request_str: str) -> HTTPRequest:
        """解析 HTTP 请求"""
        lines = request_str.split("\r\n")

        # 解析请求行
        request_line = lines[0]
        parts = request_line.split(" ")
        method = parts[0]
        path = parts[1] if len(parts) > 1 else "/"

        # 解析查询参数
        path_parts = path.split("?")
        clean_path = path_parts[0]
        query_params = {}

        if len(path_parts) > 1:
            for param in path_parts[1].split("&"):
                if "=" in param:
                    key, value = param.split("=", 1)
                    query_params[key] = value

        # 解析 headers
        headers = {}
        body_start = 0

        for i, line in enumerate(lines[1:], 1):
            if line == "":
                body_start = i + 1
                break
            if ":" in line:
                key, value = line.split(":", 1)
                headers[key.strip()] = value.strip()

        # 解析 body
        body = None
        if body_start < len(lines):
            body = "\r\n".join(lines[body_start:])

        return HTTPRequest(
            method=method,
            path=clean_path,
            headers=headers,
            body=body,
            query_params=query_params,
        )

    async def _process_request(self, request: HTTPRequest) -> HTTPResponse:
        """处理请求"""
        # 添加 CORS headers
        cors_headers = {
            "Access-Control-Allow-Origin": ", ".join(self.config.cors_origins),
            "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type",
        }

        # 处理 OPTIONS 请求
        if request.method == "OPTIONS":
            return HTTPResponse(headers=cors_headers)

        # 查找路由
        path = request.path
        if path.startswith(self.config.api_prefix):
            path = path[len(self.config.api_prefix):]

        route_handlers = self.routes.get(path, {})
        handler = route_handlers.get(request.method)

        if not handler:
            return HTTPResponse(
                status_code=404,
                headers=cors_headers,
                body=json.dumps({"error": "Not found"})
            )

        try:
            # 调用处理函数
            if inspect.iscoroutinefunction(handler):
                result = await handler(request)
            else:
                result = handler(request)

            # 构建响应
            if isinstance(result, dict):
                body = json.dumps(result)
            elif isinstance(result, str):
                body = result
            else:
                body = json.dumps(result)

            return HTTPResponse(
                headers=cors_headers,
                body=body
            )

        except Exception as e:
            return HTTPResponse(
                status_code=500,
                headers=cors_headers,
                body=json.dumps({"error": str(e)})
            )

    async def stop(self):
        """停止服务器"""
        self._running = False
        if self._server:
            self._server.close()

    def is_running(self) -> bool:
        """检查服务器是否运行中"""
        return self._running

    # 内置路由
    def _health_check(self, request: HTTPRequest) -> dict:
        """健康检查"""
        return {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
        }
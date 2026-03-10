"""
JSON-RPC 2.0 实现

提供标准的 JSON-RPC 请求/响应处理
"""

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Awaitable
import asyncio
import inspect


class JSONRPCError(Exception):
    """JSON-RPC 错误"""

    def __init__(self, code: int, message: str, data: Any = None):
        self.code = code
        self.message = message
        self.data = data
        super().__init__(message)


# 标准 JSON-RPC 错误码
class ErrorCode(Enum):
    PARSE_ERROR = -32700
    INVALID_REQUEST = -32600
    METHOD_NOT_FOUND = -32601
    INVALID_PARAMS = -32602
    INTERNAL_ERROR = -32603


@dataclass
class JSONRPCRequest:
    """JSON-RPC 请求"""
    jsonrpc: str = "2.0"
    method: str = ""
    params: dict | list | None = None
    id: str | int | None = None

    def to_dict(self) -> dict:
        result = {"jsonrpc": self.jsonrpc, "method": self.method}
        if self.params is not None:
            result["params"] = self.params
        if self.id is not None:
            result["id"] = self.id
        return result

    @classmethod
    def from_dict(cls, data: dict) -> "JSONRPCRequest":
        return cls(
            jsonrpc=data.get("jsonrpc", "2.0"),
            method=data.get("method", ""),
            params=data.get("params"),
            id=data.get("id"),
        )


@dataclass
class JSONRPCResponse:
    """JSON-RPC 响应"""
    jsonrpc: str = "2.0"
    result: Any = None
    error: dict | None = None
    id: str | int | None = None

    def to_dict(self) -> dict:
        result = {"jsonrpc": self.jsonrpc}
        if self.error is not None:
            result["error"] = self.error
        else:
            result["result"] = self.result
        if self.id is not None:
            result["id"] = self.id
        return result

    @classmethod
    def from_dict(cls, data: dict) -> "JSONRPCResponse":
        return cls(
            jsonrpc=data.get("jsonrpc", "2.0"),
            result=data.get("result"),
            error=data.get("error"),
            id=data.get("id"),
        )

    @classmethod
    def error_response(cls, id: str | int | None, code: int, message: str, data: Any = None) -> "JSONRPCResponse":
        error_obj = {"code": code, "message": message}
        if data is not None:
            error_obj["data"] = data
        return cls(error=error_obj, id=id)


class JSONRPCServer:
    """
    JSON-RPC 服务器

    处理 JSON-RPC 请求并分发到对应的方法处理器

    特性：
    - 方法注册
    - 批量请求支持
    - 通知支持（无 id 的请求）
    - 标准错误响应
    """

    def __init__(self):
        self.methods: dict[str, Callable] = {}
        self._register_builtin_methods()

    def _register_builtin_methods(self):
        """注册内置方法"""
        self.register_method("ping", self._ping)
        self.register_method("listMethods", self._list_methods)

    def register_method(self, name: str, handler: Callable):
        """
        注册方法

        Args:
            name: 方法名
            handler: 处理函数，可以是同步或异步
        """
        self.methods[name] = handler

    def unregister_method(self, name: str) -> bool:
        """取消注册方法"""
        if name in self.methods:
            del self.methods[name]
            return True
        return False

    async def handle_request(self, request_data: str | dict) -> str:
        """
        处理请求

        Args:
            request_data: JSON 字符串或字典

        Returns:
            JSON 响应字符串
        """
        try:
            # 解析请求
            if isinstance(request_data, str):
                request = json.loads(request_data)
            else:
                request = request_data

            # 批量请求
            if isinstance(request, list):
                responses = await asyncio.gather(*[
                    self._handle_single_request(req)
                    for req in request
                ])
                # 过滤掉通知响应（None）
                responses = [r for r in responses if r is not None]
                return json.dumps([r.to_dict() for r in responses]) if responses else ""

            # 单个请求
            response = await self._handle_single_request(request)
            if response is None:
                # 通知，无需响应
                return ""
            return json.dumps(response.to_dict())

        except json.JSONDecodeError:
            error_response = JSONRPCResponse.error_response(
                None,
                ErrorCode.PARSE_ERROR.value,
                "Parse error"
            )
            return json.dumps(error_response.to_dict())

        except Exception as e:
            error_response = JSONRPCResponse.error_response(
                None,
                ErrorCode.INTERNAL_ERROR.value,
                str(e)
            )
            return json.dumps(error_response.to_dict())

    async def _handle_single_request(self, request: dict) -> JSONRPCResponse | None:
        """处理单个请求"""
        # 验证请求
        if request.get("jsonrpc") != "2.0":
            return JSONRPCResponse.error_response(
                request.get("id"),
                ErrorCode.INVALID_REQUEST.value,
                "Invalid JSON-RPC version"
            )

        method = request.get("method")
        if not method:
            return JSONRPCResponse.error_response(
                request.get("id"),
                ErrorCode.INVALID_REQUEST.value,
                "Method is required"
            )

        # 查找方法
        handler = self.methods.get(method)
        if not handler:
            return JSONRPCResponse.error_response(
                request.get("id"),
                ErrorCode.METHOD_NOT_FOUND.value,
                f"Method not found: {method}"
            )

        # 调用方法
        params = request.get("params", {})
        request_id = request.get("id")

        # 通知（无 id）不需要响应
        is_notification = request_id is None

        try:
            # 支持同步和异步处理函数
            if inspect.iscoroutinefunction(handler):
                result = await handler(params)
            else:
                result = handler(params)

            if is_notification:
                return None

            return JSONRPCResponse(result=result, id=request_id)

        except JSONRPCError as e:
            if is_notification:
                return None
            return JSONRPCResponse.error_response(
                request_id,
                e.code,
                e.message,
                e.data
            )

        except Exception as e:
            if is_notification:
                return None
            return JSONRPCResponse.error_response(
                request_id,
                ErrorCode.INTERNAL_ERROR.value,
                str(e)
            )

    def list_methods(self) -> list[str]:
        """列出所有可用方法"""
        return list(self.methods.keys())

    # 内置方法
    def _ping(self, params: dict) -> dict:
        """Ping 方法"""
        return {"status": "ok", "timestamp": __import__("time").time()}

    def _list_methods(self, params: dict) -> list[str]:
        """列出所有方法"""
        return self.list_methods()
"""
MCP Client - 连接外部 MCP servers

基于 MCP Python SDK 实现的客户端
"""

import asyncio
import shutil
import logging
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable

# MCP SDK imports
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

logger = logging.getLogger(__name__)


class MCPConnectionError(Exception):
    """MCP 连接错误"""
    pass


class MCPServerType(Enum):
    """MCP Server 类型"""
    PYTHON = "python"
    NODE = "node"
    UVX = "uvx"
    NPX = "npx"


@dataclass
class MCPServerConfig:
    """MCP Server 配置"""
    name: str
    command: str
    args: list[str] = field(default_factory=list)
    env: dict[str, str] | None = None
    cwd: str | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "MCPServerConfig":
        """从字典创建配置"""
        return cls(
            name=data.get("name", "unknown"),
            command=data.get("command", ""),
            args=data.get("args", []),
            env=data.get("env"),
            cwd=data.get("cwd"),
        )

    def to_server_params(self) -> StdioServerParameters:
        """转换为 MCP SDK 参数"""
        return StdioServerParameters(
            command=self.command,
            args=self.args,
            env=self.env,
        )


@dataclass
class MCPTool:
    """MCP 工具定义"""
    name: str
    description: str
    input_schema: dict[str, Any]
    server_name: str

    @classmethod
    def from_mcp_tool(cls, tool: Any, server_name: str) -> "MCPTool":
        """从 MCP SDK tool 对象创建"""
        return cls(
            name=tool.name,
            description=tool.description or "",
            input_schema=tool.inputSchema or {},
            server_name=server_name,
        )


@dataclass
class MCPToolResult:
    """MCP 工具调用结果"""
    content: str
    is_error: bool = False
    raw_content: list[dict] = field(default_factory=list)

    @classmethod
    def from_mcp_result(cls, result: Any) -> "MCPToolResult":
        """从 MCP SDK result 创建"""
        content_parts = []
        raw_content = []

        if hasattr(result, "content"):
            for item in result.content:
                raw_content.append(item.model_dump() if hasattr(item, "model_dump") else str(item))
                if hasattr(item, "type") and item.type == "text":
                    content_parts.append(item.text)
                else:
                    content_parts.append(str(item))

        is_error = getattr(result, "isError", False)

        return cls(
            content="\n".join(content_parts),
            is_error=is_error,
            raw_content=raw_content,
        )


class MCPClient:
    """
    MCP Client - 连接和管理多个 MCP servers

    Usage:
        async with MCPClient() as client:
            await client.connect_server("filesystem", config)
            tools = await client.list_tools()
            result = await client.call_tool("read_file", {"path": "/tmp/test.txt"})
    """

    def __init__(self):
        self._exit_stack = AsyncExitStack()
        self._sessions: dict[str, ClientSession] = {}
        self._configs: dict[str, MCPServerConfig] = {}
        self._tools: dict[str, MCPTool] = {}
        self._connected = False

    async def __aenter__(self) -> "MCPClient":
        await self._exit_stack.__aenter__()
        self._connected = True
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        self._connected = False
        await self._exit_stack.__aexit__(exc_type, exc_val, exc_tb)

    async def connect_server(
        self,
        name: str,
        config: MCPServerConfig,
    ) -> None:
        """
        连接到 MCP server

        Args:
            name: Server 名称（用于标识）
            config: Server 配置

        Raises:
            MCPConnectionError: 连接失败
        """
        if not self._connected:
            raise MCPConnectionError("Client not initialized. Use async with.")

        if name in self._sessions:
            logger.warning(f"Server {name} already connected, reconnecting...")
            await self.disconnect_server(name)

        try:
            # 创建 stdio 传输
            server_params = config.to_server_params()
            transport = await self._exit_stack.enter_async_context(
                stdio_client(server_params)
            )
            read_stream, write_stream = transport

            # 创建 session
            session = await self._exit_stack.enter_async_context(
                ClientSession(read_stream, write_stream)
            )

            # 初始化连接
            await session.initialize()

            self._sessions[name] = session
            self._configs[name] = config

            # 获取工具列表
            await self._refresh_tools(name)

            logger.info(f"Connected to MCP server: {name}")

        except Exception as e:
            raise MCPConnectionError(f"Failed to connect to {name}: {e}") from e

    async def disconnect_server(self, name: str) -> None:
        """断开 server 连接"""
        if name in self._sessions:
            # Session 会被 exit_stack 自动清理
            del self._sessions[name]
            del self._configs[name]

            # 移除相关工具
            self._tools = {
                k: v for k, v in self._tools.items()
                if v.server_name != name
            }
            logger.info(f"Disconnected from MCP server: {name}")

    async def _refresh_tools(self, server_name: str) -> None:
        """刷新 server 的工具列表"""
        session = self._sessions.get(server_name)
        if not session:
            return

        try:
            result = await session.list_tools()
            for tool in result.tools:
                mcp_tool = MCPTool.from_mcp_tool(tool, server_name)
                # 使用 server_name.tool_name 作为唯一标识
                tool_key = f"{server_name}.{tool.name}"
                self._tools[tool_key] = mcp_tool

            logger.debug(f"Loaded {len(result.tools)} tools from {server_name}")

        except Exception as e:
            logger.error(f"Failed to list tools from {server_name}: {e}")

    async def list_tools(self, server_name: str | None = None) -> list[MCPTool]:
        """
        列出所有可用工具

        Args:
            server_name: 可选，只返回指定 server 的工具

        Returns:
            工具列表
        """
        if server_name:
            return [
                tool for tool in self._tools.values()
                if tool.server_name == server_name
            ]
        return list(self._tools.values())

    async def call_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        server_name: str | None = None,
    ) -> MCPToolResult:
        """
        调用工具

        Args:
            tool_name: 工具名称（可以是 "server.tool" 格式或单独的 "tool"）
            arguments: 工具参数
            server_name: 可选，指定 server（当多个 server 有同名工具时需要）

        Returns:
            工具调用结果

        Raises:
            ValueError: 工具不存在或 server 未连接
        """
        # 解析 tool_name
        if "." in tool_name:
            server_name, tool_name = tool_name.split(".", 1)

        # 查找工具
        tool_key = f"{server_name}.{tool_name}" if server_name else None
        tool = self._tools.get(tool_key) if tool_key else None

        if not tool:
            # 尝试在所有 server 中查找
            for key, t in self._tools.items():
                if t.name == tool_name:
                    if server_name and t.server_name != server_name:
                        continue
                    tool = t
                    break

        if not tool:
            raise ValueError(f"Tool not found: {tool_name}")

        # 获取 session
        session = self._sessions.get(tool.server_name)
        if not session:
            raise ValueError(f"Server not connected: {tool.server_name}")

        # 调用工具
        try:
            result = await session.call_tool(tool.name, arguments)
            return MCPToolResult.from_mcp_result(result)

        except Exception as e:
            return MCPToolResult(
                content=f"Tool call failed: {e}",
                is_error=True,
            )

    def get_connected_servers(self) -> list[str]:
        """获取已连接的 server 列表"""
        return list(self._sessions.keys())

    def is_connected(self, server_name: str) -> bool:
        """检查 server 是否已连接"""
        return server_name in self._sessions


def create_server_config(
    name: str,
    command: str,
    args: list[str] | None = None,
    env: dict[str, str] | None = None,
) -> MCPServerConfig:
    """
    创建 server 配置的便捷函数

    Args:
        name: Server 名称
        command: 命令（如 "python", "node", "uvx"）
        args: 命令参数
        env: 环境变量

    Returns:
        MCPServerConfig
    """
    return MCPServerConfig(
        name=name,
        command=command,
        args=args or [],
        env=env,
    )


# 预定义的常用 server 配置
COMMON_SERVERS = {
    "filesystem": lambda path: MCPServerConfig(
        name="filesystem",
        command="npx" if shutil.which("npx") else "node",
        args=["-y", "@anthropic-ai/mcp-server-filesystem", path],
    ),
    "github": lambda token: MCPServerConfig(
        name="github",
        command="npx",
        args=["-y", "@anthropic-ai/mcp-server-github"],
        env={"GITHUB_TOKEN": token},
    ),
}

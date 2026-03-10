"""
MCP Tool Adapter - 将 MCP tools 转换为 Agent 工具格式

让 Agent 可以无缝使用 MCP 提供的工具
"""

from dataclasses import dataclass
from typing import Any, Callable

from .client import MCPTool, MCPToolResult, MCPClient


@dataclass
class AgentTool:
    """Agent 工具格式（兼容现有 tools.py）"""
    name: str
    description: str
    input_schema: dict[str, Any]
    execute: Callable[[dict], MCPToolResult]


def adapt_mcp_tool(mcp_tool: MCPTool, client: MCPClient) -> AgentTool:
    """
    将单个 MCP tool 转换为 Agent 工具

    Args:
        mcp_tool: MCP 工具定义
        client: MCP Client 实例

    Returns:
        AgentTool 实例
    """
    async def execute(arguments: dict) -> MCPToolResult:
        return await client.call_tool(
            mcp_tool.name,
            arguments,
            server_name=mcp_tool.server_name,
        )

    # 使用 server.tool 格式的名称以避免冲突
    tool_name = f"mcp_{mcp_tool.server_name}_{mcp_tool.name}"

    return AgentTool(
        name=tool_name,
        description=f"[MCP:{mcp_tool.server_name}] {mcp_tool.description}",
        input_schema=mcp_tool.input_schema,
        execute=execute,
    )


class MCPToolAdapter:
    """
    MCP 工具适配器

    管理所有 MCP tools 到 Agent tools 的转换

    Usage:
        adapter = MCPToolAdapter(mcp_client)
        agent_tools = adapter.get_all_tools()
    """

    def __init__(self, client: MCPClient):
        self._client = client
        self._cached_tools: dict[str, AgentTool] = {}

    async def refresh(self) -> None:
        """刷新工具缓存"""
        self._cached_tools.clear()
        mcp_tools = await self._client.list_tools()
        for mcp_tool in mcp_tools:
            agent_tool = adapt_mcp_tool(mcp_tool, self._client)
            self._cached_tools[agent_tool.name] = agent_tool

    def get_all_tools(self) -> list[AgentTool]:
        """获取所有适配后的工具"""
        return list(self._cached_tools.values())

    def get_tool(self, name: str) -> AgentTool | None:
        """获取指定工具"""
        return self._cached_tools.get(name)

    def get_tools_by_server(self, server_name: str) -> list[AgentTool]:
        """获取指定 server 的所有工具"""
        prefix = f"mcp_{server_name}_"
        return [
            tool for name, tool in self._cached_tools.items()
            if name.startswith(prefix)
        ]

    def to_anthropic_tools(self) -> list[dict]:
        """
        转换为 Anthropic API 工具格式

        Returns:
            Anthropic tools 格式的列表
        """
        tools = []
        for agent_tool in self._cached_tools.values():
            tools.append({
                "name": agent_tool.name,
                "description": agent_tool.description,
                "input_schema": agent_tool.input_schema,
            })
        return tools

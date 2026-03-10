"""
MCP (Model Context Protocol) 支持

提供 MCP Client 功能，连接外部 MCP servers
"""

from .client import MCPClient, MCPConnectionError
from .tool_adapter import MCPToolAdapter, adapt_mcp_tool

__all__ = [
    "MCPClient",
    "MCPConnectionError",
    "MCPToolAdapter",
    "adapt_mcp_tool",
]

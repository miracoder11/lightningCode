"""
MCP Client 测试

测试 MCP Client 的核心功能
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from lightning_code.mcp.client import (
    MCPClient,
    MCPConnectionError,
    MCPServerConfig,
    MCPTool,
    MCPToolResult,
    MCPServerType,
    create_server_config,
)


class TestMCPServerConfig:
    """测试 MCPServerConfig"""

    def test_from_dict(self):
        """从字典创建配置"""
        data = {
            "name": "test_server",
            "command": "python",
            "args": ["server.py"],
            "env": {"API_KEY": "test"},
        }
        config = MCPServerConfig.from_dict(data)

        assert config.name == "test_server"
        assert config.command == "python"
        assert config.args == ["server.py"]
        assert config.env == {"API_KEY": "test"}

    def test_to_server_params(self):
        """转换为 SDK 参数"""
        config = MCPServerConfig(
            name="test",
            command="python",
            args=["-m", "mcp_server"],
            env={"DEBUG": "1"},
        )
        params = config.to_server_params()

        assert params.command == "python"
        assert params.args == ["-m", "mcp_server"]
        assert params.env == {"DEBUG": "1"}


class TestMCPTool:
    """测试 MCPTool"""

    def test_from_mcp_tool(self):
        """从 MCP SDK tool 创建"""
        mock_tool = MagicMock()
        mock_tool.name = "read_file"
        mock_tool.description = "Read a file"
        mock_tool.inputSchema = {
            "type": "object",
            "properties": {"path": {"type": "string"}},
        }

        tool = MCPTool.from_mcp_tool(mock_tool, "filesystem")

        assert tool.name == "read_file"
        assert tool.description == "Read a file"
        assert tool.server_name == "filesystem"
        assert "path" in tool.input_schema["properties"]


class TestMCPToolResult:
    """测试 MCPToolResult"""

    def test_from_mcp_result_text(self):
        """从 MCP SDK result 创建（文本类型）"""
        mock_result = MagicMock()
        mock_content = MagicMock()
        mock_content.type = "text"
        mock_content.text = "File content here"
        mock_result.content = [mock_content]
        mock_result.isError = False

        result = MCPToolResult.from_mcp_result(mock_result)

        assert result.content == "File content here"
        assert not result.is_error

    def test_from_mcp_result_error(self):
        """从 MCP SDK result 创建（错误）"""
        mock_result = MagicMock()
        mock_content = MagicMock()
        mock_content.type = "text"
        mock_content.text = "Error: File not found"
        mock_result.content = [mock_content]
        mock_result.isError = True

        result = MCPToolResult.from_mcp_result(mock_result)

        assert result.is_error
        assert "Error" in result.content


class TestMCPClient:
    """测试 MCPClient"""

    @pytest.mark.asyncio
    async def test_context_manager(self):
        """测试上下文管理器"""
        async with MCPClient() as client:
            assert client._connected

    @pytest.mark.asyncio
    async def test_connect_without_init_raises(self):
        """未初始化时连接应抛出错误"""
        client = MCPClient()
        config = MCPServerConfig(name="test", command="python", args=[])

        with pytest.raises(MCPConnectionError):
            await client.connect_server("test", config)

    @pytest.mark.asyncio
    async def test_list_tools_empty(self):
        """未连接 server 时列出工具为空"""
        async with MCPClient() as client:
            tools = await client.list_tools()
            assert tools == []

    @pytest.mark.asyncio
    async def test_get_connected_servers(self):
        """获取已连接的 server 列表"""
        async with MCPClient() as client:
            servers = client.get_connected_servers()
            assert servers == []

    @pytest.mark.asyncio
    async def test_is_connected(self):
        """检查 server 连接状态"""
        async with MCPClient() as client:
            assert not client.is_connected("filesystem")


class TestCreateServerConfig:
    """测试 create_server_config"""

    def test_basic_config(self):
        """基本配置创建"""
        config = create_server_config(
            name="test",
            command="python",
            args=["server.py"],
        )

        assert config.name == "test"
        assert config.command == "python"
        assert config.args == ["server.py"]

    def test_config_with_env(self):
        """带环境变量的配置"""
        config = create_server_config(
            name="github",
            command="npx",
            args=["-y", "@anthropic-ai/mcp-server-github"],
            env={"GITHUB_TOKEN": "xxx"},
        )

        assert config.env == {"GITHUB_TOKEN": "xxx"}


# 集成测试（需要真实 MCP server）
class TestMCPIntegration:
    """MCP 集成测试"""

    @pytest.mark.asyncio
    @pytest.mark.skip(reason="需要真实 MCP server")
    async def test_connect_to_filesystem_server(self):
        """连接到 filesystem server"""
        async with MCPClient() as client:
            config = create_server_config(
                name="filesystem",
                command="npx",
                args=["-y", "@anthropic-ai/mcp-server-filesystem", "/tmp"],
            )
            await client.connect_server("filesystem", config)

            assert client.is_connected("filesystem")
            tools = await client.list_tools("filesystem")
            assert len(tools) > 0

    @pytest.mark.asyncio
    @pytest.mark.skip(reason="需要真实 MCP server")
    async def test_call_tool(self):
        """调用工具"""
        async with MCPClient() as client:
            # 先连接 server
            config = create_server_config(
                name="filesystem",
                command="npx",
                args=["-y", "@anthropic-ai/mcp-server-filesystem", "/tmp"],
            )
            await client.connect_server("filesystem", config)

            # 调用 list_directory
            result = await client.call_tool(
                "list_directory",
                {"path": "/tmp"},
                server_name="filesystem",
            )

            assert not result.is_error
            assert len(result.content) > 0

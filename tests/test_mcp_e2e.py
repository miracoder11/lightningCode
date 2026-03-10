#!/usr/bin/env python
"""
MCP Client 端到端测试

测试连接真实的 MCP server
"""

import asyncio
import sys
import os
import pytest

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from lightning_code.mcp.client import MCPClient, create_server_config


@pytest.mark.asyncio
async def test_filesystem_server():
    """测试连接 filesystem server"""
    print("=" * 50)
    print("测试 MCP Client - Filesystem Server")
    print("=" * 50)

    # 创建临时测试目录（使用真实路径，macOS /tmp 是符号链接）
    test_dir = os.path.realpath("/tmp/mcp_test")
    os.makedirs(test_dir, exist_ok=True)
    test_file = os.path.join(test_dir, "hello.txt")
    with open(test_file, "w") as f:
        f.write("Hello from MCP!")

    async with MCPClient() as client:
        # 1. 连接 server
        print("\n1. 连接 filesystem server...")
        config = create_server_config(
            name="filesystem",
            command="npx",
            args=["-y", "@modelcontextprotocol/server-filesystem", test_dir],
        )

        try:
            await client.connect_server("filesystem", config)
            print("   ✓ 连接成功!")
        except Exception as e:
            print(f"   ✗ 连接失败: {e}")
            print("   (可能需要安装 npx 或网络问题)")
            return False

        # 2. 列出工具
        print("\n2. 列出可用工具...")
        tools = await client.list_tools("filesystem")
        print(f"   找到 {len(tools)} 个工具:")
        for tool in tools[:5]:  # 只显示前 5 个
            print(f"   - {tool.name}: {tool.description[:50]}...")

        # 3. 调用工具
        print("\n3. 调用 read_file 工具...")
        result = await client.call_tool(
            "read_file",
            {"path": test_file},
            server_name="filesystem",
        )

        if result.is_error:
            print(f"   ✗ 调用失败: {result.content}")
            return False
        else:
            print(f"   ✓ 文件内容: {result.content}")

        # 4. 列出目录
        print("\n4. 调用 list_directory 工具...")
        result = await client.call_tool(
            "list_directory",
            {"path": test_dir},
            server_name="filesystem",
        )

        if not result.is_error:
            print(f"   ✓ 目录内容: {result.content}")

        print("\n" + "=" * 50)
        print("✓ MCP Client 端到端测试通过!")
        print("=" * 50)
        return True


@pytest.mark.asyncio
async def test_tool_adapter():
    """测试工具适配器"""
    from lightning_code.mcp.tool_adapter import MCPToolAdapter

    print("\n" + "=" * 50)
    print("测试 MCP Tool Adapter")
    print("=" * 50)

    test_dir = os.path.realpath("/tmp/mcp_test")

    async with MCPClient() as client:
        config = create_server_config(
            name="filesystem",
            command="npx",
            args=["-y", "@modelcontextprotocol/server-filesystem", test_dir],
        )

        try:
            await client.connect_server("filesystem", config)
        except Exception as e:
            print(f"   跳过: {e}")
            return False

        # 创建适配器
        adapter = MCPToolAdapter(client)
        await adapter.refresh()

        # 获取工具
        tools = adapter.get_all_tools()
        print(f"\n   适配了 {len(tools)} 个工具")

        # 转换为 Anthropic 格式
        anthropic_tools = adapter.to_anthropic_tools()
        print(f"   Anthropic 格式: {len(anthropic_tools)} 个")

        if anthropic_tools:
            print(f"\n   示例工具:")
            tool = anthropic_tools[0]
            print(f"   - name: {tool['name']}")
            print(f"   - description: {tool['description'][:50]}...")

        print("\n   ✓ Tool Adapter 测试通过!")
        return True


if __name__ == "__main__":
    print("MCP Client 端到端测试\n")

    # 检查 npx
    import shutil
    if not shutil.which("npx"):
        print("错误: 需要安装 npx (npm install -g npx)")
        sys.exit(1)

    # 运行测试
    success = asyncio.run(test_filesystem_server())

    if success:
        asyncio.run(test_tool_adapter())
    else:
        print("\n部分测试失败，可能是网络或环境问题")
        sys.exit(1)

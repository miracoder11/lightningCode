"""
工具系统测试
"""

import os
import tempfile
from pathlib import Path

import pytest

from lightning_code.tools import ToolRegistry


@pytest.fixture
def temp_dir():
    """创建临时目录"""
    with tempfile.TemporaryDirectory() as d:
        yield d


@pytest.fixture
def tools(temp_dir):
    """Tool registry with temp directory"""
    return ToolRegistry(project_root=temp_dir)


def test_tool_registry_has_builtin_tools(tools):
    """测试内置工具存在"""
    assert "read_file" in tools.tools
    assert "write_file" in tools.tools
    assert "edit_file" in tools.tools
    assert "bash" in tools.tools
    assert "glob" in tools.tools
    assert "grep" in tools.tools


def test_get_tool_schemas(tools):
    """测试获取工具 schema"""
    schemas = tools.get_tool_schemas()

    assert len(schemas) == 6
    assert schemas[0]["name"] == "read_file"
    assert "input_schema" in schemas[0]


def test_write_and_read_file(tools, temp_dir):
    """测试写入和读取文件"""
    file_path = os.path.join(temp_dir, "test.txt")

    # 写入
    result = tools.execute("write_file", file_path=file_path, content="Hello, World!")
    assert "Successfully" in result

    # 读取
    result = tools.execute("read_file", file_path=file_path)
    assert "Hello, World!" in result


def test_edit_file(tools, temp_dir):
    """测试编辑文件"""
    file_path = os.path.join(temp_dir, "edit_test.txt")

    # 写入初始内容
    tools.execute("write_file", file_path=file_path, content="Hello, World!")

    # 编辑
    result = tools.execute(
        "edit_file",
        file_path=file_path,
        old_string="Hello",
        new_string="Hi"
    )
    assert "Successfully" in result

    # 验证
    result = tools.execute("read_file", file_path=file_path)
    assert "Hi, World!" in result


def test_edit_file_not_found(tools):
    """测试编辑不存在的文件"""
    result = tools.execute(
        "edit_file",
        file_path="/nonexistent/file.txt",
        old_string="old",
        new_string="new"
    )
    assert "not found" in result.lower()


def test_glob(tools, temp_dir):
    """测试 glob 搜索"""
    # 创建一些文件
    for name in ["test1.py", "test2.py", "readme.md"]:
        Path(temp_dir, name).write_text("content")

    # 搜索 Python 文件
    result = tools.execute("glob", pattern="*.py")
    assert "test1.py" in result
    assert "test2.py" in result
    assert "readme.md" not in result


def test_bash_echo(tools):
    """测试 bash 命令"""
    result = tools.execute("bash", command="echo 'Hello from bash'")
    assert "Hello from bash" in result


def test_bash_timeout(tools):
    """测试 bash 超时"""
    result = tools.execute("bash", command="sleep 10", timeout=1)
    assert "timed out" in result.lower()


def test_unknown_tool(tools):
    """测试未知工具"""
    with pytest.raises(ValueError) as exc:
        tools.execute("unknown_tool")

    assert "Unknown tool" in str(exc.value)
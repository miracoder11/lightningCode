"""
工具系统实现 - MVP 版本
"""

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


@dataclass
class ToolDefinition:
    """工具定义"""
    name: str
    description: str
    parameters: dict  # JSON Schema
    handler: Callable


class ToolRegistry:
    """
    工具注册中心

    管理、注册和执行工具
    """

    def __init__(self, project_root: str | None = None):
        self.tools: dict[str, ToolDefinition] = {}
        self.project_root = Path(project_root) if project_root else Path.cwd()

        # 注册内置工具
        self._register_builtin_tools()

    def _register_builtin_tools(self):
        """注册内置工具"""
        # 文件读取
        self.register(ToolDefinition(
            name="read_file",
            description=(
                "Read the contents of a file. "
                "Returns the file content with line numbers. "
                "Use absolute paths."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "The absolute path to the file to read"
                    },
                    "offset": {
                        "type": "integer",
                        "description": "Line number to start reading from (1-indexed)"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of lines to read"
                    }
                },
                "required": ["file_path"]
            },
            handler=self._read_file
        ))

        # 文件写入
        self.register(ToolDefinition(
            name="write_file",
            description=(
                "Write content to a file. "
                "Creates the file if it doesn't exist, overwrites if it does. "
                "Use absolute paths."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "The absolute path to the file to write"
                    },
                    "content": {
                        "type": "string",
                        "description": "The content to write to the file"
                    }
                },
                "required": ["file_path", "content"]
            },
            handler=self._write_file
        ))

        # 文件编辑
        self.register(ToolDefinition(
            name="edit_file",
            description=(
                "Edit a file by replacing a specific string. "
                "Use this to make targeted edits to existing files. "
                "Use absolute paths."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "The absolute path to the file to edit"
                    },
                    "old_string": {
                        "type": "string",
                        "description": "The exact string to replace"
                    },
                    "new_string": {
                        "type": "string",
                        "description": "The new string to replace with"
                    }
                },
                "required": ["file_path", "old_string", "new_string"]
            },
            handler=self._edit_file
        ))

        # Bash 执行
        self.register(ToolDefinition(
            name="bash",
            description=(
                "Execute a bash command in the project directory. "
                "Use for running tests, git operations, etc. "
                "Commands run in the project root by default."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "The bash command to execute"
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "Timeout in seconds (default: 30)"
                    }
                },
                "required": ["command"]
            },
            handler=self._bash
        ))

        # Glob 搜索
        self.register(ToolDefinition(
            name="glob",
            description=(
                "Find files matching a pattern. "
                "Returns sorted list of matching file paths. "
                "Use glob patterns like **/*.py"
            ),
            parameters={
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "Glob pattern to match files"
                    }
                },
                "required": ["pattern"]
            },
            handler=self._glob
        ))

        # Grep 搜索
        self.register(ToolDefinition(
            name="grep",
            description=(
                "Search for a pattern in files using ripgrep. "
                "Returns matching lines with file paths and line numbers."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "The pattern to search for"
                    },
                    "path": {
                        "type": "string",
                        "description": "The directory to search in (default: project root)"
                    }
                },
                "required": ["pattern"]
            },
            handler=self._grep
        ))

    def register(self, tool: ToolDefinition):
        """注册工具"""
        self.tools[tool.name] = tool

    def get_tool_schemas(self) -> list[dict]:
        """获取所有工具的 Anthropic 格式 schema"""
        schemas = []
        for tool in self.tools.values():
            schemas.append({
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.parameters
            })
        return schemas

    def get_tool_descriptions(self) -> str:
        """获取工具描述文本（用于系统提示）"""
        lines = []
        for name, tool in self.tools.items():
            lines.append(f"- **{name}**: {tool.description}")
        return "\n".join(lines)

    def execute(self, name: str, **kwargs) -> str:
        """执行工具"""
        if name not in self.tools:
            raise ValueError(f"Unknown tool: {name}")

        tool = self.tools[name]
        return tool.handler(**kwargs)

    # ===== 内置工具实现 =====

    def _read_file(
        self,
        file_path: str,
        offset: int | None = None,
        limit: int | None = None
    ) -> str:
        """读取文件内容"""
        path = Path(file_path)

        if not path.exists():
            return f"Error: File not found: {file_path}"

        if not path.is_file():
            return f"Error: Not a file: {file_path}"

        try:
            with open(path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            # 应用 offset 和 limit
            start = (offset - 1) if offset else 0
            end = start + limit if limit else len(lines)
            selected_lines = lines[start:end]

            # 格式化输出（带行号）
            result = []
            for i, line in enumerate(selected_lines, start=start + 1):
                result.append(f"{i:6d}\t{line.rstrip()}")

            return "\n".join(result)

        except Exception as e:
            return f"Error reading file: {str(e)}"

    def _write_file(self, file_path: str, content: str) -> str:
        """写入文件"""
        path = Path(file_path)

        try:
            # 创建父目录
            path.parent.mkdir(parents=True, exist_ok=True)

            with open(path, "w", encoding="utf-8") as f:
                f.write(content)

            return f"Successfully wrote to {file_path}"

        except Exception as e:
            return f"Error writing file: {str(e)}"

    def _edit_file(
        self,
        file_path: str,
        old_string: str,
        new_string: str
    ) -> str:
        """编辑文件"""
        path = Path(file_path)

        if not path.exists():
            return f"Error: File not found: {file_path}"

        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()

            if old_string not in content:
                return f"Error: String not found in file: {old_string[:50]}..."

            # 统计出现次数
            count = content.count(old_string)
            if count > 1:
                return (
                    f"Error: String appears {count} times in file. "
                    "Please provide more context to make it unique."
                )

            # 执行替换
            new_content = content.replace(old_string, new_string, 1)

            with open(path, "w", encoding="utf-8") as f:
                f.write(new_content)

            return f"Successfully edited {file_path}"

        except Exception as e:
            return f"Error editing file: {str(e)}"

    def _bash(
        self,
        command: str,
        timeout: int = 30
    ) -> str:
        """执行 bash 命令"""
        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=timeout
            )

            output = []
            if result.stdout:
                output.append(result.stdout)
            if result.stderr:
                output.append(f"STDERR:\n{result.stderr}")

            output.append(f"Exit code: {result.returncode}")

            return "\n".join(output)

        except subprocess.TimeoutExpired:
            return f"Error: Command timed out after {timeout} seconds"
        except Exception as e:
            return f"Error executing command: {str(e)}"

    def _glob(self, pattern: str) -> str:
        """Glob 搜索文件"""
        try:
            matches = list(self.project_root.glob(pattern))

            if not matches:
                return f"No files found matching: {pattern}"

            # 排序并格式化
            matches.sort(key=lambda p: str(p).lower())
            result = [str(m.relative_to(self.project_root)) for m in matches]

            return "\n".join(result)

        except Exception as e:
            return f"Error in glob search: {str(e)}"

    def _grep(
        self,
        pattern: str,
        path: str | None = None
    ) -> str:
        """Grep 搜索内容"""
        search_path = Path(path) if path else self.project_root

        try:
            # 使用 ripgrep (rg) 如果可用，否则用 grep
            cmd = f"rg -n {pattern} {search_path} 2>/dev/null || grep -rn {pattern} {search_path}"

            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode != 0 and not result.stdout:
                return f"No matches found for: {pattern}"

            return result.stdout or "No matches found"

        except subprocess.TimeoutExpired:
            return "Error: Search timed out"
        except Exception as e:
            return f"Error in grep search: {str(e)}"
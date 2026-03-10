"""
Documentation Generator - AI 驱动的文档生成器

自动生成代码文档、API 文档和 README
"""

import ast
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from ..provider import ClaudeProvider


class DocFormat(Enum):
    """文档格式"""
    MARKDOWN = "markdown"
    RST = "rst"
    HTML = "html"


class DocType(Enum):
    """文档类型"""
    DOCSTRING = "docstring"
    README = "readme"
    API = "api"
    CHANGELOG = "changelog"


@dataclass
class GeneratedDoc:
    """生成的文档"""
    name: str
    content: str
    doc_type: DocType
    format: DocFormat
    target: str | None = None
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "content": self.content,
            "doc_type": self.doc_type.value,
            "format": self.format.value,
            "target": self.target,
            "description": self.description,
        }


@dataclass
class DocResult:
    """文档生成结果"""
    success: bool
    docs: list[GeneratedDoc] = field(default_factory=list)
    source_file: str = ""
    summary: str = ""
    stats: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "docs": [d.to_dict() for d in self.docs],
            "source_file": self.source_file,
            "summary": self.summary,
            "stats": self.stats,
        }


@dataclass
class DocConfig:
    """文档生成配置"""
    format: DocFormat = DocFormat.MARKDOWN
    doc_type: DocType = DocType.DOCSTRING
    include_examples: bool = True
    include_type_hints: bool = True
    include_params: bool = True
    include_returns: bool = True
    include_raises: bool = True
    style: str = "google"  # google, numpy, sphinx


class DocGenerator:
    """
    文档生成器

    使用 AI 自动生成代码文档
    """

    # 文档生成提示模板
    GENERATE_PROMPTS = {
        DocType.DOCSTRING: """Generate comprehensive docstrings for the following code.

Requirements:
1. Follow {style} docstring style
2. Include description of what the function/class does
3. Document all parameters with types and descriptions
4. Document return value with type and description
5. Document any exceptions that may be raised
6. Include usage examples where appropriate
7. Keep descriptions clear and concise

Output the complete code with docstrings added.
""",

        DocType.README: """Generate a comprehensive README.md for the following code/project.

Requirements:
1. Project title and description
2. Installation instructions
3. Quick start / usage examples
4. API reference summary
5. Configuration options
6. Contributing guidelines (if appropriate)
7. License information

Format as Markdown.
""",

        DocType.API: """Generate API documentation for the following code.

Requirements:
1. Document all public functions and classes
2. Include parameter descriptions and types
3. Include return type and description
4. Include example usage
5. Document any exceptions
6. Organize by module/class

Format as {format}.
""",

        DocType.CHANGELOG: """Generate a CHANGELOG.md based on the following code changes.

Requirements:
1. Follow Keep a Changelog format
2. Categorize changes (Added, Changed, Fixed, Removed, etc.)
3. Include version numbers if available
4. Keep entries concise but informative

Format as Markdown.
""",
    }

    def __init__(
        self,
        provider: ClaudeProvider,
        config: DocConfig | None = None,
    ):
        """初始化文档生成器"""
        self._provider = provider
        self._config = config or DocConfig()
        self._project_root = Path.cwd()

    def set_project_root(self, path: Path | str):
        """设置项目根目录"""
        self._project_root = Path(path)

    def generate_docstring(
        self,
        code: str,
        file_path: str | Path | None = None,
        config: DocConfig | None = None,
    ) -> DocResult:
        """
        为代码生成文档字符串

        Args:
            code: 源代码
            file_path: 源文件路径
            config: 文档配置

        Returns:
            文档生成结果
        """
        config = config or self._config

        if not code.strip():
            return DocResult(
                success=False,
                summary="No code to generate documentation for.",
                stats={"error": 1},
            )

        prompt = self._build_docstring_prompt(code, config)

        try:
            response = self._provider.chat([
                {
                    "role": "system",
                    "content": "You are a technical writer specializing in code documentation. Generate clear, comprehensive documentation.",
                },
                {"role": "user", "content": prompt},
            ])

            content = response.get("content", "")

            return self._parse_docstring_response(content, str(file_path) if file_path else "unknown")

        except Exception as e:
            return DocResult(
                success=False,
                summary=f"Documentation generation failed: {e}",
                stats={"error": 1},
            )

    def generate_readme(
        self,
        code: str,
        project_name: str = "",
        config: DocConfig | None = None,
    ) -> DocResult:
        """
        生成 README 文档

        Args:
            code: 源代码
            project_name: 项目名称
            config: 文档配置

        Returns:
            文档生成结果
        """
        config = config or DocConfig(doc_type=DocType.README)

        prompt = self._build_readme_prompt(code, project_name, config)

        try:
            response = self._provider.chat([
                {
                    "role": "system",
                    "content": "You are a technical writer. Create clear, comprehensive README documentation.",
                },
                {"role": "user", "content": prompt},
            ])

            content = response.get("content", "")

            doc = GeneratedDoc(
                name="README.md",
                content=content,
                doc_type=DocType.README,
                format=DocFormat.MARKDOWN,
                description=f"README for {project_name or 'project'}",
            )

            return DocResult(
                success=True,
                docs=[doc],
                summary="README generated successfully",
                stats={"docs": 1},
            )

        except Exception as e:
            return DocResult(
                success=False,
                summary=f"README generation failed: {e}",
                stats={"error": 1},
            )

    def generate_api_docs(
        self,
        code: str,
        module_name: str = "",
        config: DocConfig | None = None,
    ) -> DocResult:
        """
        生成 API 文档

        Args:
            code: 源代码
            module_name: 模块名称
            config: 文档配置

        Returns:
            文档生成结果
        """
        config = config or DocConfig(doc_type=DocType.API)

        prompt = self._build_api_prompt(code, module_name, config)

        try:
            response = self._provider.chat([
                {
                    "role": "system",
                    "content": "You are a technical writer. Create comprehensive API documentation.",
                },
                {"role": "user", "content": prompt},
            ])

            content = response.get("content", "")

            doc = GeneratedDoc(
                name=f"API_{module_name or 'docs'}.md",
                content=content,
                doc_type=DocType.API,
                format=config.format,
                target=module_name,
                description=f"API documentation for {module_name or 'module'}",
            )

            return DocResult(
                success=True,
                docs=[doc],
                summary="API documentation generated successfully",
                stats={"docs": 1},
            )

        except Exception as e:
            return DocResult(
                success=False,
                summary=f"API documentation generation failed: {e}",
                stats={"error": 1},
            )

    def generate_for_file(
        self,
        file_path: str | Path,
        config: DocConfig | None = None,
    ) -> DocResult:
        """
        为文件生成文档

        Args:
            file_path: 文件路径
            config: 文档配置

        Returns:
            文档生成结果
        """
        file_path = Path(file_path)

        if not file_path.exists():
            return DocResult(
                success=False,
                source_file=str(file_path),
                summary=f"File not found: {file_path}",
                stats={"error": 1},
            )

        try:
            code = file_path.read_text(encoding="utf-8")
        except Exception as e:
            return DocResult(
                success=False,
                source_file=str(file_path),
                summary=f"Failed to read file: {e}",
                stats={"error": 1},
            )

        config = config or self._config

        if config.doc_type == DocType.DOCSTRING:
            return self.generate_docstring(code, file_path, config)
        elif config.doc_type == DocType.README:
            return self.generate_readme(code, file_path.stem, config)
        elif config.doc_type == DocType.API:
            return self.generate_api_docs(code, file_path.stem, config)
        else:
            return self.generate_docstring(code, file_path, config)

    def _build_docstring_prompt(self, code: str, config: DocConfig) -> str:
        """构建文档字符串生成提示"""
        base_prompt = self.GENERATE_PROMPTS[DocType.DOCSTRING].format(
            style=config.style
        )

        options = []
        if config.include_examples:
            options.append("Include usage examples")
        if config.include_type_hints:
            options.append("Include type hints")
        if config.include_params:
            options.append("Document all parameters")
        if config.include_returns:
            options.append("Document return values")
        if config.include_raises:
            options.append("Document exceptions")

        options_text = "\n".join(f"- {opt}" for opt in options)

        return f"""{base_prompt}

Additional requirements:
{options_text}

Code to document:
```python
{code}
```

Output the code with comprehensive docstrings added.
"""

    def _build_readme_prompt(self, code: str, project_name: str, config: DocConfig) -> str:
        """构建 README 生成提示"""
        base_prompt = self.GENERATE_PROMPTS[DocType.README]

        return f"""{base_prompt}

Project name: {project_name or 'Unknown'}

Code/Project information:
```
{code[:5000]}  # Limit code length for README
```

Generate a comprehensive README.md file.
"""

    def _build_api_prompt(self, code: str, module_name: str, config: DocConfig) -> str:
        """构建 API 文档生成提示"""
        format_name = config.format.value if config.format == DocFormat.RST else "Markdown"
        base_prompt = self.GENERATE_PROMPTS[DocType.API].format(format=format_name)

        return f"""{base_prompt}

Module name: {module_name or 'Unknown'}

Code:
```python
{code}
```

Generate comprehensive API documentation.
"""

    def _parse_docstring_response(self, response: str, source_file: str) -> DocResult:
        """解析文档字符串响应"""
        # 提取代码块
        code_blocks = re.findall(r"```(?:python)?\s*(.*?)```", response, re.DOTALL)

        docs: list[GeneratedDoc] = []

        if code_blocks:
            for i, block in enumerate(code_blocks):
                docs.append(GeneratedDoc(
                    name=f"docstring_{i}",
                    content=block.strip(),
                    doc_type=DocType.DOCSTRING,
                    format=DocFormat.MARKDOWN,
                    target=source_file,
                ))
        else:
            docs.append(GeneratedDoc(
                name="docstring",
                content=response,
                doc_type=DocType.DOCSTRING,
                format=DocFormat.MARKDOWN,
                target=source_file,
            ))

        return DocResult(
            success=True,
            docs=docs,
            source_file=source_file,
            summary=f"Generated documentation for {len(docs)} section(s)",
            stats={"docs": len(docs)},
        )


# 导出
__all__ = [
    "DocGenerator",
    "DocConfig",
    "DocResult",
    "DocFormat",
    "DocType",
    "GeneratedDoc",
]

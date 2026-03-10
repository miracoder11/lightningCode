"""
Documentation Generator 测试
"""

import pytest
from unittest.mock import Mock, patch
from pathlib import Path

from lightning_code.docs import (
    DocGenerator,
    DocConfig,
    DocResult,
    DocFormat,
    DocType,
)
from lightning_code.docs.generator import GeneratedDoc


class TestEnums:
    """测试枚举"""

    def test_format_values(self):
        """测试文档格式枚举"""
        assert DocFormat.MARKDOWN.value == "markdown"
        assert DocFormat.RST.value == "rst"
        assert DocFormat.HTML.value == "html"

    def test_type_values(self):
        """测试文档类型枚举"""
        assert DocType.DOCSTRING.value == "docstring"
        assert DocType.README.value == "readme"
        assert DocType.API.value == "api"
        assert DocType.CHANGELOG.value == "changelog"


class TestGeneratedDoc:
    """测试生成文档类"""

    def test_create_generated_doc(self):
        """创建生成文档"""
        doc = GeneratedDoc(
            name="test_doc",
            content="# Test\n\nContent",
            doc_type=DocType.README,
            format=DocFormat.MARKDOWN,
            target="test.py",
        )

        assert doc.name == "test_doc"
        assert doc.doc_type == DocType.README
        assert doc.format == DocFormat.MARKDOWN

    def test_to_dict(self):
        """序列化"""
        doc = GeneratedDoc(
            name="api_doc",
            content="API content",
            doc_type=DocType.API,
            format=DocFormat.MARKDOWN,
            description="API docs",
        )

        data = doc.to_dict()

        assert data["name"] == "api_doc"
        assert data["doc_type"] == "api"
        assert data["description"] == "API docs"


class TestDocResult:
    """测试文档结果类"""

    def test_create_result(self):
        """创建结果"""
        result = DocResult(
            success=True,
            summary="Test summary",
            stats={"docs": 3},
        )

        assert result.success is True
        assert result.summary == "Test summary"

    def test_to_dict(self):
        """序列化"""
        result = DocResult(
            success=True,
            docs=[
                GeneratedDoc(
                    name="doc1",
                    content="content1",
                    doc_type=DocType.DOCSTRING,
                    format=DocFormat.MARKDOWN,
                )
            ],
            summary="Test",
            stats={"docs": 1},
        )

        data = result.to_dict()

        assert data["success"] is True
        assert len(data["docs"]) == 1


class TestDocConfig:
    """测试文档配置类"""

    def test_default_config(self):
        """默认配置"""
        config = DocConfig()

        assert config.format == DocFormat.MARKDOWN
        assert config.doc_type == DocType.DOCSTRING
        assert config.include_examples is True
        assert config.style == "google"

    def test_custom_config(self):
        """自定义配置"""
        config = DocConfig(
            format=DocFormat.RST,
            doc_type=DocType.API,
            style="numpy",
            include_examples=False,
        )

        assert config.format == DocFormat.RST
        assert config.doc_type == DocType.API
        assert config.style == "numpy"
        assert config.include_examples is False


class TestDocGenerator:
    """测试文档生成器"""

    @pytest.fixture
    def mock_provider(self):
        """模拟 Provider"""
        provider = Mock(spec=["chat"])
        provider.chat.return_value = {
            "content": """
```python
def add(a: int, b: int) -> int:
    \"\"\"Add two numbers.

    Args:
        a: First number.
        b: Second number.

    Returns:
        The sum of a and b.

    Examples:
        >>> add(1, 2)
        3
    \"\"\"
    return a + b
```
"""
        }
        return provider

    @pytest.fixture
    def generator(self, mock_provider):
        """创建生成器"""
        return DocGenerator(mock_provider)

    def test_create_generator(self, mock_provider):
        """创建生成器"""
        gen = DocGenerator(mock_provider)
        assert gen._provider == mock_provider

    def test_generate_docstring_empty_code(self, generator):
        """生成空代码的文档"""
        result = generator.generate_docstring("")

        assert result.success is False
        assert "No code" in result.summary

    def test_generate_docstring(self, generator, mock_provider):
        """生成文档字符串"""
        code = "def add(a, b): return a + b"
        result = generator.generate_docstring(code)

        assert result.success is True
        assert mock_provider.chat.called

    def test_generate_docstring_with_config(self, generator, mock_provider):
        """使用配置生成文档字符串"""
        code = "def multiply(a, b): return a * b"
        config = DocConfig(
            style="numpy",
            include_examples=False,
        )

        result = generator.generate_docstring(code, config=config)

        assert result.success is True

    def test_generate_readme(self, generator, mock_provider):
        """生成 README"""
        code = "def main(): pass"
        result = generator.generate_readme(code, "TestProject")

        assert result.success is True
        assert len(result.docs) == 1
        assert result.docs[0].name == "README.md"

    def test_generate_api_docs(self, generator, mock_provider):
        """生成 API 文档"""
        code = """
def add(a, b): return a + b
def subtract(a, b): return a - b
"""
        result = generator.generate_api_docs(code, "math_utils")

        assert result.success is True
        assert len(result.docs) == 1

    def test_generate_for_file_not_found(self, generator):
        """文件不存在"""
        result = generator.generate_for_file("/nonexistent/file.py")

        assert result.success is False
        assert "not found" in result.summary.lower()

    def test_generate_for_file(self, generator, mock_provider, tmp_path):
        """为文件生成文档"""
        test_file = tmp_path / "utils.py"
        test_file.write_text("def helper(): pass\n")

        result = generator.generate_for_file(test_file)

        assert result.success is True
        assert result.source_file == str(test_file)

    def test_generate_for_file_readme(self, generator, mock_provider, tmp_path):
        """为文件生成 README"""
        test_file = tmp_path / "project.py"
        test_file.write_text("def main(): pass\n")

        config = DocConfig(doc_type=DocType.README)
        result = generator.generate_for_file(test_file, config)

        assert result.success is True

    def test_provider_error(self, mock_provider):
        """Provider 错误处理"""
        mock_provider.chat.side_effect = Exception("API error")
        generator = DocGenerator(mock_provider)

        result = generator.generate_docstring("def test(): pass")

        assert result.success is False
        assert "failed" in result.summary.lower() or "error" in result.summary.lower()

    def test_set_project_root(self, generator, tmp_path):
        """设置项目根目录"""
        generator.set_project_root(tmp_path)
        assert generator._project_root == tmp_path

    def test_parse_docstring_response(self, generator):
        """解析文档字符串响应"""
        response = """
```python
def test():
    \"\"\"Test function.\"\"\"
    pass
```
"""
        result = generator._parse_docstring_response(response, "test.py")

        assert result.success is True
        assert len(result.docs) >= 1


class TestDifferentFormats:
    """测试不同文档格式"""

    @pytest.fixture
    def mock_provider(self):
        """模拟 Provider"""
        provider = Mock(spec=["chat"])
        provider.chat.return_value = {"content": "# Documentation\n\nContent here."}
        return provider

    def test_markdown_format(self, mock_provider):
        """Markdown 格式"""
        config = DocConfig(format=DocFormat.MARKDOWN)
        generator = DocGenerator(mock_provider, config)
        result = generator.generate_readme("code", "project")

        assert result.success is True

    def test_rst_format(self, mock_provider):
        """RST 格式"""
        config = DocConfig(format=DocFormat.RST)
        generator = DocGenerator(mock_provider, config)
        result = generator.generate_api_docs("def test(): pass", "module", config)

        assert result.success is True

"""
Test Generator 测试
"""

import pytest
from unittest.mock import Mock, patch
from pathlib import Path

from lightning_code.testing import (
    TestGenerator,
    TestConfig,
    TestResult,
    TestFramework,
    TestType,
)
from lightning_code.testing.generator import GeneratedTest, TestGen


class TestEnums:
    """测试枚举"""

    def test_framework_values(self):
        """测试框架枚举"""
        assert TestFramework.PYTEST.value == "pytest"
        assert TestFramework.UNITTEST.value == "unittest"
        assert TestFramework.JEST.value == "jest"

    def test_type_values(self):
        """测试类型枚举"""
        assert TestType.UNIT.value == "unit"
        assert TestType.INTEGRATION.value == "integration"
        assert TestType.E2E.value == "e2e"


class TestGeneratedTestClass:
    """测试生成测试类"""

    def test_create_generated_test(self):
        """创建生成测试"""
        test = GeneratedTest(
            name="test_example",
            code="def test_example(): pass",
            test_type=TestType.UNIT,
            target_function="example",
        )

        assert test.name == "test_example"
        assert test.test_type == TestType.UNIT
        assert test.target_function == "example"

    def test_to_dict(self):
        """序列化"""
        test = GeneratedTest(
            name="test_example",
            code="def test_example(): pass",
            test_type=TestType.UNIT,
            imports=["import pytest"],
        )

        data = test.to_dict()

        assert data["name"] == "test_example"
        assert data["test_type"] == "unit"
        assert "import pytest" in data["imports"]


class TestTestResultClass:
    """测试结果类"""

    def test_create_result(self):
        """创建结果"""
        result = TestResult(
            success=True,
            summary="Test summary",
            stats={"total": 5},
        )

        assert result.success is True
        assert result.summary == "Test summary"

    def test_to_dict(self):
        """序列化"""
        result = TestResult(
            success=True,
            tests=[
                GeneratedTest(
                    name="test_1",
                    code="pass",
                    test_type=TestType.UNIT,
                )
            ],
            summary="Test",
            stats={"total": 1},
        )

        data = result.to_dict()

        assert data["success"] is True
        assert len(data["tests"]) == 1

    def test_get_full_code(self):
        """获取完整代码"""
        result = TestResult(
            success=True,
            tests=[
                GeneratedTest(
                    name="test_1",
                    code="def test_1(): pass",
                    test_type=TestType.UNIT,
                    imports=["import pytest"],
                ),
                GeneratedTest(
                    name="test_2",
                    code="def test_2(): pass",
                    test_type=TestType.UNIT,
                ),
            ],
        )

        code = result.get_full_code()

        assert "import pytest" in code
        assert "def test_1" in code
        assert "def test_2" in code


class TestTestConfigClass:
    """测试配置类"""

    def test_default_config(self):
        """默认配置"""
        config = TestConfig()

        assert config.framework == TestFramework.PYTEST
        assert config.test_type == TestType.UNIT
        assert config.include_edge_cases is True
        assert config.include_mocks is True

    def test_custom_config(self):
        """自定义配置"""
        config = TestConfig(
            framework=TestFramework.JEST,
            max_tests_per_function=3,
            include_fixtures=False,
        )

        assert config.framework == TestFramework.JEST
        assert config.max_tests_per_function == 3
        assert config.include_fixtures is False


class TestTestGeneratorClass:
    """测试生成器"""

    @pytest.fixture
    def mock_provider(self):
        """模拟 Provider"""
        provider = Mock(spec=["chat"])
        provider.chat.return_value = {
            "content": """
```python
import pytest
from mymodule import add

def test_add_normal():
    '''Test normal addition'''
    assert add(1, 2) == 3

def test_add_edge_case():
    '''Test edge cases'''
    assert add(0, 0) == 0
    assert add(-1, 1) == 0
```
"""
        }
        return provider

    @pytest.fixture
    def generator(self, mock_provider):
        """创建生成器"""
        return TestGenerator(mock_provider)

    def test_create_generator(self, mock_provider):
        """创建生成器"""
        gen = TestGenerator(mock_provider)
        assert gen._provider == mock_provider

    def test_generate_tests_empty_code(self, generator):
        """生成空代码的测试"""
        result = generator.generate_tests("")

        assert result.success is False
        assert "No code" in result.summary

    def test_generate_tests(self, generator, mock_provider):
        """生成测试"""
        code = """
def add(a, b):
    return a + b
"""
        result = generator.generate_tests(code)

        assert result.success is True
        assert mock_provider.chat.called

    def test_generate_tests_with_config(self, generator, mock_provider):
        """使用配置生成测试"""
        code = "def multiply(a, b): return a * b"
        config = TestConfig(
            framework=TestFramework.UNITTEST,
            max_tests_per_function=3,
        )

        result = generator.generate_tests(code, config=config)

        assert result.success is True

    def test_generate_tests_for_file_not_found(self, generator):
        """文件不存在"""
        result = generator.generate_tests_for_file("/nonexistent/file.py")

        assert result.success is False
        assert "not found" in result.summary.lower()

    def test_generate_tests_for_file(self, generator, mock_provider, tmp_path):
        """为文件生成测试"""
        test_file = tmp_path / "math_utils.py"
        test_file.write_text("def add(a, b): return a + b\n")

        result = generator.generate_tests_for_file(test_file)

        assert result.success is True
        assert result.source_file == str(test_file)

    def test_extract_functions(self, generator):
        """提取函数"""
        code = """
def add(a: int, b: int) -> int:
    return a + b

def greet(name):
    print(f"Hello, {name}")
"""
        functions = generator._extract_functions(code)

        assert len(functions) == 2
        assert functions[0]["name"] == "add"
        assert functions[1]["name"] == "greet"

    def test_extract_classes(self, generator):
        """提取类"""
        code = """
class Calculator:
    def add(self, a, b):
        return a + b

    def subtract(self, a, b):
        return a - b
"""
        classes = generator._extract_classes(code)

        assert len(classes) == 1
        assert classes[0]["name"] == "Calculator"
        assert "add" in classes[0]["methods"]

    def test_parse_generated_tests(self, generator):
        """解析生成的测试"""
        response = """
```python
import pytest

def test_example():
    assert True

def test_another():
    assert 1 == 1
```
"""
        result = generator._parse_generated_tests(response, "test_file.py")

        assert result.success is True
        assert len(result.tests) >= 1

    def test_provider_error(self, mock_provider):
        """Provider 错误处理"""
        mock_provider.chat.side_effect = Exception("API error")
        generator = TestGenerator(mock_provider)

        result = generator.generate_tests("def test(): pass")

        assert result.success is False
        assert "failed" in result.summary.lower() or "error" in result.summary.lower()

    def test_set_project_root(self, generator, tmp_path):
        """设置项目根目录"""
        generator.set_project_root(tmp_path)
        assert generator._project_root == tmp_path


class TestDifferentFrameworks:
    """测试不同框架"""

    @pytest.fixture
    def mock_provider(self):
        """模拟 Provider"""
        provider = Mock(spec=["chat"])
        provider.chat.return_value = {"content": "```python\ndef test_x(): pass\n```"}
        return provider

    def test_pytest_framework(self, mock_provider):
        """Pytest 框架"""
        config = TestConfig(framework=TestFramework.PYTEST)
        generator = TestGenerator(mock_provider, config)
        result = generator.generate_tests("def add(a, b): return a + b")

        assert result.success is True

    def test_unittest_framework(self, mock_provider):
        """Unittest 框架"""
        config = TestConfig(framework=TestFramework.UNITTEST)
        generator = TestGenerator(mock_provider, config)
        result = generator.generate_tests("def add(a, b): return a + b")

        assert result.success is True

    def test_jest_framework(self, mock_provider):
        """Jest 框架"""
        config = TestConfig(framework=TestFramework.JEST)
        generator = TestGenerator(mock_provider, config)
        result = generator.generate_tests("function add(a, b) { return a + b; }")

        assert result.success is True

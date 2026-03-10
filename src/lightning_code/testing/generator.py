"""
Test Generator - AI 驱动的测试生成器

自动生成高质量的单元测试
"""

import ast
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from ..provider import ClaudeProvider


class TestGenFramework(Enum):
    """测试框架"""
    PYTEST = "pytest"
    UNITTEST = "unittest"
    JEST = "jest"
    VITEST = "vitest"
    JUNIT = "junit"


class TestGenType(Enum):
    """测试类型"""
    UNIT = "unit"
    INTEGRATION = "integration"
    E2E = "e2e"
    PROPERTY = "property"


@dataclass
class GeneratedTest:
    """生成的测试"""
    name: str
    code: str
    test_type: TestGenType
    target_function: str | None = None
    description: str = ""
    imports: list[str] = field(default_factory=list)
    fixtures: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "code": self.code,
            "test_type": self.test_type.value,
            "target_function": self.target_function,
            "description": self.description,
            "imports": self.imports,
            "fixtures": self.fixtures,
        }


@dataclass
class TestGenResult:
    """测试生成结果"""
    success: bool
    tests: list[GeneratedTest] = field(default_factory=list)
    source_file: str = ""
    summary: str = ""
    stats: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "tests": [t.to_dict() for t in self.tests],
            "source_file": self.source_file,
            "summary": self.summary,
            "stats": self.stats,
        }

    def get_full_code(self) -> str:
        """获取完整测试代码"""
        lines = []

        # 添加导入
        all_imports = set()
        for test in self.tests:
            all_imports.update(test.imports)

        for imp in sorted(all_imports):
            lines.append(imp)

        if all_imports:
            lines.append("")

        # 添加 fixtures
        for test in self.tests:
            for fixture in test.fixtures:
                lines.append(fixture)
                lines.append("")

        # 添加测试
        for test in self.tests:
            lines.append(test.code)
            lines.append("")

        return "\n".join(lines)


@dataclass
class TestGenConfig:
    """测试生成配置"""
    framework: TestGenFramework = TestGenFramework.PYTEST
    test_type: TestGenType = TestGenType.UNIT
    include_edge_cases: bool = True
    include_mocks: bool = True
    include_fixtures: bool = True
    max_tests_per_function: int = 5
    include_docstrings: bool = True
    include_type_hints: bool = True


class TestGen:
    """
    测试生成器

    使用 AI 自动生成高质量的测试代码
    """

    # 测试生成提示模板
    GENERATE_PROMPTS = {
        TestGenFramework.PYTEST: """Generate pytest unit tests for the following code.

Requirements:
1. Use pytest framework with proper fixtures
2. Include test for normal cases
3. Include tests for edge cases (empty input, None, boundary values)
4. Include tests for error cases (invalid input, exceptions)
5. Use descriptive test names following pattern: test_<function>_<scenario>
6. Add docstrings explaining what each test validates
7. Use parametrize for similar test cases
8. Mock external dependencies if any

Output format:
```python
# Imports
import pytest
from module import function

# Fixtures
@pytest.fixture
def sample_data():
    ...

# Tests
def test_function_normal_case():
    '''Test normal operation'''
    ...

def test_function_edge_case():
    '''Test edge cases'''
    ...
```
""",

        TestGenFramework.UNITTEST: """Generate unittest tests for the following code.

Requirements:
1. Use unittest.TestCase class
2. Include setUp and tearDown if needed
3. Test normal cases, edge cases, and error cases
4. Use descriptive test method names
5. Add docstrings

Output format:
```python
import unittest
from module import function

class TestFunction(unittest.TestCase):
    def setUp(self):
        ...

    def test_normal_case(self):
        '''Test normal operation'''
        ...

    def test_edge_case(self):
        '''Test edge cases'''
        ...
```
""",

        TestGenFramework.JEST: """Generate Jest tests for the following JavaScript/TypeScript code.

Requirements:
1. Use Jest framework with describe/it pattern
2. Include beforeEach/afterEach if needed
3. Test normal cases, edge cases, and error cases
4. Use descriptive test names
5. Mock external dependencies

Output format:
```javascript
import { function } from './module';

describe('function', () => {
    beforeEach(() => {
        ...
    });

    it('should handle normal case', () => {
        ...
    });

    it('should handle edge case', () => {
        ...
    });
});
```
""",
    }

    def __init__(
        self,
        provider: ClaudeProvider,
        config: TestGenConfig | None = None,
    ):
        """初始化测试生成器"""
        self._provider = provider
        self._config = config or TestGenConfig()
        self._project_root = Path.cwd()

    def set_project_root(self, path: Path | str):
        """设置项目根目录"""
        self._project_root = Path(path)

    def generate_tests(
        self,
        code: str,
        file_path: str | Path | None = None,
        config: TestGenConfig | None = None,
    ) -> TestGenResult:
        """
        为代码生成测试

        Args:
            code: 源代码
            file_path: 源文件路径（可选）
            config: 测试配置

        Returns:
            测试生成结果
        """
        config = config or self._config

        if not code.strip():
            return TestGenResult(
                success=False,
                summary="No code to generate tests for.",
                stats={"error": 1},
            )

        # 提取函数/类信息
        functions = self._extract_functions(code)
        classes = self._extract_classes(code)

        # 构建生成提示
        prompt = self._build_generate_prompt(code, functions, classes, config)

        try:
            response = self._provider.chat([
                {
                    "role": "system",
                    "content": "You are an expert test engineer. Generate comprehensive, high-quality tests following best practices.",
                },
                {"role": "user", "content": prompt},
            ])

            content = response.get("content", "")

            # 解析生成的测试
            return self._parse_generated_tests(content, str(file_path) if file_path else "unknown")

        except Exception as e:
            return TestGenResult(
                success=False,
                summary=f"Test generation failed: {e}",
                stats={"error": 1},
            )

    def generate_tests_for_file(
        self,
        file_path: str | Path,
        config: TestGenConfig | None = None,
    ) -> TestGenResult:
        """
        为文件生成测试

        Args:
            file_path: 源文件路径
            config: 测试配置

        Returns:
            测试生成结果
        """
        file_path = Path(file_path)

        if not file_path.exists():
            return TestGenResult(
                success=False,
                source_file=str(file_path),
                summary=f"File not found: {file_path}",
                stats={"error": 1},
            )

        try:
            code = file_path.read_text(encoding="utf-8")
        except Exception as e:
            return TestGenResult(
                success=False,
                source_file=str(file_path),
                summary=f"Failed to read file: {e}",
                stats={"error": 1},
            )

        result = self.generate_tests(code, file_path, config)
        result.source_file = str(file_path)
        return result

    def _extract_functions(self, code: str) -> list[dict[str, Any]]:
        """提取函数信息"""
        functions = []

        try:
            tree = ast.parse(code)

            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    # 获取函数参数
                    args = []
                    for arg in node.args.args:
                        args.append({
                            "name": arg.arg,
                            "annotation": ast.unparse(arg.annotation) if arg.annotation else None,
                        })

                    # 获取返回类型
                    returns = ast.unparse(node.returns) if node.returns else None

                    functions.append({
                        "name": node.name,
                        "args": args,
                        "returns": returns,
                        "docstring": ast.get_docstring(node),
                        "line": node.lineno,
                    })

        except SyntaxError:
            # 如果解析失败，使用正则表达式
            pattern = r"def\s+(\w+)\s*\(([^)]*)\)"
            for match in re.finditer(pattern, code):
                functions.append({
                    "name": match.group(1),
                    "args": match.group(2).split(",") if match.group(2) else [],
                    "line": code[:match.start()].count("\n") + 1,
                })

        return functions

    def _extract_classes(self, code: str) -> list[dict[str, Any]]:
        """提取类信息"""
        classes = []

        try:
            tree = ast.parse(code)

            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    # 获取类方法
                    methods = []
                    for item in node.body:
                        if isinstance(item, ast.FunctionDef):
                            methods.append(item.name)

                    classes.append({
                        "name": node.name,
                        "methods": methods,
                        "docstring": ast.get_docstring(node),
                        "line": node.lineno,
                    })

        except SyntaxError:
            # 如果解析失败，使用正则表达式
            pattern = r"class\s+(\w+)(?:\([^)]*\))?:"
            for match in re.finditer(pattern, code):
                classes.append({
                    "name": match.group(1),
                    "line": code[:match.start()].count("\n") + 1,
                })

        return classes

    def _build_generate_prompt(
        self,
        code: str,
        functions: list[dict],
        classes: list[dict],
        config: TestGenConfig,
    ) -> str:
        """构建生成提示"""
        base_prompt = self.GENERATE_PROMPTS.get(
            config.framework,
            self.GENERATE_PROMPTS[TestGenFramework.PYTEST],
        )

        # 添加函数/类信息
        info_lines = ["\nSource code to test:\n```python" if config.framework in [TestGenFramework.PYTEST, TestGenFramework.UNITTEST] else "\nSource code to test:\n```javascript"]
        info_lines.append(code)
        info_lines.append("```\n")

        if functions:
            info_lines.append("\nFunctions to test:")
            for func in functions:
                info_lines.append(f"- {func['name']}")

        if classes:
            info_lines.append("\nClasses to test:")
            for cls in classes:
                info_lines.append(f"- {cls['name']}")
                if cls.get("methods"):
                    for method in cls["methods"]:
                        if not method.startswith("_") or method.startswith("__init__"):
                            info_lines.append(f"  - {method}")

        # 添加配置选项
        if config.include_edge_cases:
            info_lines.append("\nPlease include tests for edge cases.")
        if config.include_mocks:
            info_lines.append("Please mock external dependencies.")
        if config.max_tests_per_function:
            info_lines.append(f"Generate at most {config.max_tests_per_function} tests per function.")

        return base_prompt + "\n".join(info_lines)

    def _parse_generated_tests(self, response: str, source_file: str) -> TestGenResult:
        """解析生成的测试"""
        tests: list[GeneratedTest] = []

        # 提取代码块
        code_blocks = re.findall(r"```(?:python|javascript)?\s*(.*?)```", response, re.DOTALL)

        if not code_blocks:
            # 尝试直接解析整个响应
            code_blocks = [response]

        for block in code_blocks:
            code = block.strip()
            if not code:
                continue

            # 提取测试函数
            test_pattern = r"(?:def\s+(test_\w+)|it\s*\(\s*['\"]([^'\"]+)['\"])"
            matches = list(re.finditer(test_pattern, code))

            if matches:
                # 提取导入
                imports = re.findall(r"^(?:import|from)\s+.+$", code, re.MULTILINE)

                # 提取 fixtures
                fixtures = re.findall(r"@pytest\.fixture.*?(?=\n@|\ndef |$)", code, re.DOTALL)

                for match in matches:
                    test_name = match.group(1) or match.group(2)
                    tests.append(GeneratedTest(
                        name=test_name,
                        code=code,
                        test_type=TestGenType.UNIT,
                        description=f"Test for {test_name}",
                        imports=imports,
                        fixtures=fixtures,
                    ))
                break  # 只使用第一个有效的代码块

        if not tests:
            # 如果没有找到测试，创建一个包含整个代码块的测试
            if code_blocks:
                tests.append(GeneratedTest(
                    name="generated_tests",
                    code=code_blocks[0].strip(),
                    test_type=TestGenType.UNIT,
                    description="Generated test suite",
                ))

        # 计算统计
        stats = {
            "total_tests": len(tests),
            "test_functions": sum(len(re.findall(r"(?:def test_|it\s*\()", t.code)) for t in tests),
        }

        return TestGenResult(
            success=True,
            tests=tests,
            source_file=source_file,
            summary=f"Generated {stats['test_functions']} test functions",
            stats=stats,
        )


# 导出
__all__ = [
    "TestGen",
    "TestGenConfig",
    "TestGenResult",
    "TestGenFramework",
    "TestGenType",
    "GeneratedTest",
]

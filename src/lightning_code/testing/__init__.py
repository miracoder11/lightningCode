"""
Test Generator - AI 驱动的测试生成

自动生成单元测试、集成测试和端到端测试
"""

from .generator import (
    TestGen,
    TestGenConfig,
    TestGenResult,
    TestGenFramework,
    TestGenType,
)

# 保持向后兼容的别名
TestGenerator = TestGen
TestConfig = TestGenConfig
TestResult = TestGenResult
TestFramework = TestGenFramework
TestType = TestGenType

__all__ = [
    "TestGenerator",
    "TestConfig",
    "TestResult",
    "TestFramework",
    "TestType",
    # 新名称
    "TestGen",
    "TestGenConfig",
    "TestGenResult",
    "TestGenFramework",
    "TestGenType",
]

"""
Reflexion 记忆测试
"""

import pytest
import tempfile
from pathlib import Path

from lightning_code.memory.reflexion import ReflexionMemory, Reflection


class TestReflection:
    """测试 Reflection"""

    def test_create_reflection(self):
        """创建反思记录"""
        r = Reflection(
            id="refl_001",
            error_type="FileNotFoundError",
            error_context="尝试读取不存在的配置文件",
            reflection="在读取文件前应先检查文件是否存在",
            suggested_action="使用 file_exists 工具先验证",
        )

        assert r.id == "refl_001"
        assert r.error_type == "FileNotFoundError"
        assert r.success_count == 0

    def test_reflection_serialization(self):
        """反思记录序列化"""
        r = Reflection(
            id="refl_002",
            error_type="SyntaxError",
            error_context="代码有语法错误",
            reflection="运行前先用 linter 检查",
            suggested_action="使用 ruff 检查语法",
        )

        data = r.to_dict()
        loaded = Reflection.from_dict(data)

        assert loaded.id == "refl_002"
        assert loaded.error_type == "SyntaxError"


class TestReflexionMemory:
    """测试 ReflexionMemory"""

    def test_add_reflection(self):
        """添加反思"""
        memory = ReflexionMemory()

        r = memory.add_reflection(
            error_type="FileNotFoundError",
            error_context="配置文件不存在",
            reflection="先检查文件",
            suggested_action="file_exists()",
        )

        assert r.id == "refl_0001"
        assert len(memory._reflections) == 1

    def test_get_reflections(self):
        """获取反思"""
        memory = ReflexionMemory()

        memory.add_reflection("TypeError", "类型错误", "检查类型", "isinstance()")
        memory.add_reflection("FileNotFoundError", "文件不存在", "先检查", "exists()")
        memory.add_reflection("ValueError", "值错误", "验证值", "validate()")

        # 获取所有
        all_reflections = memory.get_reflections()
        assert len(all_reflections) == 3

        # 按类型过滤
        file_reflections = memory.get_reflections(error_type="File")
        assert len(file_reflections) == 1
        assert file_reflections[0].error_type == "FileNotFoundError"

    def test_get_relevant_reflections(self):
        """获取相关反思"""
        memory = ReflexionMemory()

        memory.add_reflection("FileNotFoundError", "file not found", "check first", "exists()")
        memory.add_reflection("SyntaxError", "syntax issue", "use linter", "ruff")

        results = memory.get_relevant_reflections("Error: FileNotFoundError: config.yaml")
        assert len(results) >= 1
        assert results[0].error_type == "FileNotFoundError"

    def test_record_success_failure(self):
        """记录成功/失败"""
        memory = ReflexionMemory()

        r = memory.add_reflection("TestError", "test", "reflection", "action")

        memory.record_success(r.id)
        assert r.success_count == 1

        memory.record_failure(r.id)
        assert r.fail_count == 1

    def test_format_context_for_prompt(self):
        """格式化为 prompt 上下文"""
        memory = ReflexionMemory()

        memory.add_reflection(
            "FileNotFoundError",
            "配置文件不存在",
            "读取前先检查文件是否存在",
            "使用 file_exists() 检查",
        )

        context = memory.format_context_for_prompt()
        assert "Previous Error Reflections" in context
        assert "FileNotFoundError" in context

    def test_get_stats(self):
        """获取统计"""
        memory = ReflexionMemory()

        memory.add_reflection("Error1", "ctx1", "ref1", "act1")
        memory.add_reflection("Error2", "ctx2", "ref2", "act2")

        stats = memory.get_stats()
        assert stats["total_reflections"] == 2
        assert "Error1" in stats["error_types"]

    def test_save_and_load(self):
        """保存和加载"""
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = Path(tmpdir) / "reflexion.json"

            memory = ReflexionMemory()
            memory.add_reflection("TestError", "context", "reflection", "action")
            memory.record_success("refl_0001")

            # 保存
            memory.save(filepath)
            assert filepath.exists()

            # 加载
            loaded = ReflexionMemory.load(filepath)
            assert len(loaded._reflections) == 1
            assert loaded._reflections[0].success_count == 1

    def test_to_dict_from_dict(self):
        """序列化和反序列化"""
        memory = ReflexionMemory()
        memory.add_reflection("Error1", "ctx", "ref", "act")
        memory.add_reflection("Error2", "ctx2", "ref2", "act2")

        data = memory.to_dict()
        loaded = ReflexionMemory.from_dict(data)

        assert len(loaded._reflections) == 2
        assert loaded._counter == 2

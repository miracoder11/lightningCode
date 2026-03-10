"""
Reflexion - 错误反思机制

基于 Reflexion 论文实现的错误反思系统
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utcnow() -> str:
    """获取当前 UTC 时间 ISO 字符串"""
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Reflection:
    """
    反思记录

    记录错误和反思，供后续参考
    """
    id: str
    error_type: str           # 错误类型（如 FileNotFoundError, SyntaxError）
    error_context: str        # 错误上下文描述
    reflection: str           # 反思内容
    suggested_action: str     # 建议的行动
    created_at: str = field(default_factory=_utcnow)
    success_count: int = 0    # 成功应用次数
    fail_count: int = 0       # 应用失败次数

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "error_type": self.error_type,
            "error_context": self.error_context,
            "reflection": self.reflection,
            "suggested_action": self.suggested_action,
            "created_at": self.created_at,
            "success_count": self.success_count,
            "fail_count": self.fail_count,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Reflection":
        return cls(
            id=data["id"],
            error_type=data["error_type"],
            error_context=data["error_context"],
            reflection=data["reflection"],
            suggested_action=data["suggested_action"],
            created_at=data.get("created_at", ""),
            success_count=data.get("success_count", 0),
            fail_count=data.get("fail_count", 0),
        )


class ReflexionMemory:
    """
    反思记忆

    存储和管理错误反思，帮助 Agent 避免重复错误

    特性：
    - 按错误类型索引
    - 支持相似错误匹配
    - 记录应用成功率

    Usage:
        reflexion = ReflexionMemory()

        # 记录反思
        reflexion.add_reflection(
            error_type="FileNotFoundError",
            error_context="尝试读取不存在的配置文件",
            reflection="在读取文件前应先检查文件是否存在",
            suggested_action="使用 file_exists 工具先验证"
        )

        # 获取相关反思
        reflections = reflexion.get_reflections("FileNotFoundError")

        # 格式化为 prompt
        context = reflexion.format_context_for_prompt()
    """

    def __init__(self):
        self._reflections: list[Reflection] = []
        self._counter = 0

    def add_reflection(
        self,
        error_type: str,
        error_context: str,
        reflection: str,
        suggested_action: str,
    ) -> Reflection:
        """
        添加反思记录

        Args:
            error_type: 错误类型
            error_context: 错误上下文
            reflection: 反思内容
            suggested_action: 建议的行动

        Returns:
            创建的反思记录
        """
        self._counter += 1
        record = Reflection(
            id=f"refl_{self._counter:04d}",
            error_type=error_type,
            error_context=error_context,
            reflection=reflection,
            suggested_action=suggested_action,
        )
        self._reflections.append(record)
        return record

    def get_reflections(
        self,
        error_type: str | None = None,
        limit: int = 10,
    ) -> list[Reflection]:
        """
        获取反思记录

        Args:
            error_type: 可选的错误类型过滤
            limit: 最大数量

        Returns:
            反思记录列表
        """
        result = self._reflections

        if error_type:
            result = [r for r in result if error_type.lower() in r.error_type.lower()]

        # 按成功率排序
        result = sorted(
            result,
            key=lambda r: (r.success_count / max(1, r.success_count + r.fail_count)),
            reverse=True,
        )

        return result[-limit:]

    def get_relevant_reflections(self, error_message: str) -> list[Reflection]:
        """
        根据错误消息获取相关反思

        Args:
            error_message: 错误消息

        Returns:
            相关的反思记录
        """
        results = []
        error_lower = error_message.lower()

        for reflection in self._reflections:
            # 匹配错误类型或上下文
            if (reflection.error_type.lower() in error_lower or
                any(word in error_lower for word in reflection.error_context.lower().split()[:5])):
                results.append(reflection)

        return results[-5:]  # 返回最近 5 个

    def record_success(self, reflection_id: str) -> None:
        """记录反思成功应用"""
        for r in self._reflections:
            if r.id == reflection_id:
                r.success_count += 1
                break

    def record_failure(self, reflection_id: str) -> None:
        """记录反思应用失败"""
        for r in self._reflections:
            if r.id == reflection_id:
                r.fail_count += 1
                break

    def format_context_for_prompt(
        self,
        error_type: str | None = None,
        max_length: int = 1000,
    ) -> str:
        """
        格式化为 prompt 上下文

        Args:
            error_type: 可选的错误类型过滤
            max_length: 最大长度

        Returns:
            格式化的上下文字符串
        """
        reflections = self.get_reflections(error_type)

        if not reflections:
            return ""

        lines = ["# Previous Error Reflections", ""]
        lines.append("Learn from past mistakes to avoid repeating them:")
        lines.append("")

        for r in reflections[-5:]:  # 最近 5 个
            lines.append(f"- [{r.error_type}] {r.error_context}")
            lines.append(f"  Reflection: {r.reflection}")
            lines.append(f"  Suggested: {r.suggested_action}")
            lines.append("")

        result = "\n".join(lines)
        if len(result) > max_length:
            result = result[:max_length] + "\n... (truncated)"

        return result

    def get_stats(self) -> dict:
        """获取统计信息"""
        total = len(self._reflections)
        total_success = sum(r.success_count for r in self._reflections)
        total_fail = sum(r.fail_count for r in self._reflections)

        # 按错误类型统计
        type_counts: dict[str, int] = {}
        for r in self._reflections:
            type_counts[r.error_type] = type_counts.get(r.error_type, 0) + 1

        return {
            "total_reflections": total,
            "total_success_applications": total_success,
            "total_failed_applications": total_fail,
            "error_types": type_counts,
        }

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "reflections": [r.to_dict() for r in self._reflections],
            "counter": self._counter,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ReflexionMemory":
        """从字典创建"""
        memory = cls()
        memory._reflections = [
            Reflection.from_dict(r) for r in data.get("reflections", [])
        ]
        memory._counter = data.get("counter", 0)
        return memory

    def save(self, filepath: Path) -> None:
        """保存到文件"""
        filepath.parent.mkdir(parents=True, exist_ok=True)
        filepath.write_text(
            json.dumps(self.to_dict(), indent=2),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, filepath: Path) -> "ReflexionMemory":
        """从文件加载"""
        if not filepath.exists():
            return cls()
        try:
            data = json.loads(filepath.read_text(encoding="utf-8"))
            return cls.from_dict(data)
        except Exception:
            return cls()

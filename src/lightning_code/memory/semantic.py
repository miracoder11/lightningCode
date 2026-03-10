"""
语义记忆 - 长期知识和模式
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any
import json
import re


class KnowledgeType(Enum):
    """知识类型"""
    PATTERN = "pattern"       # 代码模式
    PREFERENCE = "preference" # 用户偏好
    CONVENTION = "convention" # 项目约定
    API = "api"              # API 用法
    ERROR_SOLUTION = "error_solution"  # 错误解决方案
    CONTEXT = "context"      # 项目上下文


@dataclass
class Knowledge:
    """
    知识条目

    存储长期有用的信息
    """
    id: str
    type: KnowledgeType
    key: str           # 关键词/标识
    value: str         # 内容
    confidence: float = 1.0  # 置信度 0-1
    created_at: datetime = field(default_factory=datetime.now)
    last_used: datetime = field(default_factory=datetime.now)
    use_count: int = 0
    source: str = "learned"   # learned, user_defined, inferred
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "type": self.type.value,
            "key": self.key,
            "value": self.value,
            "confidence": self.confidence,
            "created_at": self.created_at.isoformat(),
            "last_used": self.last_used.isoformat(),
            "use_count": self.use_count,
            "source": self.source,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Knowledge":
        """从字典创建"""
        return cls(
            id=data["id"],
            type=KnowledgeType(data["type"]),
            key=data["key"],
            value=data["value"],
            confidence=data.get("confidence", 1.0),
            created_at=datetime.fromisoformat(data["created_at"]),
            last_used=datetime.fromisoformat(data["last_used"]),
            use_count=data.get("use_count", 0),
            source=data.get("source", "learned"),
            metadata=data.get("metadata", {}),
        )


class SemanticMemory:
    """
    语义记忆

    存储长期有用的知识和模式：
    - 代码模式
    - 用户偏好
    - 项目约定
    - API 用法
    - 错误解决方案

    特性：
    - 按类型组织
    - 置信度评分
    - 使用频率追踪
    - 相似性搜索
    """

    def __init__(self):
        self.knowledge: list[Knowledge] = []
        self._id_counter = 0

    def add_knowledge(
        self,
        type: KnowledgeType,
        key: str,
        value: str,
        confidence: float = 1.0,
        source: str = "learned",
        metadata: dict | None = None,
    ) -> Knowledge:
        """
        添加知识

        Args:
            type: 知识类型
            key: 关键词
            value: 内容
            confidence: 置信度
            source: 来源
            metadata: 元数据

        Returns:
            创建的知识条目
        """
        # 检查是否已存在
        existing = self.find_knowledge(key)
        if existing:
            # 更新置信度
            existing.confidence = min(1.0, existing.confidence + 0.1)
            existing.use_count += 1
            existing.last_used = datetime.now()
            return existing

        self._id_counter += 1
        knowledge_id = f"know_{self._id_counter:04d}"

        knowledge = Knowledge(
            id=knowledge_id,
            type=type,
            key=key,
            value=value,
            confidence=confidence,
            source=source,
            metadata=metadata or {},
        )

        self.knowledge.append(knowledge)
        return knowledge

    def find_knowledge(self, key: str) -> Knowledge | None:
        """
        查找知识

        Args:
            key: 关键词

        Returns:
            知识条目或 None
        """
        key_lower = key.lower()
        for k in self.knowledge:
            if k.key.lower() == key_lower:
                return k
        return None

    def search(self, query: str, limit: int = 10) -> list[Knowledge]:
        """
        搜索知识

        Args:
            query: 搜索词
            limit: 最大结果数

        Returns:
            匹配的知识列表
        """
        query_lower = query.lower()

        results = []
        for k in self.knowledge:
            score = 0

            # 关键词匹配
            if query_lower in k.key.lower():
                score += 10

            # 内容匹配
            if query_lower in k.value.lower():
                score += 5

            # 置信度加成
            score += k.confidence * 3

            # 使用频率加成
            score += min(k.use_count, 10) * 0.5

            if score > 0:
                results.append((k, score))

        # 按分数排序
        results.sort(key=lambda x: x[1], reverse=True)
        return [r[0] for r in results[:limit]]

    def get_by_type(self, type: KnowledgeType) -> list[Knowledge]:
        """
        按类型获取知识

        Args:
            type: 知识类型

        Returns:
            该类型的知识列表
        """
        return [k for k in self.knowledge if k.type == type]

    def get_patterns(self) -> list[Knowledge]:
        """获取代码模式"""
        return self.get_by_type(KnowledgeType.PATTERN)

    def get_preferences(self) -> list[Knowledge]:
        """获取用户偏好"""
        return self.get_by_type(KnowledgeType.PREFERENCE)

    def get_error_solutions(self) -> list[Knowledge]:
        """获取错误解决方案"""
        return self.get_by_type(KnowledgeType.ERROR_SOLUTION)

    def mark_used(self, knowledge_id: str):
        """标记知识被使用"""
        for k in self.knowledge:
            if k.id == knowledge_id:
                k.use_count += 1
                k.last_used = datetime.now()
                break

    def decay_old_knowledge(self, days: int = 30, threshold: float = 0.3):
        """
        衰减旧知识

        Args:
            days: 未使用天数阈值
            threshold: 置信度阈值
        """
        now = datetime.now()
        to_remove = []

        for k in self.knowledge:
            days_unused = (now - k.last_used).days

            # 降低置信度
            if days_unused > days:
                k.confidence *= 0.9

            # 移除低置信度的
            if k.confidence < threshold:
                to_remove.append(k)

        for k in to_remove:
            self.knowledge.remove(k)

    def get_context_string(self, max_items: int = 20) -> str:
        """
        获取上下文字符串

        Args:
            max_items: 最大条目数

        Returns:
            格式化的上下文字符串
        """
        lines = []

        # 按类型组织
        by_type: dict[KnowledgeType, list[Knowledge]] = {}
        for k in sorted(self.knowledge, key=lambda x: x.confidence, reverse=True):
            if k.type not in by_type:
                by_type[k.type] = []
            by_type[k.type].append(k)

        for type_name, items in by_type.items():
            lines.append(f"## {type_name.value.title()}")
            for item in items[:max_items // len(by_type)]:
                lines.append(f"- {item.key}: {item.value}")
            lines.append("")

        return "\n".join(lines)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "knowledge": [k.to_dict() for k in self.knowledge],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SemanticMemory":
        """从字典创建"""
        memory = cls()
        memory.knowledge = [Knowledge.from_dict(k) for k in data.get("knowledge", [])]
        memory._id_counter = len(memory.knowledge)
        return memory
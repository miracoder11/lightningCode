"""
情景记忆 - 会话级别的记忆
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any
import json


class EpisodeType(Enum):
    """情景类型"""
    TASK = "task"           # 任务执行
    DECISION = "decision"   # 决策
    ERROR = "error"         # 错误
    LEARNING = "learning"   # 学习
    MILESTONE = "milestone" # 里程碑


@dataclass
class Episode:
    """
    情景/事件

    记录会话中发生的重要事件
    """
    id: str
    type: EpisodeType
    title: str
    description: str
    created_at: datetime = field(default_factory=datetime.now)

    # 相关信息
    tool_calls: list[dict] = field(default_factory=list)
    result: str | None = None
    error: str | None = None

    # 元数据
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "type": self.type.value,
            "title": self.title,
            "description": self.description,
            "created_at": self.created_at.isoformat(),
            "tool_calls": self.tool_calls,
            "result": self.result,
            "error": self.error,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Episode":
        """从字典创建"""
        return cls(
            id=data["id"],
            type=EpisodeType(data["type"]),
            title=data["title"],
            description=data["description"],
            created_at=datetime.fromisoformat(data["created_at"]),
            tool_calls=data.get("tool_calls", []),
            result=data.get("result"),
            error=data.get("error"),
            metadata=data.get("metadata", {}),
        )


class EpisodicMemory:
    """
    情景记忆

    管理会话级别的记忆：
    - 任务执行记录
    - 重要决策
    - 错误和修复
    - 学习成果

    特性：
    - 时间序列存储
    - 自动摘要
    - 持久化支持
    """

    MAX_EPISODES = 50

    def __init__(self, session_id: str | None = None):
        self.session_id = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        self.episodes: list[Episode] = []
        self._episode_counter = 0

    def add_episode(
        self,
        type: EpisodeType,
        title: str,
        description: str,
        tool_calls: list[dict] | None = None,
        result: str | None = None,
        error: str | None = None,
        metadata: dict | None = None,
    ) -> Episode:
        """
        添加情景

        Args:
            type: 情景类型
            title: 标题
            description: 描述
            tool_calls: 相关工具调用
            result: 结果
            error: 错误信息
            metadata: 元数据

        Returns:
            创建的情景
        """
        self._episode_counter += 1
        episode_id = f"{self.session_id}_{self._episode_counter:04d}"

        episode = Episode(
            id=episode_id,
            type=type,
            title=title,
            description=description,
            tool_calls=tool_calls or [],
            result=result,
            error=error,
            metadata=metadata or {},
        )

        self.episodes.append(episode)

        # 限制数量
        if len(self.episodes) > self.MAX_EPISODES:
            self._summarize_old_episodes()

        return episode

    def get_episodes(
        self,
        type: EpisodeType | None = None,
        limit: int = 10,
    ) -> list[Episode]:
        """
        获取情景

        Args:
            type: 可选的类型过滤
            limit: 最大数量

        Returns:
            情景列表
        """
        result = self.episodes

        if type:
            result = [e for e in result if e.type == type]

        return result[-limit:]

    def get_recent_decisions(self, limit: int = 5) -> list[Episode]:
        """获取最近的决策"""
        decisions = [
            e for e in self.episodes
            if e.type == EpisodeType.DECISION
        ]
        return decisions[-limit:]

    def get_errors(self) -> list[Episode]:
        """获取错误记录"""
        return [e for e in self.episodes if e.type == EpisodeType.ERROR]

    def get_summary(self) -> str:
        """
        获取会话摘要

        Returns:
            会话摘要文本
        """
        if not self.episodes:
            return "No activity recorded."

        lines = [f"Session {self.session_id} Summary", "=" * 40, ""]

        # 按类型统计
        type_counts = {}
        for episode in self.episodes:
            type_name = episode.type.value
            type_counts[type_name] = type_counts.get(type_name, 0) + 1

        lines.append("Activity:")
        for type_name, count in sorted(type_counts.items()):
            lines.append(f"  - {type_name}: {count}")
        lines.append("")

        # 关键决策
        decisions = self.get_recent_decisions(3)
        if decisions:
            lines.append("Key Decisions:")
            for d in decisions:
                lines.append(f"  - {d.title}: {d.description}")
            lines.append("")

        # 错误
        errors = self.get_errors()
        if errors:
            lines.append(f"Errors Encountered: {len(errors)}")
            lines.append("")

        return "\n".join(lines)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "session_id": self.session_id,
            "episodes": [e.to_dict() for e in self.episodes],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "EpisodicMemory":
        """从字典创建"""
        memory = cls(session_id=data["session_id"])
        memory.episodes = [Episode.from_dict(e) for e in data.get("episodes", [])]
        memory._episode_counter = len(memory.episodes)
        return memory

    def _summarize_old_episodes(self):
        """摘要旧的情景"""
        if len(self.episodes) <= self.MAX_EPISODES:
            return

        # 保留最近的一半
        keep_count = self.MAX_EPISODES // 2
        old_episodes = self.episodes[:keep_count]
        self.episodes = self.episodes[keep_count:]

        # 创建摘要情景
        summary_text = self._create_summary_text(old_episodes)
        summary_episode = Episode(
            id=f"{self.session_id}_summary_{datetime.now().strftime('%H%M%S')}",
            type=EpisodeType.MILESTONE,
            title="Session Summary",
            description=summary_text,
        )
        self.episodes.insert(0, summary_episode)

    def _create_summary_text(self, episodes: list[Episode]) -> str:
        """创建摘要文本"""
        task_count = sum(1 for e in episodes if e.type == EpisodeType.TASK)
        decision_count = sum(1 for e in episodes if e.type == EpisodeType.DECISION)
        error_count = sum(1 for e in episodes if e.type == EpisodeType.ERROR)

        return f"Summary: {task_count} tasks, {decision_count} decisions, {error_count} errors"
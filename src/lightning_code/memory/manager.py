"""
记忆管理器 - 统一管理所有记忆类型
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from .episodic import EpisodicMemory, Episode, EpisodeType
from .project import ProjectMemory
from .semantic import SemanticMemory, Knowledge, KnowledgeType
from .reflexion import ReflexionMemory, Reflection


@dataclass
class MemoryConfig:
    """记忆配置"""
    max_episodic_episodes: int = 50
    max_semantic_knowledge: int = 200
    auto_save: bool = True
    save_interval: int = 5  # 每N个操作后自动保存
    decay_days: int = 30


class MemoryManager:
    """
    记忆管理器

    统一管理所有记忆类型：
    - 项目记忆 (ProjectMemory): MEMORY.md, CLAUDE.md
    - 情景记忆 (EpisodicMemory): 会话级别的事件记录
    - 语义记忆 (SemanticMemory): 长期知识和模式
    - 反思记忆 (ReflexionMemory): 错误反思和解决方案

    特性：
    - 统一接口
    - 自动持久化
    - 上下文生成
    - 错误反思机制
    """

    def __init__(
        self,
        project_root: str | Path,
        config: MemoryConfig | None = None,
    ):
        self.root = Path(project_root)
        self.config = config or MemoryConfig()

        # 初始化各记忆系统
        self.project = ProjectMemory(self.root)
        self.episodic = EpisodicMemory()
        self.semantic = SemanticMemory()
        self.reflexion = ReflexionMemory()  # 新增：反思记忆

        # 操作计数
        self._operation_count = 0

        # 加载
        self._load_all()

    def _load_all(self):
        """加载所有记忆"""
        self.project.load()
        self._load_episodic()
        self._load_semantic()
        self._load_reflexion()  # 新增

    def _load_episodic(self):
        """加载情景记忆"""
        episodic_file = self.root / ".lightning" / "episodic.json"
        if episodic_file.exists():
            try:
                data = json.loads(episodic_file.read_text(encoding="utf-8"))
                self.episodic = EpisodicMemory.from_dict(data)
            except Exception:
                pass

    def _load_semantic(self):
        """加载语义记忆"""
        semantic_file = self.root / ".lightning" / "semantic.json"
        if semantic_file.exists():
            try:
                data = json.loads(semantic_file.read_text(encoding="utf-8"))
                self.semantic = SemanticMemory.from_dict(data)
            except Exception:
                pass

    def _load_reflexion(self):
        """加载反思记忆"""
        reflexion_file = self.root / ".lightning" / "reflexion.json"
        if reflexion_file.exists():
            self.reflexion = ReflexionMemory.load(reflexion_file)

    def save(self):
        """保存所有记忆"""
        self.project.save()

        # 保存情景记忆
        episodic_dir = self.root / ".lightning"
        episodic_dir.mkdir(exist_ok=True)
        episodic_file = episodic_dir / "episodic.json"
        episodic_file.write_text(
            json.dumps(self.episodic.to_dict(), indent=2),
            encoding="utf-8"
        )

        # 保存语义记忆
        semantic_file = episodic_dir / "semantic.json"
        semantic_file.write_text(
            json.dumps(self.semantic.to_dict(), indent=2),
            encoding="utf-8"
        )

        # 保存反思记忆
        reflexion_file = episodic_dir / "reflexion.json"
        self.reflexion.save(reflexion_file)

    # ===== Reflexion 操作 =====

    def reflect_on_error(
        self,
        error_type: str,
        error_context: str,
        reflection: str,
        suggested_action: str,
    ) -> Reflection:
        """
        记录错误反思

        Args:
            error_type: 错误类型
            error_context: 错误上下文
            reflection: 反思内容
            suggested_action: 建议的行动

        Returns:
            创建的反思记录
        """
        self._increment_operation()
        return self.reflexion.add_reflection(
            error_type=error_type,
            error_context=error_context,
            reflection=reflection,
            suggested_action=suggested_action,
        )

    def get_relevant_reflections(self, error_message: str) -> list[Reflection]:
        """获取与错误相关的反思"""
        return self.reflexion.get_relevant_reflections(error_message)

    def get_reflection_context(self, error_type: str | None = None) -> str:
        """获取反思上下文用于 prompt"""
        return self.reflexion.format_context_for_prompt(error_type)

    # ===== 情景记忆操作 =====

    def record_task(
        self,
        title: str,
        description: str,
        tool_calls: list[dict] | None = None,
        result: str | None = None,
    ) -> Episode:
        """记录任务执行"""
        self._increment_operation()
        return self.episodic.add_episode(
            type=EpisodeType.TASK,
            title=title,
            description=description,
            tool_calls=tool_calls,
            result=result,
        )

    def record_decision(
        self,
        title: str,
        description: str,
        rationale: str | None = None,
    ) -> Episode:
        """记录决策"""
        self._increment_operation()
        return self.episodic.add_episode(
            type=EpisodeType.DECISION,
            title=title,
            description=description,
            metadata={"rationale": rationale} if rationale else None,
        )

    def record_error(
        self,
        title: str,
        description: str,
        error: str,
        solution: str | None = None,
    ) -> Episode:
        """记录错误"""
        self._increment_operation()
        return self.episodic.add_episode(
            type=EpisodeType.ERROR,
            title=title,
            description=description,
            error=error,
            metadata={"solution": solution} if solution else None,
        )

    def record_learning(
        self,
        title: str,
        description: str,
        knowledge_gained: str,
    ) -> Episode:
        """记录学习成果"""
        self._increment_operation()
        return self.episodic.add_episode(
            type=EpisodeType.LEARNING,
            title=title,
            description=description,
            metadata={"knowledge": knowledge_gained},
        )

    # ===== 语义记忆操作 =====

    def learn_pattern(self, key: str, value: str, confidence: float = 0.8) -> Knowledge:
        """学习代码模式"""
        self._increment_operation()
        return self.semantic.add_knowledge(
            type=KnowledgeType.PATTERN,
            key=key,
            value=value,
            confidence=confidence,
        )

    def learn_preference(self, key: str, value: str) -> Knowledge:
        """学习用户偏好"""
        self._increment_operation()
        return self.semantic.add_knowledge(
            type=KnowledgeType.PREFERENCE,
            key=key,
            value=value,
            source="user_defined",
        )

    def learn_error_solution(self, error: str, solution: str) -> Knowledge:
        """学习错误解决方案"""
        self._increment_operation()
        return self.semantic.add_knowledge(
            type=KnowledgeType.ERROR_SOLUTION,
            key=error,
            value=solution,
        )

    # ===== 查询操作 =====

    def get_relevant_context(self, query: str, max_length: int = 3000) -> str:
        """
        获取相关上下文

        Args:
            query: 查询字符串
            max_length: 最大长度

        Returns:
            相关的上下文信息
        """
        lines = []

        # 1. 项目记忆
        project_context = self.project.get_context_string(max_length // 4)
        if project_context.strip():
            lines.append("# Project Memory")
            lines.append(project_context)
            lines.append("")

        # 2. 相关语义记忆
        semantic_results = self.semantic.search(query, limit=5)
        if semantic_results:
            lines.append("# Relevant Knowledge")
            for k in semantic_results:
                lines.append(f"- [{k.type.value}] {k.key}: {k.value}")
            lines.append("")

        # 3. 最近决策
        recent_decisions = self.episodic.get_recent_decisions(3)
        if recent_decisions:
            lines.append("# Recent Decisions")
            for d in recent_decisions:
                lines.append(f"- {d.title}: {d.description}")
            lines.append("")

        # 4. 错误反思（新增）
        reflexion_context = self.reflexion.format_context_for_prompt(max_length // 4)
        if reflexion_context.strip():
            lines.append(reflexion_context)
            lines.append("")

        result = "\n".join(lines)
        if len(result) > max_length:
            result = result[:max_length] + "\n... (truncated)"

        return result

    def get_session_summary(self) -> str:
        """获取当前会话摘要"""
        return self.episodic.get_summary()

    def get_stats(self) -> dict:
        """获取统计信息"""
        return {
            "project_entries": len(self.project.entries),
            "project_rules": len(self.project.rules),
            "episodes": len(self.episodic.episodes),
            "knowledge": len(self.semantic.knowledge),
            "operation_count": self._operation_count,
        }

    def _increment_operation(self):
        """增加操作计数"""
        self._operation_count += 1

        if self.config.auto_save and self._operation_count % self.config.save_interval == 0:
            self.save()

    def clear_session(self):
        """清空会话记忆（保留项目和语义记忆）"""
        self.episodic = EpisodicMemory()
        self._operation_count = 0
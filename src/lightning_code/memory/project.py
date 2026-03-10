"""
项目记忆 - MEMORY.md 和 CLAUDE.md 管理
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass
class MemoryEntry:
    """记忆条目"""
    content: str
    category: str  # pattern, preference, decision, knowledge
    importance: int = 1  # 1-5
    created_at: datetime = field(default_factory=datetime.now)
    source: str = "user"  # user, agent, system
    metadata: dict = field(default_factory=dict)


class ProjectMemory:
    """
    项目记忆管理

    管理项目级别的持久化记忆：
    - MEMORY.md: 项目知识和模式
    - CLAUDE.md: 项目规则和偏好

    特性：
    - 自动加载/保存
    - 分类管理
    - 重要性排序
    - 自动更新
    """

    MEMORY_FILE = "MEMORY.md"
    RULES_FILE = "CLAUDE.md"
    MAX_ENTRIES = 100

    def __init__(self, project_root: str | Path):
        self.root = Path(project_root)
        self.entries: list[MemoryEntry] = []
        self.rules: list[str] = []
        self._loaded = False

    def load(self) -> bool:
        """
        加载项目记忆文件

        Returns:
            是否成功加载
        """
        self._loaded = True
        loaded = False

        # 加载 MEMORY.md
        memory_path = self.root / self.MEMORY_FILE
        if memory_path.exists():
            content = memory_path.read_text(encoding="utf-8")
            self.entries = self._parse_memory_file(content)
            loaded = True

        # 加载 CLAUDE.md
        rules_path = self.root / self.RULES_FILE
        if rules_path.exists():
            content = rules_path.read_text(encoding="utf-8")
            self.rules = self._parse_rules_file(content)
            loaded = True

        return loaded

    def save(self) -> bool:
        """
        保存项目记忆到文件

        Returns:
            是否成功保存
        """
        try:
            # 保存 MEMORY.md
            if self.entries:
                memory_path = self.root / self.MEMORY_FILE
                content = self._format_memory_file()
                memory_path.write_text(content, encoding="utf-8")

            return True
        except Exception:
            return False

    def add_entry(
        self,
        content: str,
        category: str = "knowledge",
        importance: int = 1,
        source: str = "user",
        metadata: dict | None = None,
    ) -> MemoryEntry:
        """
        添加记忆条目

        Args:
            content: 记忆内容
            category: 分类 (pattern, preference, decision, knowledge)
            importance: 重要性 1-5
            source: 来源
            metadata: 元数据

        Returns:
            创建的记忆条目
        """
        entry = MemoryEntry(
            content=content,
            category=category,
            importance=max(1, min(5, importance)),
            source=source,
            metadata=metadata or {},
        )

        self.entries.append(entry)

        # 限制条目数量
        if len(self.entries) > self.MAX_ENTRIES:
            self._prune_entries()

        return entry

    def get_entries(
        self,
        category: str | None = None,
        min_importance: int = 1,
    ) -> list[MemoryEntry]:
        """
        获取记忆条目

        Args:
            category: 可选的分类过滤
            min_importance: 最小重要性

        Returns:
            匹配的记忆条目列表
        """
        result = [
            e for e in self.entries
            if e.importance >= min_importance
        ]

        if category:
            result = [e for e in result if e.category == category]

        # 按重要性排序
        result.sort(key=lambda e: e.importance, reverse=True)
        return result

    def search(self, query: str) -> list[MemoryEntry]:
        """
        搜索记忆

        Args:
            query: 搜索关键词

        Returns:
            匹配的记忆条目
        """
        query_lower = query.lower()
        return [
            e for e in self.entries
            if query_lower in e.content.lower()
        ]

    def get_context_string(self, max_length: int = 2000) -> str:
        """
        获取上下文字符串

        Args:
            max_length: 最大长度

        Returns:
            格式化的上下文字符串
        """
        lines = []

        # 规则
        if self.rules:
            lines.append("## Project Rules")
            lines.extend(f"- {rule}" for rule in self.rules[:10])
            lines.append("")

        # 按类别组织记忆
        categories = {}
        for entry in sorted(self.entries, key=lambda e: e.importance, reverse=True):
            if entry.category not in categories:
                categories[entry.category] = []
            categories[entry.category].append(entry)

        for cat, entries in categories.items():
            lines.append(f"## {cat.title()}")
            for entry in entries[:5]:
                lines.append(f"- {entry.content}")
            lines.append("")

        result = "\n".join(lines)
        if len(result) > max_length:
            result = result[:max_length] + "\n... (truncated)"

        return result

    def _parse_memory_file(self, content: str) -> list[MemoryEntry]:
        """解析 MEMORY.md 文件"""
        entries = []
        lines = content.split("\n")

        current_category = "knowledge"

        for line in lines:
            line = line.strip()

            # 检测标题
            if line.startswith("## "):
                category_name = line[3:].lower()
                if category_name in ["pattern", "preference", "decision", "knowledge"]:
                    current_category = category_name
                continue

            # 解析列表项
            if line.startswith("- "):
                entry_content = line[2:]
                entries.append(MemoryEntry(
                    content=entry_content,
                    category=current_category,
                    importance=2,
                ))

        return entries

    def _parse_rules_file(self, content: str) -> list[str]:
        """解析 CLAUDE.md 文件"""
        rules = []
        lines = content.split("\n")

        for line in lines:
            line = line.strip()
            if line.startswith("- ") or line.startswith("* "):
                rules.append(line[2:])

        return rules

    def _format_memory_file(self) -> str:
        """格式化 MEMORY.md 文件"""
        lines = [
            "# Project Memory",
            "",
            "> Auto-generated by Lightning Code. Do not edit manually.",
            "",
        ]

        # 按类别组织
        categories = {}
        for entry in self.entries:
            if entry.category not in categories:
                categories[entry.category] = []
            categories[entry.category].append(entry)

        for cat in ["knowledge", "pattern", "preference", "decision"]:
            if cat in categories:
                lines.append(f"## {cat.title()}")
                for entry in sorted(categories[cat], key=lambda e: e.importance, reverse=True):
                    lines.append(f"- {entry.content}")
                lines.append("")

        return "\n".join(lines)

    def _prune_entries(self):
        """修剪条目，保留重要的"""
        # 按重要性排序
        self.entries.sort(key=lambda e: (e.importance, e.created_at), reverse=True)
        self.entries = self.entries[:self.MAX_ENTRIES]
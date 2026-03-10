"""
会话序列化器

将 Agent 消息和状态序列化为 JSON
"""

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utcnow() -> str:
    """获取当前 UTC 时间 ISO 字符串"""
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Message:
    """消息"""
    role: str  # user, assistant, system
    content: str
    timestamp: str = field(default_factory=_utcnow)
    tool_calls: list[dict] = field(default_factory=list)
    tool_results: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Message":
        return cls(
            role=data.get("role", ""),
            content=data.get("content", ""),
            timestamp=data.get("timestamp", ""),
            tool_calls=data.get("tool_calls", []),
            tool_results=data.get("tool_results", []),
        )


@dataclass
class SessionMetadata:
    """会话元数据"""
    model: str = ""
    project_root: str = ""
    total_tokens: int = 0
    message_count: int = 0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "SessionMetadata":
        return cls(
            model=data.get("model", ""),
            project_root=data.get("project_root", ""),
            total_tokens=data.get("total_tokens", 0),
            message_count=data.get("message_count", 0),
        )


class SessionSerializer:
    """
    会话序列化器

    负责会话的序列化和反序列化
    """

    @staticmethod
    def serialize(
        messages: list[Message],
        metadata: SessionMetadata,
        session_id: str,
    ) -> str:
        """
        序列化会话为 JSON 字符串

        Args:
            messages: 消息列表
            metadata: 元数据
            session_id: 会话 ID

        Returns:
            JSON 字符串
        """
        data = {
            "id": session_id,
            "created_at": _utcnow(),
            "updated_at": _utcnow(),
            "project_root": metadata.project_root,
            "messages": [m.to_dict() for m in messages],
            "metadata": metadata.to_dict(),
        }
        return json.dumps(data, indent=2, ensure_ascii=False)

    @staticmethod
    def deserialize(json_str: str) -> tuple[list[Message], SessionMetadata, str]:
        """
        从 JSON 字符串反序列化会话

        Args:
            json_str: JSON 字符串

        Returns:
            (messages, metadata, session_id)
        """
        data = json.loads(json_str)

        messages = [
            Message.from_dict(m) for m in data.get("messages", [])
        ]

        metadata = SessionMetadata.from_dict(data.get("metadata", {}))

        session_id = data.get("id", "")

        return messages, metadata, session_id

    @staticmethod
    def serialize_to_file(
        messages: list[Message],
        metadata: SessionMetadata,
        session_id: str,
        filepath: Path,
    ) -> None:
        """序列化到文件"""
        json_str = SessionSerializer.serialize(messages, metadata, session_id)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        filepath.write_text(json_str, encoding="utf-8")

    @staticmethod
    def deserialize_from_file(filepath: Path) -> tuple[list[Message], SessionMetadata, str]:
        """从文件反序列化"""
        json_str = filepath.read_text(encoding="utf-8")
        return SessionSerializer.deserialize(json_str)

"""
会话管理器

管理会话的保存、加载、列表等操作
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .serializer import (
    SessionSerializer,
    SessionMetadata,
    Message,
)


def _utcnow() -> str:
    """获取当前 UTC 时间 ISO 字符串"""
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Session:
    """会话"""
    id: str
    messages: list[Message] = field(default_factory=list)
    metadata: SessionMetadata = field(default_factory=SessionMetadata)
    created_at: str = field(default_factory=_utcnow)
    updated_at: str = field(default_factory=_utcnow)

    def add_message(self, role: str, content: str, **kwargs) -> None:
        """添加消息"""
        msg = Message(role=role, content=content, **kwargs)
        self.messages.append(msg)
        self.metadata.message_count = len(self.messages)
        self.updated_at = _utcnow()

    def get_messages(self) -> list[dict]:
        """获取消息列表（转换为 dict）"""
        return [m.to_dict() for m in self.messages]

    def clear(self) -> None:
        """清空消息"""
        self.messages.clear()
        self.metadata.message_count = 0
        self.updated_at = _utcnow()


class SessionManager:
    """
    会话管理器

    管理会话的持久化

    Usage:
        manager = SessionManager()

        # 创建新会话
        session = manager.create_session()

        # 添加消息
        session.add_message("user", "Hello")
        session.add_message("assistant", "Hi!")

        # 保存
        manager.save_session(session)

        # 加载
        loaded = manager.load_session("session_id")

        # 列出所有会话
        sessions = manager.list_sessions()
    """

    def __init__(self, storage_dir: Path | str | None = None):
        """
        初始化会话管理器

        Args:
            storage_dir: 存储目录，默认 ~/.lightning-code/sessions/
        """
        if storage_dir is None:
            storage_dir = Path.home() / ".lightning-code" / "sessions"
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)

        self._current_session: Session | None = None

    def create_session(
        self,
        session_id: str | None = None,
        project_root: str = "",
        model: str = "",
    ) -> Session:
        """
        创建新会话

        Args:
            session_id: 可选的会话 ID，默认自动生成
            project_root: 项目根目录
            model: 模型名称

        Returns:
            新创建的会话
        """
        if session_id is None:
            session_id = f"sess_{uuid.uuid4().hex[:8]}"

        metadata = SessionMetadata(
            model=model,
            project_root=project_root,
        )

        session = Session(
            id=session_id,
            metadata=metadata,
        )

        self._current_session = session
        return session

    def get_current_session(self) -> Session | None:
        """获取当前会话"""
        return self._current_session

    def set_current_session(self, session: Session) -> None:
        """设置当前会话"""
        self._current_session = session

    def save_session(self, session: Session | None = None, name: str | None = None) -> Path:
        """
        保存会话

        Args:
            session: 要保存的会话，默认保存当前会话
            name: 可选的会话名称，默认使用 session id

        Returns:
            保存的文件路径
        """
        if session is None:
            session = self._current_session

        if session is None:
            raise ValueError("No session to save")

        # 确定文件名
        filename = name if name else session.id
        if not filename.endswith(".json"):
            filename += ".json"

        filepath = self.storage_dir / filename

        # 序列化并保存
        SessionSerializer.serialize_to_file(
            messages=session.messages,
            metadata=session.metadata,
            session_id=session.id,
            filepath=filepath,
        )

        return filepath

    def load_session(self, name_or_id: str | None = None) -> Session:
        """
        加载会话

        Args:
            name_or_id: 会话名称或 ID，默认加载最新的会话

        Returns:
            加载的会话
        """
        if name_or_id is None:
            # 加载最新的会话
            sessions = self.list_sessions()
            if not sessions:
                raise ValueError("No sessions found")
            name_or_id = sessions[0]["name"]

        # 确定文件路径
        filename = name_or_id
        if not filename.endswith(".json"):
            filename += ".json"

        filepath = self.storage_dir / filename

        if not filepath.exists():
            raise FileNotFoundError(f"Session not found: {name_or_id}")

        # 反序列化
        messages, metadata, session_id = SessionSerializer.deserialize_from_file(filepath)

        session = Session(
            id=session_id,
            messages=messages,
            metadata=metadata,
        )

        self._current_session = session
        return session

    def list_sessions(self) -> list[dict]:
        """
        列出所有会话

        Returns:
            会话列表，每个元素包含 name, id, updated_at, message_count
        """
        sessions = []

        for filepath in sorted(
            self.storage_dir.glob("*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        ):
            try:
                messages, metadata, session_id = SessionSerializer.deserialize_from_file(filepath)
                sessions.append({
                    "name": filepath.stem,
                    "id": session_id,
                    "updated_at": filepath.stat().st_mtime,
                    "message_count": len(messages),
                    "model": metadata.model,
                    "project_root": metadata.project_root,
                })
            except Exception:
                # 跳过损坏的会话文件
                continue

        return sessions

    def delete_session(self, name_or_id: str) -> bool:
        """
        删除会话

        Args:
            name_or_id: 会话名称或 ID

        Returns:
            是否删除成功
        """
        filename = name_or_id
        if not filename.endswith(".json"):
            filename += ".json"

        filepath = self.storage_dir / filename

        if filepath.exists():
            filepath.unlink()
            return True

        return False

    def session_exists(self, name_or_id: str) -> bool:
        """检查会话是否存在"""
        filename = name_or_id
        if not filename.endswith(".json"):
            filename += ".json"

        filepath = self.storage_dir / filename
        return filepath.exists()

"""
会话管理测试
"""

import json
import pytest
import tempfile
from pathlib import Path

from lightning_code.session.serializer import (
    SessionSerializer,
    SessionMetadata,
    Message,
)
from lightning_code.session.manager import SessionManager, Session


class TestMessage:
    """测试 Message"""

    def test_create_message(self):
        """创建消息"""
        msg = Message(role="user", content="Hello")

        assert msg.role == "user"
        assert msg.content == "Hello"
        assert msg.timestamp != ""

    def test_message_to_dict(self):
        """消息转字典"""
        msg = Message(
            role="assistant",
            content="Hi!",
            tool_calls=[{"name": "test", "args": {}}],
        )

        data = msg.to_dict()

        assert data["role"] == "assistant"
        assert data["content"] == "Hi!"
        assert len(data["tool_calls"]) == 1

    def test_message_from_dict(self):
        """从字典创建消息"""
        data = {
            "role": "system",
            "content": "You are helpful",
            "timestamp": "2024-01-01T00:00:00",
            "tool_calls": [],
            "tool_results": [],
        }

        msg = Message.from_dict(data)

        assert msg.role == "system"
        assert msg.content == "You are helpful"


class TestSessionMetadata:
    """测试 SessionMetadata"""

    def test_create_metadata(self):
        """创建元数据"""
        meta = SessionMetadata(
            model="qwen3.5-plus",
            project_root="/tmp/test",
            total_tokens=1000,
            message_count=5,
        )

        assert meta.model == "qwen3.5-plus"
        assert meta.project_root == "/tmp/test"
        assert meta.total_tokens == 1000

    def test_metadata_serialization(self):
        """元数据序列化"""
        meta = SessionMetadata(model="test-model")
        data = meta.to_dict()
        loaded = SessionMetadata.from_dict(data)

        assert loaded.model == "test-model"


class TestSessionSerializer:
    """测试 SessionSerializer"""

    def test_serialize_deserialize(self):
        """序列化和反序列化"""
        messages = [
            Message(role="user", content="Hello"),
            Message(role="assistant", content="Hi!"),
        ]
        metadata = SessionMetadata(model="test", message_count=2)
        session_id = "test_123"

        # 序列化
        json_str = SessionSerializer.serialize(messages, metadata, session_id)

        # 反序列化
        loaded_msgs, loaded_meta, loaded_id = SessionSerializer.deserialize(json_str)

        assert loaded_id == session_id
        assert len(loaded_msgs) == 2
        assert loaded_meta.message_count == 2
        assert loaded_msgs[0].content == "Hello"

    def test_serialize_to_file(self):
        """序列化到文件"""
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = Path(tmpdir) / "test_session.json"

            messages = [Message(role="user", content="Test")]
            metadata = SessionMetadata()

            SessionSerializer.serialize_to_file(
                messages, metadata, "test_id", filepath
            )

            assert filepath.exists()

            # 读取验证
            data = json.loads(filepath.read_text())
            assert data["id"] == "test_id"
            assert len(data["messages"]) == 1


class TestSession:
    """测试 Session"""

    def test_create_session(self):
        """创建会话"""
        session = Session(id="test_001")

        assert session.id == "test_001"
        assert len(session.messages) == 0

    def test_add_message(self):
        """添加消息"""
        session = Session(id="test")

        session.add_message("user", "Hello")
        session.add_message("assistant", "Hi!")

        assert len(session.messages) == 2
        assert session.metadata.message_count == 2

    def test_get_messages(self):
        """获取消息列表"""
        session = Session(id="test")
        session.add_message("user", "Test")

        msgs = session.get_messages()

        assert len(msgs) == 1
        assert msgs[0]["content"] == "Test"

    def test_clear(self):
        """清空会话"""
        session = Session(id="test")
        session.add_message("user", "Test")
        session.clear()

        assert len(session.messages) == 0


class TestSessionManager:
    """测试 SessionManager"""

    @pytest.fixture
    def manager(self):
        """创建临时会话管理器"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield SessionManager(storage_dir=tmpdir)

    def test_create_session(self, manager):
        """创建会话"""
        session = manager.create_session()

        assert session is not None
        assert session.id.startswith("sess_")
        assert manager.get_current_session() == session

    def test_create_named_session(self, manager):
        """创建命名会话"""
        session = manager.create_session(session_id="my_session")

        assert session.id == "my_session"

    def test_save_and_load_session(self, manager):
        """保存和加载会话"""
        # 创建并保存
        session = manager.create_session("test_save")
        session.add_message("user", "Hello")
        session.add_message("assistant", "Hi!")

        filepath = manager.save_session()

        assert filepath.exists()

        # 清空当前会话
        manager.set_current_session(None)

        # 加载
        loaded = manager.load_session("test_save")

        assert loaded.id == "test_save"
        assert len(loaded.messages) == 2
        assert loaded.messages[0].content == "Hello"

    def test_save_with_name(self, manager):
        """使用名称保存会话"""
        session = manager.create_session()
        session.add_message("user", "Test")

        manager.save_session(name="my_backup")

        assert manager.session_exists("my_backup")

    def test_list_sessions(self, manager):
        """列出会话"""
        # 创建多个会话
        for i in range(3):
            session = manager.create_session(f"session_{i}")
            session.add_message("user", f"Message {i}")
            manager.save_session()

        sessions = manager.list_sessions()

        assert len(sessions) == 3
        names = [s["name"] for s in sessions]
        assert "session_0" in names
        assert "session_1" in names
        assert "session_2" in names

    def test_delete_session(self, manager):
        """删除会话"""
        session = manager.create_session("to_delete")
        session.add_message("user", "Test")
        manager.save_session()

        assert manager.session_exists("to_delete")

        result = manager.delete_session("to_delete")

        assert result
        assert not manager.session_exists("to_delete")

    def test_load_nonexistent_session(self, manager):
        """加载不存在的会话"""
        with pytest.raises(FileNotFoundError):
            manager.load_session("nonexistent")

    def test_load_latest_session(self, manager):
        """加载最新会话"""
        # 创建多个会话
        manager.create_session("old")
        manager.save_session()

        import time
        time.sleep(0.1)

        manager.create_session("new")
        manager.save_session()

        manager.set_current_session(None)
        loaded = manager.load_session()  # 不指定名称，加载最新的

        assert loaded.id == "new"

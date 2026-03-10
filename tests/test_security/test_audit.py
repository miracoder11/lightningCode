"""
AuditLogger 测试
"""

import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from lightning_code.security.audit import AuditEntry, AuditEventType, AuditLogger


@pytest.fixture
def audit_logger():
    """创建审计日志器实例"""
    return AuditLogger()


@pytest.fixture
def audit_logger_with_dir():
    """创建带目录的审计日志器"""
    with tempfile.TemporaryDirectory() as d:
        logger = AuditLogger(log_dir=d)
        yield logger, Path(d)


def test_initial_state(audit_logger):
    """测试初始状态"""
    assert len(audit_logger.entries) == 0
    assert audit_logger._enabled


def test_log_event(audit_logger):
    """测试记录事件"""
    entry = audit_logger.log(
        event_type=AuditEventType.TOOL_CALL,
        tool_name="read_file",
        args={"file_path": "/tmp/test.py"},
    )

    assert len(audit_logger.entries) == 1
    assert entry.tool_name == "read_file"


def test_log_tool_call(audit_logger):
    """测试记录工具调用"""
    entry = audit_logger.log_tool_call(
        tool_name="read_file",
        args={"file_path": "/tmp/test.py"},
        result="file content",
    )

    assert entry.event_type == AuditEventType.TOOL_CALL
    assert entry.tool_name == "read_file"
    assert entry.result == "file content"


def test_log_permission_request(audit_logger):
    """测试记录权限请求"""
    entry = audit_logger.log_permission_request(
        tool_name="bash",
        args={"command": "ls"},
        level="HIGH",
    )

    assert entry.event_type == AuditEventType.PERMISSION_REQUEST
    assert entry.level == "HIGH"


def test_log_permission_result(audit_logger):
    """测试记录权限结果"""
    # 授予
    entry = audit_logger.log_permission_result(
        tool_name="bash",
        args={"command": "ls"},
        granted=True,
        user_response="y",
    )

    assert entry.event_type == AuditEventType.PERMISSION_GRANTED

    # 拒绝
    entry = audit_logger.log_permission_result(
        tool_name="bash",
        args={"command": "rm"},
        granted=False,
        user_response="n",
    )

    assert entry.event_type == AuditEventType.PERMISSION_DENIED


def test_log_command(audit_logger):
    """测试记录命令执行"""
    entry = audit_logger.log_command(
        command="ls -la",
        success=True,
        output="file1.txt\nfile2.txt",
    )

    assert entry.event_type == AuditEventType.COMMAND_EXECUTED
    assert entry.result == "success"


def test_log_error(audit_logger):
    """测试记录错误"""
    entry = audit_logger.log_error(
        error="File not found",
        context={"path": "/tmp/test.py"},
    )

    assert entry.event_type == AuditEventType.ERROR
    assert entry.result == "File not found"


def test_get_entries(audit_logger):
    """测试获取条目"""
    audit_logger.log_tool_call("read_file", {}, "result1")
    audit_logger.log_tool_call("write_file", {}, "result2")
    audit_logger.log_permission_request("bash", {}, "HIGH")

    # 获取所有
    all_entries = audit_logger.get_entries()
    assert len(all_entries) == 3

    # 按类型过滤
    tool_entries = audit_logger.get_entries(event_type=AuditEventType.TOOL_CALL)
    assert len(tool_entries) == 2

    # 按工具名过滤
    read_entries = audit_logger.get_entries(tool_name="read_file")
    assert len(read_entries) == 1


def test_get_recent(audit_logger):
    """测试获取最近条目"""
    for i in range(20):
        audit_logger.log_tool_call(f"tool_{i}", {}, f"result_{i}")

    recent = audit_logger.get_recent(limit=5)

    assert len(recent) == 5
    # 应该是最新的
    assert recent[-1].tool_name == "tool_19"


def test_get_permission_stats(audit_logger):
    """测试获取权限统计"""
    audit_logger.log_permission_result("tool1", {}, True)
    audit_logger.log_permission_result("tool2", {}, True)
    audit_logger.log_permission_result("tool3", {}, False)

    stats = audit_logger.get_permission_stats()

    assert stats["total_requests"] == 3
    assert stats["granted"] == 2
    assert stats["denied"] == 1
    assert stats["grant_rate"] == 2/3


def test_enable_disable(audit_logger):
    """测试启用/禁用"""
    audit_logger.disable()

    audit_logger.log_tool_call("tool", {}, "result")

    # 禁用时不应记录
    assert len(audit_logger.entries) == 0

    audit_logger.enable()

    audit_logger.log_tool_call("tool", {}, "result")

    assert len(audit_logger.entries) == 1


def test_clear(audit_logger):
    """测试清空日志"""
    audit_logger.log_tool_call("tool", {}, "result")
    audit_logger.log_tool_call("tool", {}, "result")

    audit_logger.clear()

    assert len(audit_logger.entries) == 0


def test_entry_serialization():
    """测试条目序列化"""
    entry = AuditEntry(
        timestamp=datetime.now(),
        event_type=AuditEventType.TOOL_CALL,
        tool_name="read_file",
        args={"path": "/tmp/test.py"},
        result="content",
    )

    data = entry.to_dict()

    assert data["event_type"] == "tool_call"
    assert data["tool_name"] == "read_file"

    # 反序列化
    entry2 = AuditEntry.from_dict(data)
    assert entry2.tool_name == entry.tool_name


def test_save_and_load(audit_logger_with_dir):
    """测试保存和加载"""
    logger, log_dir = audit_logger_with_dir

    # 记录一些条目
    logger.log_tool_call("tool1", {}, "result1")
    logger.log_tool_call("tool2", {}, "result2")

    # 保存
    assert logger.save()
    assert len(logger.entries) == 0  # 保存后清空

    # 加载
    assert logger.load()
    assert len(logger.entries) == 2


def test_max_entries():
    """测试最大条目数"""
    logger = AuditLogger()
    logger.MAX_ENTRIES = 10

    for i in range(20):
        logger.log_tool_call(f"tool_{i}", {}, f"result_{i}")

    # 应该被限制
    assert len(logger.entries) <= logger.MAX_ENTRIES + 1  # +1 for rotation buffer


def test_get_entries_with_time_filter(audit_logger):
    """测试按时间过滤获取条目"""
    # 记录一些条目
    audit_logger.log_tool_call("old_tool", {}, "old")

    # 创建一个过去的时间
    past_time = datetime.now() - timedelta(hours=1)

    # 获取过去时间之后的条目
    entries = audit_logger.get_entries(since=past_time)

    assert len(entries) >= 1
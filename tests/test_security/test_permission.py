"""
PermissionManager 测试
"""

import pytest

from lightning_code.security.permission import PermissionManager, PermissionDecision
from lightning_code.security.policy import PermissionLevel, SecurityPolicy


@pytest.fixture
def permission_manager():
    """创建权限管理器实例"""
    return PermissionManager()


def test_check_permission_safe(permission_manager):
    """测试安全操作的权限检查"""
    decision = permission_manager.check_permission(
        "read_file",
        {"file_path": "/tmp/test.py"}
    )

    assert decision.allowed
    assert decision.level == PermissionLevel.SAFE


def test_check_permission_needs_confirmation(permission_manager):
    """测试需要确认的操作"""
    # 设置需要确认
    permission_manager.auto_approve_safe = False

    decision = permission_manager.check_permission(
        "write_file",
        {"file_path": "/tmp/test.py"}
    )

    # 应该需要用户确认
    assert decision.ask_user


def test_session_permission_caching(permission_manager):
    """测试会话权限缓存"""
    # 授予会话权限
    permission_manager.grant_session_permission(
        "write_file",
        {"file_path": "/tmp/test.py"}
    )

    # 再次检查应该使用缓存
    decision = permission_manager.check_permission(
        "write_file",
        {"file_path": "/tmp/test.py"}
    )

    assert decision.reason == "Permission cached in session"


def test_clear_session_permissions(permission_manager):
    """测试清空会话权限"""
    permission_manager.grant_session_permission(
        "write_file",
        {"file_path": "/tmp/test.py"}
    )

    permission_manager.clear_session_permissions()

    decision = permission_manager.check_permission(
        "write_file",
        {"file_path": "/tmp/test.py"}
    )

    # 应该不是缓存结果
    assert "cached" not in decision.reason.lower()


def test_confirmation_callback(permission_manager):
    """测试确认回调"""
    callback_called = []

    def callback(message, level):
        callback_called.append((message, level))
        return True

    permission_manager.set_confirmation_callback(callback)

    result = permission_manager.request_permission(
        "bash",
        {"command": "ls"},
        PermissionLevel.HIGH
    )

    assert result is True
    assert len(callback_called) == 1


def test_permission_decision_dataclass():
    """测试 PermissionDecision 数据类"""
    decision = PermissionDecision(
        allowed=True,
        level=PermissionLevel.SAFE,
        reason="Test reason",
        ask_user=False,
    )

    assert decision.allowed
    assert decision.level == PermissionLevel.SAFE
    assert not decision.ask_user


def test_auto_approve_safe_operations():
    """测试自动批准安全操作"""
    manager = PermissionManager(auto_approve_safe=True)

    # 安全操作应该自动批准
    decision = manager.check_permission(
        "read_file",
        {"file_path": "/tmp/test.py"}
    )

    assert decision.allowed
    assert not decision.ask_user


def test_revoke_session_permission(permission_manager):
    """测试撤销会话权限"""
    # 授予
    permission_manager.grant_session_permission(
        "write_file",
        {"file_path": "/tmp/test.py"}
    )

    # 撤销
    permission_manager.revoke_session_permission(
        "write_file",
        {"file_path": "/tmp/test.py"}
    )

    # 检查应该不是缓存结果
    decision = permission_manager.check_permission(
        "write_file",
        {"file_path": "/tmp/test.py"}
    )

    assert "cached" not in decision.reason.lower()
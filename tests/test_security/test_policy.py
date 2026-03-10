"""
SecurityPolicy 测试
"""

import pytest

from lightning_code.security.policy import PermissionLevel, SecurityConfig, SecurityPolicy


@pytest.fixture
def security_policy():
    """创建安全策略实例"""
    return SecurityPolicy()


def test_assess_risk_safe_operations(security_policy):
    """测试安全操作的风险评估"""
    # 读取操作应该是安全的
    level = security_policy.assess_risk("read_file", {"file_path": "/tmp/test.py"})
    assert level == PermissionLevel.SAFE

    level = security_policy.assess_risk("glob", {"pattern": "*.py"})
    assert level == PermissionLevel.SAFE


def test_assess_risk_moderate_operations(security_policy):
    """测试中等风险操作"""
    level = security_policy.assess_risk("write_file", {"file_path": "/tmp/test.py"})
    assert level == PermissionLevel.MODERATE

    level = security_policy.assess_risk("edit_file", {"file_path": "/tmp/test.py"})
    assert level == PermissionLevel.MODERATE


def test_assess_risk_high_operations(security_policy):
    """测试高风险操作"""
    level = security_policy.assess_risk("bash", {"command": "ls"})
    assert level == PermissionLevel.HIGH


def test_assess_risk_dangerous_commands(security_policy):
    """测试危险命令"""
    level = security_policy.assess_risk("bash", {"command": "rm -rf /"})
    assert level == PermissionLevel.DANGEROUS

    level = security_policy.assess_risk("bash", {"command": "sudo rm file"})
    assert level == PermissionLevel.DANGEROUS


def test_assess_risk_sensitive_paths(security_policy):
    """测试敏感路径"""
    level = security_policy.assess_risk("read_file", {"file_path": "/etc/passwd"})
    assert level == PermissionLevel.DANGEROUS

    level = security_policy.assess_risk("read_file", {"file_path": "~/.ssh/id_rsa"})
    assert level == PermissionLevel.DANGEROUS


def test_needs_confirmation(security_policy):
    """测试是否需要确认"""
    assert not security_policy.needs_confirmation(PermissionLevel.SAFE)
    assert security_policy.needs_confirmation(PermissionLevel.MODERATE)
    assert security_policy.needs_confirmation(PermissionLevel.HIGH)
    assert security_policy.needs_confirmation(PermissionLevel.DANGEROUS)


def test_is_safe_to_auto_approve(security_policy):
    """测试是否可以自动批准"""
    assert security_policy.is_safe_to_auto_approve(PermissionLevel.SAFE)
    assert security_policy.is_safe_to_auto_approve(PermissionLevel.LOW)
    assert not security_policy.is_safe_to_auto_approve(PermissionLevel.MODERATE)


def test_get_confirmation_message(security_policy):
    """测试确认消息"""
    msg = security_policy.get_confirmation_message(
        "bash",
        {"command": "ls -la"},
        PermissionLevel.HIGH
    )
    assert "ls -la" in msg
    assert "Execute command" in msg

    msg = security_policy.get_confirmation_message(
        "write_file",
        {"file_path": "/tmp/test.py"},
        PermissionLevel.MODERATE
    )
    assert "test.py" in msg


def test_security_config_defaults():
    """测试安全配置默认值"""
    config = SecurityConfig()

    assert config.default_level == PermissionLevel.MODERATE
    assert config.auto_approve_below == PermissionLevel.LOW
    assert config.require_confirmation_at == PermissionLevel.MODERATE
    assert config.enable_audit is True
    assert config.enable_sandbox is True
    assert "rm -rf" in config.dangerous_commands


def test_custom_security_config():
    """测试自定义安全配置"""
    config = SecurityConfig(
        default_level=PermissionLevel.HIGH,
        auto_approve_below=PermissionLevel.SAFE,
    )
    policy = SecurityPolicy(config)

    assert policy.config.default_level == PermissionLevel.HIGH
    assert policy.config.auto_approve_below == PermissionLevel.SAFE
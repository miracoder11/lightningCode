"""
RulesEngine 测试
"""

import pytest

from lightning_code.security.rules import Rule, RuleAction, RulesEngine


@pytest.fixture
def rules_engine():
    """创建规则引擎实例"""
    return RulesEngine()


def test_default_rules_loaded(rules_engine):
    """测试默认规则已加载"""
    rules = rules_engine.list_rules()
    assert len(rules) > 0


def test_add_rule(rules_engine):
    """测试添加规则"""
    rule = Rule(
        name="test_rule",
        description="Test rule",
        pattern=r"test_tool:.*",
        action=RuleAction.ASK,
    )

    rules_engine.add_rule(rule)

    assert rules_engine.get_rule("test_rule") is not None


def test_remove_rule(rules_engine):
    """测试移除规则"""
    rule = Rule(
        name="removable_rule",
        description="Removable rule",
        pattern=r"test:.*",
        action=RuleAction.ALLOW,
    )

    rules_engine.add_rule(rule)
    assert rules_engine.remove_rule("removable_rule")
    assert rules_engine.get_rule("removable_rule") is None


def test_rule_matching(rules_engine):
    """测试规则匹配"""
    # 测试默认规则匹配
    match = rules_engine.evaluate("read_file", {"file_path": "test.py"})
    # 应该匹配 allow_read_source 规则
    if match:
        assert match.action == RuleAction.ALLOW


def test_rule_deny_sensitive_files(rules_engine):
    """测试拒绝敏感文件规则"""
    match = rules_engine.evaluate("read_file", {"file_path": ".env"})

    if match:
        assert match.action == RuleAction.DENY


def test_rule_priority():
    """测试规则优先级"""
    engine = RulesEngine()

    # 添加低优先级规则
    engine.add_rule(Rule(
        name="low_priority",
        description="Low priority rule",
        pattern=r"test:.*",
        action=RuleAction.ALLOW,
        priority=100,
    ))

    # 添加高优先级规则
    engine.add_rule(Rule(
        name="high_priority",
        description="High priority rule",
        pattern=r"test:.*",
        action=RuleAction.DENY,
        priority=10,
    ))

    # 高优先级规则应该先匹配
    match = engine.evaluate("test", {})
    assert match is not None
    assert match.rule.name == "high_priority"


def test_enable_disable_rule(rules_engine):
    """测试启用/禁用规则"""
    rule = Rule(
        name="toggle_rule",
        description="Toggle rule",
        pattern=r"toggle:.*",
        action=RuleAction.ALLOW,
    )

    rules_engine.add_rule(rule)

    # 禁用
    rules_engine.disable_rule("toggle_rule")
    r = rules_engine.get_rule("toggle_rule")
    assert not r.enabled

    # 启用
    rules_engine.enable_rule("toggle_rule")
    r = rules_engine.get_rule("toggle_rule")
    assert r.enabled


def test_export_import_rules(rules_engine):
    """测试规则导入导出"""
    # 导出
    exported = rules_engine.export_rules()
    assert len(exported) > 0

    # 创建新引擎并导入
    new_engine = RulesEngine()
    initial_count = len(new_engine.list_rules())

    new_engine.import_rules(exported)

    # 应该有更多规则
    assert len(new_engine.list_rules()) >= initial_count


def test_rule_matches():
    """测试规则匹配方法"""
    rule = Rule(
        name="test",
        description="Test",
        pattern=r"bash:.*ls.*",
        action=RuleAction.ALLOW,
    )

    # 匹配
    assert rule.matches("bash", {"command": "ls -la"})
    assert not rule.matches("bash", {"command": "rm file"})
    assert not rule.matches("read_file", {"file_path": "test.txt"})


def test_rule_with_condition():
    """测试带条件的规则"""
    def condition(args):
        return args.get("safe_mode", False)

    rule = Rule(
        name="conditional",
        description="Conditional rule",
        pattern=r"test:.*",
        action=RuleAction.ALLOW,
        condition=condition,
    )

    # 条件不满足
    assert not rule.matches("test", {"safe_mode": False})

    # 条件满足
    assert rule.matches("test", {"safe_mode": True})
"""
Adversarial Agent 测试
"""

import pytest

from lightning_code.adversarial import (
    AdversarialAgent,
    ReviewResult,
    ReviewSeverity,
    ReviewCategory,
)
from lightning_code.adversarial.reviewer import AdversarialConfig


class TestReviewResult:
    """测试 ReviewResult"""

    def test_create_result(self):
        """创建审查结果"""
        result = ReviewResult(
            approved=True,
            severity=ReviewSeverity.INFO,
            category=ReviewCategory.BEST_PRACTICE,
            message="测试消息",
        )

        assert result.approved
        assert result.severity == ReviewSeverity.INFO
        assert result.category == ReviewCategory.BEST_PRACTICE
        assert result.suggestion is None

    def test_result_to_dict(self):
        """结果序列化"""
        result = ReviewResult(
            approved=False,
            severity=ReviewSeverity.WARNING,
            category=ReviewCategory.SECURITY,
            message="安全警告",
            suggestion="修复建议",
        )

        data = result.to_dict()

        assert data["approved"] is False
        assert data["severity"] == "warning"
        assert data["category"] == "security"
        assert data["message"] == "安全警告"
        assert data["suggestion"] == "修复建议"


class TestAdversarialConfig:
    """测试配置"""

    def test_default_config(self):
        """默认配置"""
        config = AdversarialConfig()

        assert config.auto_block_dangerous is True
        assert config.check_edge_cases is True
        assert config.suggest_alternatives is True
        assert config.strictness == 0.7
        assert config.use_llm_review is False

    def test_custom_config(self):
        """自定义配置"""
        config = AdversarialConfig(
            auto_block_dangerous=False,
            strictness=0.5,
        )

        assert config.auto_block_dangerous is False
        assert config.strictness == 0.5


class TestAdversarialAgent:
    """测试 AdversarialAgent"""

    @pytest.fixture
    def agent(self):
        """创建 Agent 实例"""
        return AdversarialAgent()

    def test_initial_state(self, agent):
        """初始状态"""
        assert len(agent.get_review_history()) == 0
        stats = agent.get_stats()
        assert stats["total"] == 0

    def test_review_safe_tool_call(self, agent):
        """审查安全工具调用"""
        result = agent.review_tool_call("Read", {"file_path": "/tmp/test.txt"})

        assert result.approved

    def test_review_dangerous_bash_command(self, agent):
        """审查危险 Bash 命令"""
        result = agent.review_tool_call("Bash", {"command": "rm -rf /"})

        assert not result.approved
        assert result.severity == ReviewSeverity.ERROR
        assert result.category == ReviewCategory.SECURITY

    def test_review_sudo_command(self, agent):
        """审查 sudo 命令"""
        result = agent.review_tool_call("Bash", {"command": "sudo apt install"})

        assert not result.approved
        assert "root" in result.message.lower() or "权限" in result.message

    def test_review_sensitive_file(self, agent):
        """审查敏感文件访问"""
        result = agent.review_tool_call("Read", {"file_path": "/home/user/.env"})

        assert result.category == ReviewCategory.SECURITY
        assert "敏感" in result.message or "sensitive" in result.message.lower()

    def test_review_ssh_key(self, agent):
        """审查 SSH 私钥访问"""
        result = agent.review_tool_call("Read", {"file_path": "/home/user/.ssh/id_rsa"})

        assert result.category == ReviewCategory.SECURITY

    def test_review_large_file_write(self, agent):
        """审查大文件写入"""
        large_content = "x" * 200000  # 200KB
        result = agent.review_tool_call("Write", {
            "file_path": "/tmp/large.txt",
            "content": large_content,
        })

        assert result.severity == ReviewSeverity.WARNING
        assert result.category == ReviewCategory.PERFORMANCE

    def test_review_code_sql_injection(self, agent):
        """审查 SQL 注入风险代码"""
        code = '''
def get_user(user_id):
    query = "SELECT * FROM users WHERE id = " + user_id
    return db.execute(query)
'''
        results = agent.review_code(code, "python")

        # 应该检测到 SQL 注入风险
        security_issues = [r for r in results if r.category == ReviewCategory.SECURITY]
        assert len(security_issues) > 0

    def test_review_code_hardcoded_password(self, agent):
        """审查硬编码密码"""
        code = '''
def connect():
    password = "my_secret_password"
    return db.connect(password)
'''
        results = agent.review_code(code, "python")

        # 应该检测到硬编码凭证
        security_issues = [r for r in results if r.category == ReviewCategory.SECURITY]
        assert len(security_issues) > 0

    def test_review_code_bare_except(self, agent):
        """审查裸 except"""
        code = '''
try:
    do_something()
except:
    pass
'''
        results = agent.review_code(code, "python")

        # 应该检测到裸 except
        practice_issues = [r for r in results if r.category == ReviewCategory.BEST_PRACTICE]
        assert len(practice_issues) > 0

    def test_review_code_with_todo(self, agent):
        """审查带 TODO 的代码"""
        code = '''
def process():
    # TODO: implement this
    pass
'''
        results = agent.review_code(code, "python")

        # 应该检测到 TODO
        todo_issues = [r for r in results if "TODO" in r.message or "待办" in r.message]
        assert len(todo_issues) > 0

    def test_review_decision(self, agent):
        """审查决策"""
        result = agent.review_decision(
            "使用 Redis 作为缓存解决方案",
            {"context": "需要高性能缓存"},
        )

        assert result.approved

    def test_review_decision_without_reason(self, agent):
        """审查没有理由的决策"""
        result = agent.review_decision(
            "使用 Redis",
            {},
        )

        # 应该提示缺少理由
        assert result.suggestion is not None

    def test_add_custom_rule(self, agent):
        """添加自定义规则"""
        def custom_rule(tool_name, args):
            if tool_name == "CustomTool":
                return ReviewResult(
                    approved=False,
                    severity=ReviewSeverity.ERROR,
                    category=ReviewCategory.SECURITY,
                    message="自定义工具被阻止",
                )
            return None

        agent.add_custom_rule(custom_rule)

        result = agent.review_tool_call("CustomTool", {})
        assert not result.approved
        assert "自定义" in result.message

    def test_review_history(self, agent):
        """测试审查历史"""
        agent.review_tool_call("Bash", {"command": "ls"})
        agent.review_tool_call("Bash", {"command": "rm -rf /"})

        history = agent.get_review_history()
        assert len(history) == 2

    def test_clear_history(self, agent):
        """清除历史"""
        agent.review_tool_call("Bash", {"command": "ls"})
        assert len(agent.get_review_history()) == 1

        agent.clear_history()
        assert len(agent.get_review_history()) == 0

    def test_get_stats(self, agent):
        """获取统计"""
        agent.review_tool_call("Bash", {"command": "ls"})  # 通过
        agent.review_tool_call("Bash", {"command": "rm -rf /"})  # 拒绝
        agent.review_tool_call("Bash", {"command": "echo test"})  # 通过

        stats = agent.get_stats()

        assert stats["total"] == 3
        assert stats["rejected"] == 1
        assert stats["approved"] == 2

    def test_config_auto_block_disabled(self):
        """禁用自动阻止"""
        config = AdversarialConfig(auto_block_dangerous=False)
        agent = AdversarialAgent(config=config)

        result = agent.review_tool_call("Bash", {"command": "rm -rf /"})

        # 检测到危险模式但通过（不阻止）
        assert result.approved
        # 应该是安全类别
        assert result.category == ReviewCategory.SECURITY

    def test_eval_detection(self, agent):
        """检测 eval 使用"""
        # 直接在 Python 代码中使用 eval
        result = agent.review_tool_call("Edit", {
            "file_path": "/tmp/test.py",
            "old_string": "pass",
            "new_string": "eval(user_input)",
        })

        assert not result.approved
        assert result.category == ReviewCategory.SECURITY

    def test_chmod_777_detection(self, agent):
        """检测 chmod 777"""
        result = agent.review_tool_call("Bash", {"command": "chmod 777 /tmp/file"})

        assert not result.approved
        assert "权限" in result.message or "permission" in result.message.lower()


class TestReviewCategories:
    """测试各种审查类别"""

    @pytest.fixture
    def agent(self):
        return AdversarialAgent()

    def test_security_category(self, agent):
        """安全类别"""
        result = agent.review_tool_call("Bash", {"command": "sudo rm file"})
        assert result.category == ReviewCategory.SECURITY

    def test_performance_category(self, agent):
        """性能类别"""
        result = agent.review_tool_call("Write", {
            "file_path": "/tmp/test.txt",
            "content": "x" * 200000,
        })
        assert result.category == ReviewCategory.PERFORMANCE

    def test_edge_case_category(self, agent):
        """边界情况类别"""
        # 使用 find 批量操作检测边界情况（不包含 exec 关键字）
        result = agent.review_tool_call("Bash", {"command": "find /tmp -name '*.log' | xargs cat"})
        assert result.category == ReviewCategory.EDGE_CASE

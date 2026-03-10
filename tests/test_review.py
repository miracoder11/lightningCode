"""
Code Review 测试
"""

import pytest
from unittest.mock import Mock, patch
from pathlib import Path

from lightning_code.review import (
    CodeReviewer,
    ReviewConfig,
    ReviewResult,
    ReviewMode,
    ReviewIssue,
    Severity,
)


class TestReviewEnums:
    """测试枚举"""

    def test_review_mode_values(self):
        """测试审查模式枚举"""
        assert ReviewMode.QUICK.value == "quick"
        assert ReviewMode.FULL.value == "full"
        assert ReviewMode.SECURITY.value == "security"
        assert ReviewMode.PERFORMANCE.value == "performance"
        assert ReviewMode.STYLE.value == "style"

    def test_severity_values(self):
        """测试严重程度枚举"""
        assert Severity.INFO.value == "info"
        assert Severity.WARNING.value == "warning"
        assert Severity.ERROR.value == "error"
        assert Severity.CRITICAL.value == "critical"


class TestReviewIssue:
    """测试审查问题"""

    def test_create_issue(self):
        """创建问题"""
        issue = ReviewIssue(
            file="test.py",
            line=10,
            severity=Severity.WARNING,
            category="style",
            message="Variable name too short",
            suggestion="Use more descriptive name",
        )

        assert issue.file == "test.py"
        assert issue.line == 10
        assert issue.severity == Severity.WARNING
        assert issue.category == "style"
        assert issue.message == "Variable name too short"
        assert issue.suggestion == "Use more descriptive name"

    def test_issue_to_dict(self):
        """问题序列化"""
        issue = ReviewIssue(
            file="test.py",
            line=5,
            severity=Severity.ERROR,
            category="security",
            message="SQL injection risk",
        )

        data = issue.to_dict()

        assert data["file"] == "test.py"
        assert data["line"] == 5
        assert data["severity"] == "error"
        assert data["category"] == "security"


class TestReviewResult:
    """测试审查结果"""

    def test_create_result(self):
        """创建结果"""
        result = ReviewResult(
            success=True,
            summary="Test review",
            stats={"total": 5},
        )

        assert result.success is True
        assert result.summary == "Test review"
        assert len(result.issues) == 0

    def test_result_to_dict(self):
        """结果序列化"""
        result = ReviewResult(
            success=True,
            issues=[
                ReviewIssue(
                    file="a.py",
                    line=1,
                    severity=Severity.INFO,
                    category="style",
                    message="test",
                )
            ],
            summary="Test",
            stats={"total": 1},
        )

        data = result.to_dict()

        assert data["success"] is True
        assert len(data["issues"]) == 1
        assert data["summary"] == "Test"

    def test_get_issues_by_severity(self):
        """按严重程度获取问题"""
        result = ReviewResult(
            success=True,
            issues=[
                ReviewIssue("a.py", 1, Severity.ERROR, "x", "e1"),
                ReviewIssue("a.py", 2, Severity.WARNING, "x", "w1"),
                ReviewIssue("a.py", 3, Severity.ERROR, "x", "e2"),
            ],
        )

        errors = result.get_issues_by_severity(Severity.ERROR)
        warnings = result.get_issues_by_severity(Severity.WARNING)

        assert len(errors) == 2
        assert len(warnings) == 1

    def test_get_issues_by_category(self):
        """按类别获取问题"""
        result = ReviewResult(
            success=True,
            issues=[
                ReviewIssue("a.py", 1, Severity.ERROR, "security", "s1"),
                ReviewIssue("a.py", 2, Severity.WARNING, "style", "st1"),
                ReviewIssue("a.py", 3, Severity.ERROR, "security", "s2"),
            ],
        )

        security = result.get_issues_by_category("security")
        style = result.get_issues_by_category("style")

        assert len(security) == 2
        assert len(style) == 1


class TestReviewConfig:
    """测试审查配置"""

    def test_default_config(self):
        """默认配置"""
        config = ReviewConfig()

        assert config.mode == ReviewMode.QUICK
        assert config.max_files == 50
        assert config.max_lines_per_file == 500
        assert config.check_security is True
        assert config.check_performance is True

    def test_custom_config(self):
        """自定义配置"""
        config = ReviewConfig(
            mode=ReviewMode.SECURITY,
            max_files=100,
            check_style=False,
        )

        assert config.mode == ReviewMode.SECURITY
        assert config.max_files == 100
        assert config.check_style is False


class TestCodeReviewer:
    """测试代码审查器"""

    @pytest.fixture
    def mock_provider(self):
        """模拟 Provider"""
        provider = Mock(spec=["chat"])
        provider.chat.return_value = {
            "content": """
## Summary
Test review summary.

## Issues
- **WARNING** Style: Variable name too short
  - File: test.py
  - Line: 10
  - Suggestion: Use more descriptive name

## Statistics
- Total issues: 1
- Critical: 0
- Errors: 0
- Warnings: 1
- Info: 0
"""
        }
        return provider

    @pytest.fixture
    def reviewer(self, mock_provider):
        """创建审查器"""
        return CodeReviewer(mock_provider)

    def test_create_reviewer(self, mock_provider):
        """创建审查器"""
        reviewer = CodeReviewer(mock_provider)
        assert reviewer._provider == mock_provider

    def test_review_empty_diff(self, reviewer):
        """审查空 diff"""
        result = reviewer.review_diff("")

        assert result.success is True
        assert "No changes" in result.summary

    def test_review_diff(self, reviewer, mock_provider):
        """审查 diff"""
        diff = """
diff --git a/test.py b/test.py
index 1234567..abcdefg 100644
--- a/test.py
+++ b/test.py
@@ -1,3 +1,4 @@
 def hello():
+    x = 1
     print("hello")
"""
        result = reviewer.review_diff(diff)

        assert result.success is True
        assert mock_provider.chat.called

    def test_review_diff_with_mode(self, reviewer, mock_provider):
        """使用特定模式审查 diff"""
        diff = "some diff content"
        result = reviewer.review_diff(diff, ReviewMode.SECURITY)

        assert result.success is True
        # 验证调用参数包含安全审查相关内容
        call_args = mock_provider.chat.call_args
        messages = call_args[0][0]
        assert "security" in messages[1]["content"].lower()

    def test_review_file_not_found(self, reviewer):
        """审查不存在的文件"""
        result = reviewer.review_file("/nonexistent/file.py")

        assert result.success is False
        assert "not found" in result.summary.lower()

    def test_review_file(self, reviewer, mock_provider, tmp_path):
        """审查文件"""
        test_file = tmp_path / "test.py"
        test_file.write_text("def hello():\n    x = 1\n    print('hello')\n")

        result = reviewer.review_file(test_file)

        assert result.success is True
        assert mock_provider.chat.called

    def test_review_staged(self, reviewer):
        """审查暂存更改"""
        with patch.object(reviewer, "_get_git_diff", return_value="diff content"):
            with patch.object(reviewer, "review_diff") as mock_review:
                mock_review.return_value = ReviewResult(success=True)
                result = reviewer.review_staged()

                # 验证调用了 review_diff
                mock_review.assert_called_once()

    def test_review_unstaged(self, reviewer):
        """审查未暂存更改"""
        with patch.object(reviewer, "_get_git_diff", return_value="diff content"):
            with patch.object(reviewer, "review_diff") as mock_review:
                mock_review.return_value = ReviewResult(success=True)
                result = reviewer.review_unstaged()

                mock_review.assert_called_once()

    def test_review_branch(self, reviewer):
        """审查分支更改"""
        with patch.object(reviewer, "_get_git_diff", return_value="diff content"):
            with patch.object(reviewer, "review_diff") as mock_review:
                mock_review.return_value = ReviewResult(success=True)
                result = reviewer.review_branch("main")

                mock_review.assert_called_once()

    def test_set_project_root(self, reviewer, tmp_path):
        """设置项目根目录"""
        reviewer.set_project_root(tmp_path)
        assert reviewer._project_root == tmp_path

    def test_parse_review_response(self, reviewer):
        """解析审查响应"""
        response = """
## Summary
Found some issues.

## Issues
- **ERROR** Security: SQL injection risk
  - File: db.py
  - Line: 15
  - Suggestion: Use parameterized queries

- **WARNING** Style: Variable name too short
  - File: utils.py
  - Line: 23

## Statistics
- Total issues: 2
"""

        result = reviewer._parse_review_response(response, "test context")

        assert result.success is True
        assert len(result.issues) >= 1
        assert result.stats["total_issues"] >= 1

    def test_provider_error(self, mock_provider):
        """Provider 错误处理"""
        mock_provider.chat.side_effect = Exception("API error")
        reviewer = CodeReviewer(mock_provider)

        result = reviewer.review_diff("some diff")

        assert result.success is False
        assert "error" in result.summary.lower() or "failed" in result.summary.lower()


class TestReviewModes:
    """测试不同审查模式"""

    @pytest.fixture
    def mock_provider(self):
        """模拟 Provider"""
        provider = Mock(spec=["chat"])
        provider.chat.return_value = {"content": "## Summary\nOK\n## Statistics\n- Total: 0"}
        return provider

    def test_quick_mode(self, mock_provider):
        """快速模式"""
        reviewer = CodeReviewer(mock_provider, ReviewConfig(mode=ReviewMode.QUICK))
        result = reviewer.review_diff("test")

        assert result.success is True

    def test_full_mode(self, mock_provider):
        """完整模式"""
        reviewer = CodeReviewer(mock_provider, ReviewConfig(mode=ReviewMode.FULL))
        result = reviewer.review_diff("test")

        assert result.success is True

    def test_security_mode(self, mock_provider):
        """安全模式"""
        reviewer = CodeReviewer(mock_provider, ReviewConfig(mode=ReviewMode.SECURITY))
        result = reviewer.review_diff("test")

        assert result.success is True

    def test_performance_mode(self, mock_provider):
        """性能模式"""
        reviewer = CodeReviewer(mock_provider, ReviewConfig(mode=ReviewMode.PERFORMANCE))
        result = reviewer.review_diff("test")

        assert result.success is True

    def test_style_mode(self, mock_provider):
        """风格模式"""
        reviewer = CodeReviewer(mock_provider, ReviewConfig(mode=ReviewMode.STYLE))
        result = reviewer.review_diff("test")

        assert result.success is True

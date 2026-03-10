"""
Code Reviewer - AI 驱动的代码审查

提供自动化的代码审查功能，包括：
- 代码质量检查
- 安全漏洞扫描
- 性能优化建议
- 最佳实践建议
"""

import subprocess
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from ..provider import ClaudeProvider


class ReviewMode(Enum):
    """审查模式"""
    QUICK = "quick"           # 快速审查
    FULL = "full"             # 完整审查
    SECURITY = "security"     # 安全审查
    PERFORMANCE = "performance"  # 性能审查
    STYLE = "style"           # 代码风格审查


class Severity(Enum):
    """问题严重程度"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class ReviewIssue:
    """审查问题"""
    file: str
    line: int | None
    severity: Severity
    category: str
    message: str
    suggestion: str | None = None
    code_snippet: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "file": self.file,
            "line": self.line,
            "severity": self.severity.value,
            "category": self.category,
            "message": self.message,
            "suggestion": self.suggestion,
            "code_snippet": self.code_snippet,
        }


@dataclass
class ReviewResult:
    """审查结果"""
    success: bool
    issues: list[ReviewIssue] = field(default_factory=list)
    summary: str = ""
    stats: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "issues": [issue.to_dict() for issue in self.issues],
            "summary": self.summary,
            "stats": self.stats,
        }

    def get_issues_by_severity(self, severity: Severity) -> list[ReviewIssue]:
        """按严重程度获取问题"""
        return [issue for issue in self.issues if issue.severity == severity]

    def get_issues_by_category(self, category: str) -> list[ReviewIssue]:
        """按类别获取问题"""
        return [issue for issue in self.issues if issue.category == category]


@dataclass
class ReviewConfig:
    """审查配置"""
    mode: ReviewMode = ReviewMode.QUICK
    max_files: int = 50
    max_lines_per_file: int = 500
    include_patterns: list[str] = field(default_factory=lambda: ["*.py", "*.js", "*.ts", "*.tsx", "*.java", "*.go"])
    exclude_patterns: list[str] = field(default_factory=lambda: ["*test*", "*spec*", "*.min.js", "*.lock"])
    check_security: bool = True
    check_performance: bool = True
    check_style: bool = True
    check_best_practices: bool = True


class CodeReviewer:
    """
    代码审查器

    提供 AI 驱动的代码审查功能
    """

    # 审查提示模板
    REVIEW_PROMPTS = {
        ReviewMode.QUICK: """Review the following code changes quickly. Focus on:
1. Critical bugs and errors
2. Security vulnerabilities
3. Major code quality issues

Provide a concise list of issues with severity levels.""",

        ReviewMode.FULL: """Perform a comprehensive code review of the following changes. Analyze:
1. Code correctness and potential bugs
2. Security vulnerabilities and risks
3. Performance issues and optimizations
4. Code style and readability
5. Best practices and patterns
6. Error handling
7. Test coverage suggestions

Provide detailed feedback with specific line numbers and suggestions.""",

        ReviewMode.SECURITY: """Perform a security-focused code review. Check for:
1. SQL injection vulnerabilities
2. XSS (Cross-Site Scripting) risks
3. CSRF vulnerabilities
4. Authentication and authorization issues
5. Sensitive data exposure
6. Insecure configurations
7. Dependency vulnerabilities
8. Input validation issues
9. Command injection risks
10. Path traversal vulnerabilities

Provide a detailed security assessment with severity levels.""",

        ReviewMode.PERFORMANCE: """Perform a performance-focused code review. Analyze:
1. Algorithm complexity
2. Memory usage patterns
3. Database query efficiency
4. Caching opportunities
5. Network request optimization
6. Resource leaks
7. Unnecessary computations
8. Large data structure handling

Provide specific optimization suggestions.""",

        ReviewMode.STYLE: """Perform a code style review. Check for:
1. Naming conventions
2. Code organization
3. Documentation and comments
4. Formatting consistency
5. Code duplication
6. Function/method length
7. File organization

Provide style improvement suggestions.""",
    }

    def __init__(
        self,
        provider: ClaudeProvider,
        config: ReviewConfig | None = None,
    ):
        """初始化代码审查器"""
        self._provider = provider
        self._config = config or ReviewConfig()
        self._project_root = Path.cwd()

    def set_project_root(self, path: Path | str):
        """设置项目根目录"""
        self._project_root = Path(path)

    def review_diff(self, diff: str, mode: ReviewMode | None = None) -> ReviewResult:
        """
        审查 Git diff

        Args:
            diff: Git diff 输出
            mode: 审查模式

        Returns:
            审查结果
        """
        mode = mode or self._config.mode

        if not diff.strip():
            return ReviewResult(
                success=True,
                summary="No changes to review.",
                stats={"total_issues": 0},
            )

        # 构建审查提示
        prompt = self._build_review_prompt(diff, mode)

        # 调用 AI 进行审查
        try:
            response = self._provider.chat([
                {"role": "system", "content": "You are an expert code reviewer. Provide clear, actionable feedback in a structured format."},
                {"role": "user", "content": prompt},
            ])

            content = response.get("content", "")

            # 解析审查结果
            return self._parse_review_response(content, diff)

        except Exception as e:
            return ReviewResult(
                success=False,
                summary=f"Review failed: {e}",
                stats={"error": 1},
            )

    def review_file(self, file_path: Path | str, mode: ReviewMode | None = None) -> ReviewResult:
        """
        审查单个文件

        Args:
            file_path: 文件路径
            mode: 审查模式

        Returns:
            审查结果
        """
        file_path = Path(file_path)

        if not file_path.exists():
            return ReviewResult(
                success=False,
                summary=f"File not found: {file_path}",
                stats={"error": 1},
            )

        try:
            content = file_path.read_text(encoding="utf-8")
        except Exception as e:
            return ReviewResult(
                success=False,
                summary=f"Failed to read file: {e}",
                stats={"error": 1},
            )

        # 限制文件大小
        if len(content.splitlines()) > self._config.max_lines_per_file:
            return ReviewResult(
                success=False,
                summary=f"File too large (>{self._config.max_lines_per_file} lines)",
                stats={"error": 1},
            )

        # 构建审查提示
        prompt = self._build_file_review_prompt(file_path.name, content, mode or self._config.mode)

        try:
            response = self._provider.chat([
                {"role": "system", "content": "You are an expert code reviewer. Provide clear, actionable feedback."},
                {"role": "user", "content": prompt},
            ])

            content = response.get("content", "")
            return self._parse_review_response(content, f"File: {file_path.name}")

        except Exception as e:
            return ReviewResult(
                success=False,
                summary=f"Review failed: {e}",
                stats={"error": 1},
            )

    def review_staged(self, mode: ReviewMode | None = None) -> ReviewResult:
        """
        审查暂存的更改

        Returns:
            审查结果
        """
        diff = self._get_git_diff("--staged")
        return self.review_diff(diff, mode)

    def review_unstaged(self, mode: ReviewMode | None = None) -> ReviewResult:
        """
        审查未暂存的更改

        Returns:
            审查结果
        """
        diff = self._get_git_diff()
        return self.review_diff(diff, mode)

    def review_branch(self, base_branch: str = "main", mode: ReviewMode | None = None) -> ReviewResult:
        """
        审查分支更改

        Args:
            base_branch: 基础分支
            mode: 审查模式

        Returns:
            审查结果
        """
        diff = self._get_git_diff(f"{base_branch}...HEAD")
        return self.review_diff(diff, mode)

    def _get_git_diff(self, *args) -> str:
        """获取 Git diff"""
        try:
            cmd = ["git", "diff", *args]
            result = subprocess.run(
                cmd,
                cwd=self._project_root,
                capture_output=True,
                text=True,
                timeout=30,
            )
            return result.stdout
        except Exception as e:
            return ""

    def _build_review_prompt(self, diff: str, mode: ReviewMode) -> str:
        """构建审查提示"""
        base_prompt = self.REVIEW_PROMPTS.get(mode, self.REVIEW_PROMPTS[ReviewMode.QUICK])

        return f"""{base_prompt}

Code changes to review:

```diff
{diff}
```

Format your response as:
## Summary
[Brief summary of findings]

## Issues
[For each issue, use this format:]
- **[SEVERITY]** [Category]: [Message]
  - File: [filename]
  - Line: [line number]
  - Suggestion: [improvement suggestion]

## Statistics
- Total issues: [count]
- Critical: [count]
- Errors: [count]
- Warnings: [count]
- Info: [count]
"""

    def _build_file_review_prompt(self, filename: str, content: str, mode: ReviewMode) -> str:
        """构建文件审查提示"""
        base_prompt = self.REVIEW_PROMPTS.get(mode, self.REVIEW_PROMPTS[ReviewMode.QUICK])

        return f"""{base_prompt}

File: {filename}

```
{content}
```

Format your response as:
## Summary
[Brief summary of findings]

## Issues
[For each issue, use this format:]
- **[SEVERITY]** [Category]: [Message]
  - Line: [line number]
  - Suggestion: [improvement suggestion]

## Statistics
- Total issues: [count]
- Critical: [count]
- Errors: [count]
- Warnings: [count]
- Info: [count]
"""

    def _parse_review_response(self, response: str, context: str) -> ReviewResult:
        """解析审查响应"""
        issues: list[ReviewIssue] = []

        # 简单解析逻辑
        current_file = ""
        lines = response.split("\n")

        for line in lines:
            # 尝试提取文件名
            if "File:" in line:
                parts = line.split("File:")
                if len(parts) > 1:
                    current_file = parts[1].strip()

            # 尝试解析问题
            if line.strip().startswith("- **"):
                # 解析严重程度
                severity = Severity.INFO
                if "CRITICAL" in line.upper():
                    severity = Severity.CRITICAL
                elif "ERROR" in line.upper():
                    severity = Severity.ERROR
                elif "WARNING" in line.upper():
                    severity = Severity.WARNING

                # 解析类别和消息
                message = line.replace("- **", "").replace("**", "").strip()

                # 提取行号
                line_num = None
                for l in lines[lines.index(line):lines.index(line) + 5]:
                    if "Line:" in l:
                        try:
                            line_num = int(l.split("Line:")[1].strip().split()[0])
                        except (ValueError, IndexError):
                            pass
                        break

                issues.append(ReviewIssue(
                    file=current_file or "unknown",
                    line=line_num,
                    severity=severity,
                    category="general",
                    message=message,
                ))

        # 计算统计
        stats = {
            "total_issues": len(issues),
            "critical": len([i for i in issues if i.severity == Severity.CRITICAL]),
            "errors": len([i for i in issues if i.severity == Severity.ERROR]),
            "warnings": len([i for i in issues if i.severity == Severity.WARNING]),
            "info": len([i for i in issues if i.severity == Severity.INFO]),
        }

        # 提取摘要
        summary = ""
        in_summary = False
        for line in lines:
            if "## Summary" in line:
                in_summary = True
                continue
            if in_summary and line.startswith("##"):
                break
            if in_summary and line.strip():
                summary += line + " "

        return ReviewResult(
            success=True,
            issues=issues,
            summary=summary.strip() or "Review completed.",
            stats=stats,
        )


# 导出
__all__ = [
    "CodeReviewer",
    "ReviewConfig",
    "ReviewResult",
    "ReviewMode",
    "ReviewIssue",
    "Severity",
]

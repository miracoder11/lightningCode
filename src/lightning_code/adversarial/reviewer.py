"""
Adversarial Agent - 审查和质疑 Agent 的决策

基于学术论文 "Adversarial Agent" 的概念，提供批判性审查功能。
"""

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

from ..provider import ClaudeProvider


class ReviewSeverity(Enum):
    """审查结果严重程度"""
    INFO = "info"           # 信息提示
    WARNING = "warning"     # 警告
    ERROR = "error"         # 错误
    CRITICAL = "critical"   # 严重问题


class ReviewCategory(Enum):
    """审查类别"""
    SECURITY = "security"       # 安全问题
    CORRECTNESS = "correctness" # 正确性
    PERFORMANCE = "performance" # 性能
    STYLE = "style"            # 代码风格
    EDGE_CASE = "edge_case"    # 边界情况
    BEST_PRACTICE = "best_practice"  # 最佳实践


@dataclass
class ReviewResult:
    """审查结果"""
    approved: bool
    severity: ReviewSeverity
    category: ReviewCategory
    message: str
    suggestion: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "approved": self.approved,
            "severity": self.severity.value,
            "category": self.category.value,
            "message": self.message,
            "suggestion": self.suggestion,
            "details": self.details,
        }


@dataclass
class AdversarialConfig:
    """对抗 Agent 配置"""
    # 是否自动阻止危险操作
    auto_block_dangerous: bool = True

    # 是否检查边界情况
    check_edge_cases: bool = True

    # 是否建议替代方案
    suggest_alternatives: bool = True

    # 严格程度 (0-1)
    strictness: float = 0.7

    # 使用 LLM 进行深度审查
    use_llm_review: bool = False


class AdversarialAgent:
    """
    对抗 Agent - 审查和质疑主 Agent 的决策

    功能：
    1. 工具调用审查 - 检查工具调用的安全性和合理性
    2. 代码审查 - 检查代码变更的潜在问题
    3. 决策审查 - 质疑和挑战 Agent 的决策
    4. 边界情况检测 - 识别可能的边界情况

    使用方式：
    1. 在执行工具前调用 review_tool_call()
    2. 在代码变更后调用 review_code()
    3. 在重要决策时调用 review_decision()
    """

    # 危险命令模式
    DANGEROUS_PATTERNS = [
        (r"rm\s+-rf", "危险删除命令", "使用更安全的删除方式"),
        (r"sudo\s+", "需要 root 权限", "考虑是否有更安全的替代方案"),
        (r">\s*/", "重定向到系统目录", "避免写入系统目录"),
        (r"chmod\s+777", "过于宽松的权限", "使用最小必要权限"),
        (r"\beval\s*\(", "动态代码执行", "避免使用 eval，有安全风险"),
        (r"\bexec\s*\(", "动态代码执行", "避免使用 exec，有安全风险"),
        (r"__import__", "动态导入", "可能有安全风险"),
        (r"subprocess\.call.*shell=True", "Shell 注入风险", "使用 shell=False 并传递参数列表"),
    ]

    # 敏感文件模式
    SENSITIVE_FILE_PATTERNS = [
        (r"\.env$", "环境变量文件", "可能包含敏感信息"),
        (r"id_rsa", "SSH 私钥", "敏感凭证文件"),
        (r"\.pem$", "证书文件", "可能包含敏感凭证"),
        (r"\.key$", "密钥文件", "可能包含敏感凭证"),
        (r"credentials", "凭证文件", "可能包含敏感信息"),
        (r"password", "密码文件", "可能包含敏感信息"),
        (r"secret", "机密文件", "可能包含敏感信息"),
    ]

    def __init__(
        self,
        config: AdversarialConfig | None = None,
        provider: ClaudeProvider | None = None,
    ):
        self.config = config or AdversarialConfig()
        self.provider = provider

        # 审查历史
        self._review_history: list[ReviewResult] = []

        # 自定义审查规则
        self._custom_rules: list[Callable] = []

    def review_tool_call(
        self,
        tool_name: str,
        args: dict[str, Any],
    ) -> ReviewResult:
        """
        审查工具调用

        Args:
            tool_name: 工具名称
            args: 工具参数

        Returns:
            审查结果
        """
        # 1. 检查危险模式（始终返回检测结果）
        result = self._check_dangerous_patterns(tool_name, args)
        if result:
            self._review_history.append(result)
            return result

        # 2. 检查敏感文件访问（始终返回检测结果）
        result = self._check_sensitive_files(tool_name, args)
        if result:
            self._review_history.append(result)
            return result

        # 3. 检查边界情况
        if self.config.check_edge_cases:
            result = self._check_edge_cases(tool_name, args)
            if result:
                self._review_history.append(result)
                return result

        # 4. 运行自定义规则
        for rule in self._custom_rules:
            result = rule(tool_name, args)
            if result and not result.approved:
                self._review_history.append(result)
                return result

        # 5. LLM 深度审查（如果启用）
        if self.config.use_llm_review and self.provider:
            result = self._llm_review_tool_call(tool_name, args)
            if result:
                self._review_history.append(result)
                return result

        # 默认通过
        result = ReviewResult(
            approved=True,
            severity=ReviewSeverity.INFO,
            category=ReviewCategory.BEST_PRACTICE,
            message="工具调用审查通过",
        )
        self._review_history.append(result)
        return result

    def review_code(
        self,
        code: str,
        language: str = "python",
        context: str | None = None,
    ) -> list[ReviewResult]:
        """
        审查代码

        Args:
            code: 代码内容
            language: 编程语言
            context: 上下文描述

        Returns:
            审查结果列表
        """
        results = []

        # 1. 安全检查
        security_results = self._check_code_security(code, language)
        results.extend(security_results)

        # 2. 代码质量检查
        quality_results = self._check_code_quality(code, language)
        results.extend(quality_results)

        # 3. 最佳实践检查
        practice_results = self._check_best_practices(code, language)
        results.extend(practice_results)

        self._review_history.extend(results)
        return results

    def review_decision(
        self,
        decision: str,
        context: dict[str, Any],
    ) -> ReviewResult:
        """
        审查决策

        Args:
            decision: 决策描述
            context: 决策上下文

        Returns:
            审查结果
        """
        # 简单的规则检查
        decision_lower = decision.lower()

        # 检查是否有明确的理由
        if "因为" not in decision_lower and "because" not in decision_lower:
            result = ReviewResult(
                approved=True,
                severity=ReviewSeverity.INFO,
                category=ReviewCategory.BEST_PRACTICE,
                message="决策缺少明确的理由说明",
                suggestion="建议说明为什么选择这个方案",
            )
            self._review_history.append(result)
            return result

        result = ReviewResult(
            approved=True,
            severity=ReviewSeverity.INFO,
            category=ReviewCategory.BEST_PRACTICE,
            message="决策审查通过",
        )
        self._review_history.append(result)
        return result

    def add_custom_rule(self, rule: Callable) -> None:
        """
        添加自定义审查规则

        Args:
            rule: 审查函数，签名为 (tool_name, args) -> ReviewResult | None
        """
        self._custom_rules.append(rule)

    def get_review_history(self) -> list[ReviewResult]:
        """获取审查历史"""
        return self._review_history.copy()

    def clear_history(self) -> None:
        """清除审查历史"""
        self._review_history.clear()

    def get_stats(self) -> dict[str, Any]:
        """获取审查统计"""
        total = len(self._review_history)
        if total == 0:
            return {"total": 0}

        approved = sum(1 for r in self._review_history if r.approved)
        by_severity = {}
        by_category = {}

        for result in self._review_history:
            sev = result.severity.value
            cat = result.category.value
            by_severity[sev] = by_severity.get(sev, 0) + 1
            by_category[cat] = by_category.get(cat, 0) + 1

        return {
            "total": total,
            "approved": approved,
            "rejected": total - approved,
            "approval_rate": approved / total,
            "by_severity": by_severity,
            "by_category": by_category,
        }

    # 内部方法

    def _check_dangerous_patterns(
        self,
        tool_name: str,
        args: dict[str, Any],
    ) -> ReviewResult | None:
        """检查危险模式"""
        # 检查 Bash 命令
        if tool_name == "Bash":
            command = args.get("command", "")
            for pattern, msg, suggestion in self.DANGEROUS_PATTERNS:
                if re.search(pattern, command, re.IGNORECASE):
                    return ReviewResult(
                        approved=not self.config.auto_block_dangerous,
                        severity=ReviewSeverity.ERROR,
                        category=ReviewCategory.SECURITY,
                        message=f"检测到危险模式: {msg}",
                        suggestion=suggestion,
                        details={"pattern": pattern, "command": command},
                    )

        # 检查 Edit 操作
        if tool_name == "Edit":
            new_string = args.get("new_string", "")
            for pattern, msg, suggestion in self.DANGEROUS_PATTERNS:
                if re.search(pattern, new_string, re.IGNORECASE):
                    return ReviewResult(
                        approved=not self.config.auto_block_dangerous,
                        severity=ReviewSeverity.WARNING,
                        category=ReviewCategory.SECURITY,
                        message=f"代码变更包含危险模式: {msg}",
                        suggestion=suggestion,
                    )

        return None

    def _check_sensitive_files(
        self,
        tool_name: str,
        args: dict[str, Any],
    ) -> ReviewResult | None:
        """检查敏感文件访问"""
        # 获取文件路径
        file_path = None
        if tool_name in ("Read", "Write", "Edit"):
            file_path = args.get("file_path", "")
        elif tool_name == "Glob":
            file_path = args.get("pattern", "")

        if not file_path:
            return None

        for pattern, msg, suggestion in self.SENSITIVE_FILE_PATTERNS:
            if re.search(pattern, file_path, re.IGNORECASE):
                return ReviewResult(
                    approved=not self.config.auto_block_dangerous,
                    severity=ReviewSeverity.WARNING,
                    category=ReviewCategory.SECURITY,
                    message=f"访问敏感文件: {msg}",
                    suggestion=suggestion,
                    details={"file_path": file_path},
                )

        return None

    def _check_edge_cases(
        self,
        tool_name: str,
        args: dict[str, Any],
    ) -> ReviewResult | None:
        """检查边界情况"""
        # 检查大文件操作
        if tool_name == "Write":
            content = args.get("content", "")
            if len(content) > 100000:  # 100KB
                return ReviewResult(
                    approved=True,
                    severity=ReviewSeverity.WARNING,
                    category=ReviewCategory.PERFORMANCE,
                    message="写入大文件，可能影响性能",
                    suggestion="考虑分批写入或使用流式处理",
                )

        # 检查批量操作
        if tool_name == "Bash":
            command = args.get("command", "")
            # find -exec 或 find | xargs 等批量操作
            if ("find" in command and ("-exec" in command or "xargs" in command)):
                return ReviewResult(
                    approved=True,
                    severity=ReviewSeverity.INFO,
                    category=ReviewCategory.EDGE_CASE,
                    message="批量文件操作，注意性能影响",
                    suggestion="考虑限制操作范围或添加超时",
                )

        return None

    def _check_code_security(
        self,
        code: str,
        language: str,
    ) -> list[ReviewResult]:
        """检查代码安全"""
        results = []

        if language == "python":
            # 检查 SQL 注入风险
            if "execute" in code and "+" in code:
                results.append(ReviewResult(
                    approved=True,
                    severity=ReviewSeverity.WARNING,
                    category=ReviewCategory.SECURITY,
                    message="可能存在 SQL 注入风险",
                    suggestion="使用参数化查询代替字符串拼接",
                ))

            # 检查硬编码密码
            password_patterns = [
                r'password\s*=\s*["\']',
                r'api_key\s*=\s*["\']',
                r'secret\s*=\s*["\']',
            ]
            for pattern in password_patterns:
                if re.search(pattern, code, re.IGNORECASE):
                    results.append(ReviewResult(
                        approved=True,
                        severity=ReviewSeverity.WARNING,
                        category=ReviewCategory.SECURITY,
                        message="检测到可能的硬编码凭证",
                        suggestion="使用环境变量或配置文件存储敏感信息",
                    ))
                    break

        return results

    def _check_code_quality(
        self,
        code: str,
        language: str,
    ) -> list[ReviewResult]:
        """检查代码质量"""
        results = []

        # 检查过长函数
        lines = code.split("\n")
        if len(lines) > 50:
            results.append(ReviewResult(
                approved=True,
                severity=ReviewSeverity.INFO,
                category=ReviewCategory.STYLE,
                message="代码较长，考虑拆分",
                suggestion="将复杂函数拆分为更小的函数",
            ))

        # 检查 TODO/FIXME
        for line_num, line in enumerate(lines):
            if "TODO" in line or "FIXME" in line:
                results.append(ReviewResult(
                    approved=True,
                    severity=ReviewSeverity.INFO,
                    category=ReviewCategory.BEST_PRACTICE,
                    message=f"第 {line_num + 1} 行有待办事项",
                    suggestion="记得处理 TODO/FIXME 标记",
                ))

        return results

    def _check_best_practices(
        self,
        code: str,
        language: str,
    ) -> list[ReviewResult]:
        """检查最佳实践"""
        results = []

        if language == "python":
            # 检查缺少 docstring
            if "def " in code and '"""' not in code and "'''" not in code:
                if self.config.strictness > 0.5:
                    results.append(ReviewResult(
                        approved=True,
                        severity=ReviewSeverity.INFO,
                        category=ReviewCategory.BEST_PRACTICE,
                        message="函数缺少文档字符串",
                        suggestion="添加 docstring 说明函数用途",
                    ))

            # 检查异常处理
            if "try:" in code and "except:" in code and "except Exception:" not in code:
                results.append(ReviewResult(
                    approved=True,
                    severity=ReviewSeverity.WARNING,
                    category=ReviewCategory.BEST_PRACTICE,
                    message="使用裸 except，可能隐藏错误",
                    suggestion="指定具体的异常类型",
                ))

        return results

    def _llm_review_tool_call(
        self,
        tool_name: str,
        args: dict[str, Any],
    ) -> ReviewResult | None:
        """使用 LLM 进行深度审查"""
        if not self.provider:
            return None

        try:
            prompt = f"""请审查以下工具调用是否有潜在问题：

工具名称: {tool_name}
参数: {args}

请从以下角度审查：
1. 安全性 - 是否有安全风险
2. 正确性 - 参数是否合理
3. 边界情况 - 是否遗漏边界情况

如果没有问题，回复 "APPROVED"。
如果有问题，回复格式：
SEVERITY: [info/warning/error/critical]
CATEGORY: [security/correctness/performance/style/edge_case/best_practice]
MESSAGE: 问题描述
SUGGESTION: 建议的解决方案
"""

            response = self.provider.chat(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=500,
            )

            content = response.get("content", "")

            if "APPROVED" in content:
                return None

            # 解析响应
            severity = ReviewSeverity.INFO
            category = ReviewCategory.BEST_PRACTICE
            message = ""
            suggestion = None

            for line in content.split("\n"):
                if line.startswith("SEVERITY:"):
                    sev = line.split(":", 1)[1].strip().lower()
                    severity = ReviewSeverity(sev) if sev in [s.value for s in ReviewSeverity] else ReviewSeverity.INFO
                elif line.startswith("CATEGORY:"):
                    cat = line.split(":", 1)[1].strip().lower()
                    category = ReviewCategory(cat) if cat in [c.value for c in ReviewCategory] else ReviewCategory.BEST_PRACTICE
                elif line.startswith("MESSAGE:"):
                    message = line.split(":", 1)[1].strip()
                elif line.startswith("SUGGESTION:"):
                    suggestion = line.split(":", 1)[1].strip()

            if message:
                return ReviewResult(
                    approved=severity not in (ReviewSeverity.ERROR, ReviewSeverity.CRITICAL),
                    severity=severity,
                    category=category,
                    message=message,
                    suggestion=suggestion,
                )

        except Exception:
            pass

        return None

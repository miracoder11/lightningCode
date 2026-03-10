"""
安全策略和权限级别定义
"""

from enum import Enum
from dataclasses import dataclass
from typing import Callable, Any


class PermissionLevel(Enum):
    """
    权限级别

    定义操作的风险等级和所需的确认级别
    """
    SAFE = "safe"           # 安全操作，自动执行
    LOW = "low"             # 低风险，可选确认
    MODERATE = "moderate"   # 中等风险，建议确认
    HIGH = "high"           # 高风险，必须确认
    DANGEROUS = "dangerous" # 危险操作，必须明确确认


@dataclass
class SecurityConfig:
    """安全配置"""
    # 默认权限级别
    default_level: PermissionLevel = PermissionLevel.MODERATE

    # 自动批准阈值
    auto_approve_below: PermissionLevel = PermissionLevel.LOW

    # 需要确认的最小级别
    require_confirmation_at: PermissionLevel = PermissionLevel.MODERATE

    # 是否启用审计
    enable_audit: bool = True

    # 是否启用沙盒
    enable_sandbox: bool = True

    # 危险命令列表
    dangerous_commands: tuple = (
        "rm -rf",
        "sudo",
        "chmod",
        "chown",
        "mkfs",
        "dd",
        "fdisk",
        "format",
        ">",
        ">>",
        "| rm",
        "curl | bash",
        "wget | bash",
    )

    # 安全路径模式
    allowed_path_patterns: tuple = (
        "*",  # 默认允许所有路径，由沙盒控制
    )

    # 禁止访问的路径模式
    blocked_path_patterns: tuple = (
        "/etc/passwd",
        "/etc/shadow",
        "~/.ssh",
        "~/.gnupg",
        ".env",
        "credentials",
        "secrets",
    )


class SecurityPolicy:
    """
    安全策略

    定义和评估操作的安全级别

    特性：
    - 可配置的权限级别
    - 规则匹配
    - 风险评估
    """

    def __init__(self, config: SecurityConfig | None = None):
        self.config = config or SecurityConfig()

    def assess_risk(
        self,
        tool_name: str,
        args: dict,
        context: dict | None = None,
    ) -> PermissionLevel:
        """
        评估操作风险

        Args:
            tool_name: 工具名称
            args: 工具参数
            context: 上下文信息

        Returns:
            权限级别
        """
        # 检查危险命令
        if tool_name == "bash":
            command = args.get("command", "")
            for dangerous in self.config.dangerous_commands:
                if dangerous in command:
                    return PermissionLevel.DANGEROUS

        # 检查敏感路径
        path = args.get("file_path", "") or args.get("path", "")
        if path:
            for blocked in self.config.blocked_path_patterns:
                if blocked in path:
                    return PermissionLevel.DANGEROUS

        # 根据工具类型评估
        tool_levels = {
            "read_file": PermissionLevel.SAFE,
            "glob": PermissionLevel.SAFE,
            "grep": PermissionLevel.SAFE,
            "write_file": PermissionLevel.MODERATE,
            "edit_file": PermissionLevel.MODERATE,
            "bash": PermissionLevel.HIGH,
            "web_fetch": PermissionLevel.LOW,
        }

        return tool_levels.get(tool_name, self.config.default_level)

    def needs_confirmation(self, level: PermissionLevel) -> bool:
        """
        检查是否需要确认

        Args:
            level: 权限级别

        Returns:
            是否需要确认
        """
        levels = [
            PermissionLevel.SAFE,
            PermissionLevel.LOW,
            PermissionLevel.MODERATE,
            PermissionLevel.HIGH,
            PermissionLevel.DANGEROUS,
        ]
        level_index = levels.index(level)
        threshold_index = levels.index(self.config.require_confirmation_at)
        return level_index >= threshold_index

    def is_safe_to_auto_approve(self, level: PermissionLevel) -> bool:
        """
        检查是否可以自动批准

        Args:
            level: 权限级别

        Returns:
            是否可以自动批准
        """
        levels = [
            PermissionLevel.SAFE,
            PermissionLevel.LOW,
            PermissionLevel.MODERATE,
            PermissionLevel.HIGH,
            PermissionLevel.DANGEROUS,
        ]
        level_index = levels.index(level)
        threshold_index = levels.index(self.config.auto_approve_below)
        return level_index <= threshold_index

    def get_confirmation_message(
        self,
        tool_name: str,
        args: dict,
        level: PermissionLevel,
    ) -> str:
        """
        获取确认消息

        Args:
            tool_name: 工具名称
            args: 工具参数
            level: 权限级别

        Returns:
            确认消息
        """
        level_emoji = {
            PermissionLevel.LOW: "⚡",
            PermissionLevel.MODERATE: "⚠️",
            PermissionLevel.HIGH: "🔴",
            PermissionLevel.DANGEROUS: "🚨",
        }

        emoji = level_emoji.get(level, "❓")

        if tool_name == "bash":
            command = args.get("command", "")
            return f"{emoji} Execute command: `{command}`"

        if tool_name in ("write_file", "edit_file"):
            path = args.get("file_path", "")
            return f"{emoji} Write to file: `{path}`"

        return f"{emoji} Execute tool: `{tool_name}`"
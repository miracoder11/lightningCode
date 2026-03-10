"""
安全规则引擎
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
import re
from typing import Any, Callable


class RuleAction(Enum):
    """规则动作"""
    ALLOW = "allow"        # 允许执行
    DENY = "deny"          # 拒绝执行
    ASK = "ask"            # 询问用户
    LOG = "log"            # 仅记录
    MODIFY = "modify"      # 修改参数后执行


@dataclass
class Rule:
    """
    安全规则

    定义何时触发规则以及如何响应
    """
    name: str
    description: str
    pattern: str                    # 匹配模式（正则）
    action: RuleAction
    priority: int = 100             # 优先级，数字越小越先执行
    enabled: bool = True
    created_at: datetime = field(default_factory=datetime.now)

    # 可选的条件检查函数
    condition: Callable[[dict], bool] | None = None

    # 可选的参数修改函数
    modifier: Callable[[dict], dict] | None = None

    def matches(self, tool_name: str, args: dict) -> bool:
        """
        检查规则是否匹配

        Args:
            tool_name: 工具名称
            args: 工具参数

        Returns:
            是否匹配
        """
        if not self.enabled:
            return False

        # 构建匹配字符串
        match_str = f"{tool_name}:{str(args)}"

        # 正则匹配
        if not re.search(self.pattern, match_str, re.IGNORECASE):
            return False

        # 条件检查
        if self.condition and not self.condition(args):
            return False

        return True


@dataclass
class RuleMatch:
    """规则匹配结果"""
    rule: Rule
    action: RuleAction
    modified_args: dict | None = None
    message: str = ""


class RulesEngine:
    """
    规则引擎

    管理和执行安全规则

    特性：
    - 规则注册和优先级排序
    - 规则匹配和执行
    - 规则导入导出
    """

    def __init__(self):
        self.rules: list[Rule] = []
        self._load_default_rules()

    def _load_default_rules(self):
        """加载默认规则"""
        default_rules = [
            # 文件读取规则
            Rule(
                name="allow_read_source",
                description="Allow reading source code files",
                pattern=r"read_file:.*\.(py|js|ts|java|go|rs|c|cpp|h)$",
                action=RuleAction.ALLOW,
                priority=10,
            ),
            Rule(
                name="block_read_secrets",
                description="Block reading sensitive files",
                pattern=r"read_file:.*(\.env|credentials|secrets|\.pem|\.key)",
                action=RuleAction.DENY,
                priority=5,  # 更高优先级
            ),

            # 文件写入规则
            Rule(
                name="ask_write_config",
                description="Ask before writing config files",
                pattern=r"write_file:.*(config|settings|\.json|\.yaml|\.yml)",
                action=RuleAction.ASK,
                priority=20,
            ),
            Rule(
                name="block_write_system",
                description="Block writing to system directories",
                pattern=r"write_file:.*/(etc|usr|bin|sbin)/",
                action=RuleAction.DENY,
                priority=5,
            ),

            # 命令执行规则
            Rule(
                name="allow_safe_commands",
                description="Allow safe read-only commands",
                pattern=r"bash:(ls|cat|grep|find|git status|git log|git diff)",
                action=RuleAction.ALLOW,
                priority=10,
            ),
            Rule(
                name="ask_install_commands",
                description="Ask before installing packages",
                pattern=r"bash:(npm install|pip install|cargo install|go get)",
                action=RuleAction.ASK,
                priority=20,
            ),
            Rule(
                name="block_destructive_commands",
                description="Block destructive commands",
                pattern=r"bash:.*(rm -rf|sudo rm|mkfs|dd if=|> /dev/)",
                action=RuleAction.DENY,
                priority=5,
            ),
            Rule(
                name="block_network_commands",
                description="Block network commands to sensitive hosts",
                pattern=r"bash:.*(curl|wget).*\s+(localhost|127\.0\.0\.1|192\.168\.|10\.)",
                action=RuleAction.ASK,
                priority=15,
            ),

            # 网络请求规则
            Rule(
                name="allow_local_network",
                description="Allow local network requests",
                pattern=r"web_fetch:.*(localhost|127\.0\.0\.1)",
                action=RuleAction.ALLOW,
                priority=10,
            ),
            Rule(
                name="ask_external_network",
                description="Ask before external network requests",
                pattern=r"web_fetch:.*https?://",
                action=RuleAction.ASK,
                priority=30,
            ),
        ]

        for rule in default_rules:
            self.add_rule(rule)

    def add_rule(self, rule: Rule):
        """
        添加规则

        Args:
            rule: 规则对象
        """
        self.rules.append(rule)
        # 按优先级排序
        self.rules.sort(key=lambda r: r.priority)

    def remove_rule(self, name: str) -> bool:
        """
        移除规则

        Args:
            name: 规则名称

        Returns:
            是否成功移除
        """
        for i, rule in enumerate(self.rules):
            if rule.name == name:
                self.rules.pop(i)
                return True
        return False

    def get_rule(self, name: str) -> Rule | None:
        """
        获取规则

        Args:
            name: 规则名称

        Returns:
            规则对象或 None
        """
        for rule in self.rules:
            if rule.name == name:
                return rule
        return None

    def evaluate(
        self,
        tool_name: str,
        args: dict,
    ) -> RuleMatch | None:
        """
        评估工具调用

        Args:
            tool_name: 工具名称
            args: 工具参数

        Returns:
            匹配结果或 None
        """
        for rule in self.rules:
            if rule.matches(tool_name, args):
                modified_args = None

                # 如果有修改器，应用修改
                if rule.modifier:
                    modified_args = rule.modifier(args.copy())

                return RuleMatch(
                    rule=rule,
                    action=rule.action,
                    modified_args=modified_args,
                    message=f"Matched rule: {rule.name}",
                )

        return None

    def list_rules(self, enabled_only: bool = True) -> list[Rule]:
        """
        列出所有规则

        Args:
            enabled_only: 是否只列出启用的规则

        Returns:
            规则列表
        """
        if enabled_only:
            return [r for r in self.rules if r.enabled]
        return self.rules.copy()

    def enable_rule(self, name: str) -> bool:
        """启用规则"""
        rule = self.get_rule(name)
        if rule:
            rule.enabled = True
            return True
        return False

    def disable_rule(self, name: str) -> bool:
        """禁用规则"""
        rule = self.get_rule(name)
        if rule:
            rule.enabled = False
            return True
        return False

    def export_rules(self) -> list[dict]:
        """导出规则为字典列表"""
        result = []
        for rule in self.rules:
            result.append({
                "name": rule.name,
                "description": rule.description,
                "pattern": rule.pattern,
                "action": rule.action.value,
                "priority": rule.priority,
                "enabled": rule.enabled,
            })
        return result

    def import_rules(self, rules_data: list[dict]):
        """从字典列表导入规则"""
        for data in rules_data:
            rule = Rule(
                name=data["name"],
                description=data["description"],
                pattern=data["pattern"],
                action=RuleAction(data["action"]),
                priority=data.get("priority", 100),
                enabled=data.get("enabled", True),
            )
            self.add_rule(rule)
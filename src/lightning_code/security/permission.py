"""
权限管理器
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Callable
import json

from .policy import PermissionLevel, SecurityPolicy


@dataclass
class PermissionDecision:
    """权限决策"""
    allowed: bool
    level: PermissionLevel
    reason: str
    ask_user: bool = False
    session_remember: bool = False


@dataclass
class SessionPermission:
    """会话级权限缓存"""
    tool_name: str
    args_hash: str
    allowed: bool
    expires_at: datetime


class PermissionManager:
    """
    权限管理器

    处理权限请求和决策

    特性：
    - 交互式确认
    - 会话级权限缓存
    - 批量权限处理
    - 默认行为配置
    """

    def __init__(
        self,
        policy: SecurityPolicy | None = None,
        auto_approve_safe: bool = True,
        session_timeout_minutes: int = 30,
    ):
        self.policy = policy or SecurityPolicy()
        self.auto_approve_safe = auto_approve_safe
        self.session_timeout = timedelta(minutes=session_timeout_minutes)

        # 会话权限缓存
        self._session_permissions: dict[str, SessionPermission] = []

        # 确认回调
        self._confirmation_callback: Callable[[str, PermissionLevel], bool] | None = None

    def set_confirmation_callback(
        self,
        callback: Callable[[str, PermissionLevel], bool],
    ):
        """
        设置确认回调

        Args:
            callback: 确认回调函数，返回 True 表示批准
        """
        self._confirmation_callback = callback

    def check_permission(
        self,
        tool_name: str,
        args: dict,
    ) -> PermissionDecision:
        """
        检查权限

        Args:
            tool_name: 工具名称
            args: 工具参数

        Returns:
            权限决策
        """
        # 1. 评估风险
        level = self.policy.assess_risk(tool_name, args)

        # 2. 检查会话缓存
        args_hash = self._hash_args(args)
        cached = self._check_session_cache(tool_name, args_hash)
        if cached is not None:
            return PermissionDecision(
                allowed=cached,
                level=level,
                reason="Permission cached in session",
                ask_user=False,
            )

        # 3. 自动批准安全操作
        if self.auto_approve_safe and self.policy.is_safe_to_auto_approve(level):
            return PermissionDecision(
                allowed=True,
                level=level,
                reason=f"Auto-approved (level: {level.value})",
                ask_user=False,
            )

        # 4. 需要用户确认
        if self.policy.needs_confirmation(level):
            return PermissionDecision(
                allowed=False,
                level=level,
                reason=f"Requires user confirmation (level: {level.value})",
                ask_user=True,
            )

        # 5. 默认允许
        return PermissionDecision(
            allowed=True,
            level=level,
            reason="Default allow",
            ask_user=False,
        )

    def request_permission(
        self,
        tool_name: str,
        args: dict,
        level: PermissionLevel,
    ) -> bool:
        """
        请求用户权限

        Args:
            tool_name: 工具名称
            args: 工具参数
            level: 权限级别

        Returns:
            是否批准
        """
        if self._confirmation_callback:
            message = self.policy.get_confirmation_message(tool_name, args, level)
            return self._confirmation_callback(message, level)

        # 默认行为：打印并等待输入
        message = self.policy.get_confirmation_message(tool_name, args, level)
        print(f"\n{message}")
        print(f"Level: {level.value}")
        response = input("Proceed? [y/N/a(remember)]: ").lower().strip()

        if response == "a":
            # 记住会话权限
            args_hash = self._hash_args(args)
            self._cache_session_permission(tool_name, args_hash, True)
            return True

        return response == "y"

    def grant_session_permission(
        self,
        tool_name: str,
        args: dict,
    ):
        """
        授予会话级权限

        Args:
            tool_name: 工具名称
            args: 工具参数
        """
        args_hash = self._hash_args(args)
        self._cache_session_permission(tool_name, args_hash, True)

    def revoke_session_permission(
        self,
        tool_name: str,
        args: dict,
    ):
        """
        撤销会话级权限

        Args:
            tool_name: 工具名称
            args: 工具参数
        """
        args_hash = self._hash_args(args)
        # 移除缓存而不是添加拒绝的权限
        self._session_permissions = [
            p for p in self._session_permissions
            if not (p.tool_name == tool_name and p.args_hash == args_hash)
        ]

    def clear_session_permissions(self):
        """清空会话权限缓存"""
        self._session_permissions.clear()

    def _check_session_cache(
        self,
        tool_name: str,
        args_hash: str,
    ) -> bool | None:
        """检查会话缓存"""
        now = datetime.now()
        for perm in self._session_permissions:
            if (perm.tool_name == tool_name and
                perm.args_hash == args_hash and
                perm.expires_at > now):
                return perm.allowed
        return None

    def _cache_session_permission(
        self,
        tool_name: str,
        args_hash: str,
        allowed: bool,
    ):
        """缓存会话权限"""
        now = datetime.now()
        expires_at = now + self.session_timeout

        # 移除旧的
        self._session_permissions = [
            p for p in self._session_permissions
            if not (p.tool_name == tool_name and p.args_hash == args_hash)
        ]

        # 添加新的
        self._session_permissions.append(SessionPermission(
            tool_name=tool_name,
            args_hash=args_hash,
            allowed=allowed,
            expires_at=expires_at,
        ))

    def _hash_args(self, args: dict) -> str:
        """生成参数哈希"""
        # 简化版：使用 JSON 字符串
        return str(hash(json.dumps(args, sort_keys=True)))
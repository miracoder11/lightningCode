"""
审计日志
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any


class AuditEventType(Enum):
    """审计事件类型"""
    TOOL_CALL = "tool_call"           # 工具调用
    PERMISSION_REQUEST = "permission_request"  # 权限请求
    PERMISSION_GRANTED = "permission_granted"  # 权限授予
    PERMISSION_DENIED = "permission_denied"    # 权限拒绝
    RULE_MATCH = "rule_match"         # 规则匹配
    COMMAND_EXECUTED = "command_executed"      # 命令执行
    ERROR = "error"                   # 错误


@dataclass
class AuditEntry:
    """
    审计条目

    记录一次安全相关的事件
    """
    timestamp: datetime
    event_type: AuditEventType
    tool_name: str | None = None
    args: dict = field(default_factory=dict)
    result: str | None = None
    level: str | None = None
    user_response: str | None = None
    details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "timestamp": self.timestamp.isoformat(),
            "event_type": self.event_type.value,
            "tool_name": self.tool_name,
            "args": self.args,
            "result": self.result,
            "level": self.level,
            "user_response": self.user_response,
            "details": self.details,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AuditEntry":
        """从字典创建"""
        return cls(
            timestamp=datetime.fromisoformat(data["timestamp"]),
            event_type=AuditEventType(data["event_type"]),
            tool_name=data.get("tool_name"),
            args=data.get("args", {}),
            result=data.get("result"),
            level=data.get("level"),
            user_response=data.get("user_response"),
            details=data.get("details", {}),
        )


class AuditLogger:
    """
    审计日志器

    记录安全相关事件

    特性：
    - 事件记录
    - 日志持久化
    - 日志查询
    - 日志轮转
    """

    MAX_ENTRIES = 1000
    LOG_FILE = "audit.log"

    def __init__(self, log_dir: str | Path | None = None):
        self.log_dir = Path(log_dir) if log_dir else None
        self.entries: list[AuditEntry] = []
        self._enabled = True

    def enable(self):
        """启用审计"""
        self._enabled = True

    def disable(self):
        """禁用审计"""
        self._enabled = False

    def log(
        self,
        event_type: AuditEventType,
        tool_name: str | None = None,
        args: dict | None = None,
        result: str | None = None,
        level: str | None = None,
        user_response: str | None = None,
        details: dict | None = None,
    ) -> AuditEntry:
        """
        记录事件

        Args:
            event_type: 事件类型
            tool_name: 工具名称
            args: 工具参数
            result: 结果
            level: 权限级别
            user_response: 用户响应
            details: 其他详情

        Returns:
            创建的审计条目
        """
        if not self._enabled:
            return AuditEntry(
                timestamp=datetime.now(),
                event_type=event_type,
            )

        entry = AuditEntry(
            timestamp=datetime.now(),
            event_type=event_type,
            tool_name=tool_name,
            args=args or {},
            result=result,
            level=level,
            user_response=user_response,
            details=details or {},
        )

        self.entries.append(entry)

        # 限制条目数量
        if len(self.entries) > self.MAX_ENTRIES:
            self._rotate()

        return entry

    def log_tool_call(
        self,
        tool_name: str,
        args: dict,
        result: str,
    ) -> AuditEntry:
        """记录工具调用"""
        return self.log(
            event_type=AuditEventType.TOOL_CALL,
            tool_name=tool_name,
            args=args,
            result=result,
        )

    def log_permission_request(
        self,
        tool_name: str,
        args: dict,
        level: str,
    ) -> AuditEntry:
        """记录权限请求"""
        return self.log(
            event_type=AuditEventType.PERMISSION_REQUEST,
            tool_name=tool_name,
            args=args,
            level=level,
        )

    def log_permission_result(
        self,
        tool_name: str,
        args: dict,
        granted: bool,
        user_response: str | None = None,
    ) -> AuditEntry:
        """记录权限结果"""
        event_type = (
            AuditEventType.PERMISSION_GRANTED
            if granted
            else AuditEventType.PERMISSION_DENIED
        )
        return self.log(
            event_type=event_type,
            tool_name=tool_name,
            args=args,
            user_response=user_response,
        )

    def log_command(
        self,
        command: str,
        success: bool,
        output: str | None = None,
    ) -> AuditEntry:
        """记录命令执行"""
        return self.log(
            event_type=AuditEventType.COMMAND_EXECUTED,
            args={"command": command},
            result="success" if success else "failed",
            details={"output_preview": output[:200] if output else None},
        )

    def log_error(
        self,
        error: str,
        context: dict | None = None,
    ) -> AuditEntry:
        """记录错误"""
        return self.log(
            event_type=AuditEventType.ERROR,
            result=error,
            details=context,
        )

    def get_entries(
        self,
        event_type: AuditEventType | None = None,
        tool_name: str | None = None,
        since: datetime | None = None,
        limit: int = 100,
    ) -> list[AuditEntry]:
        """
        获取条目

        Args:
            event_type: 事件类型过滤
            tool_name: 工具名称过滤
            since: 时间过滤
            limit: 最大数量

        Returns:
            审计条目列表
        """
        result = self.entries

        if event_type:
            result = [e for e in result if e.event_type == event_type]

        if tool_name:
            result = [e for e in result if e.tool_name == tool_name]

        if since:
            result = [e for e in result if e.timestamp >= since]

        return result[-limit:]

    def get_recent(self, limit: int = 10) -> list[AuditEntry]:
        """获取最近的条目"""
        return self.entries[-limit:]

    def get_permission_stats(self) -> dict:
        """获取权限统计"""
        granted = sum(
            1 for e in self.entries
            if e.event_type == AuditEventType.PERMISSION_GRANTED
        )
        denied = sum(
            1 for e in self.entries
            if e.event_type == AuditEventType.PERMISSION_DENIED
        )

        return {
            "total_requests": granted + denied,
            "granted": granted,
            "denied": denied,
            "grant_rate": granted / (granted + denied) if (granted + denied) > 0 else 0,
        }

    def save(self) -> bool:
        """保存到文件"""
        if not self.log_dir:
            return False

        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)
            log_file = self.log_dir / self.LOG_FILE

            with open(log_file, "a", encoding="utf-8") as f:
                for entry in self.entries:
                    f.write(json.dumps(entry.to_dict()) + "\n")

            # 清空内存中的条目
            self.entries.clear()
            return True
        except Exception:
            return False

    def load(self) -> bool:
        """从文件加载"""
        if not self.log_dir:
            return False

        log_file = self.log_dir / self.LOG_FILE
        if not log_file.exists():
            return False

        try:
            entries = []
            with open(log_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        entries.append(AuditEntry.from_dict(json.loads(line)))

            self.entries = entries[-self.MAX_ENTRIES:]
            return True
        except Exception:
            return False

    def clear(self):
        """清空日志"""
        self.entries.clear()

    def _rotate(self):
        """日志轮转"""
        # 保留最近的一半
        self.entries = self.entries[-self.MAX_ENTRIES // 2:]
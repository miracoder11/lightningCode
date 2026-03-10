"""
Sub-agent Support - 子 Agent 支持模块

允许主 Agent 创建和管理子 Agent 来处理专门任务
"""

from .manager import (
    SubAgentManager,
    SubAgentConfig,
    SubAgentTask,
    SubAgentResult,
    SubAgentStatus,
)

__all__ = [
    "SubAgentManager",
    "SubAgentConfig",
    "SubAgentTask",
    "SubAgentResult",
    "SubAgentStatus",
]

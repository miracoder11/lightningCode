"""
Agent Teams - 多 Agent 协作团队

支持多个 Agent 以团队形式协作完成任务
"""

from .coordinator import (
    AgentTeam,
    TeamMember,
    TeamRole,
    TeamConfig,
    TeamMessage,
    TeamResult,
)

__all__ = [
    "AgentTeam",
    "TeamMember",
    "TeamRole",
    "TeamConfig",
    "TeamMessage",
    "TeamResult",
]

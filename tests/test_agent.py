"""
Agent 测试 - MVP 版本
"""

import pytest

from lightning_code.agent import Agent, AgentConfig, AgentState
from lightning_code.provider import ClaudeProvider
from lightning_code.tools import ToolRegistry


@pytest.fixture
def mock_provider():
    """Mock provider for testing"""
    class MockProvider:
        def __init__(self):
            self.call_count = 0

        def chat(self, messages, system_prompt, tools=None, max_tokens=4096):
            self.call_count += 1

            # 第一轮返回工具调用
            if self.call_count == 1:
                return {
                    "content": "Let me read that file...",
                    "tool_calls": [
                        {
                            "id": "tool_1",
                            "name": "read_file",
                            "args": {"file_path": "/tmp/test.py"}
                        }
                    ]
                }

            # 第二轮返回最终结果
            return {
                "content": "I've read the file. It contains a simple Python script."
            }

    return MockProvider()


@pytest.fixture
def tools():
    """Tool registry for testing"""
    return ToolRegistry()


@pytest.fixture
def agent(mock_provider, tools):
    """Agent instance for testing"""
    config = AgentConfig(max_iterations=10)
    return Agent(provider=mock_provider, tools=tools, config=config)


def test_agent_initial_state(agent):
    """测试 Agent 初始状态"""
    assert agent.state == AgentState.IDLE
    assert agent.iteration == 0
    assert len(agent.messages) == 0


def test_agent_run_simple(agent):
    """测试简单运行"""
    response = agent.run("Read the file /tmp/test.py")

    assert agent.state == AgentState.COMPLETED
    assert "read the file" in response.lower()


def test_agent_iteration_count(agent):
    """测试迭代计数"""
    agent.run("Read the file")

    # 第一轮：工具调用返回 EXECUTING，iteration 增加到 1
    # 第二轮：返回 COMPLETED，直接返回不增加 iteration
    # 所以最终 iteration = 1
    assert agent.iteration == 1


def test_agent_max_iterations():
    """测试最大迭代限制"""
    class InfiniteProvider:
        def chat(self, **kwargs):
            return {
                "content": "Thinking...",
                "tool_calls": [
                    {"id": "t1", "name": "bash", "args": {"command": "echo hi"}}
                ]
            }

    config = AgentConfig(max_iterations=5)
    tools = ToolRegistry()
    agent = Agent(provider=InfiniteProvider(), tools=tools, config=config)

    response = agent.run("Keep running")

    assert agent.state == AgentState.ERROR
    assert "exceeded" in response.lower()
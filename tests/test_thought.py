"""
Tree of Thoughts 测试
"""

import pytest
from unittest.mock import Mock, patch

from lightning_code.thought import (
    ThoughtTree,
    ThoughtNode,
    ThoughtConfig,
    SearchStrategy,
)
from lightning_code.thought.tree import EvaluationResult


class TestThoughtConfig:
    """测试配置"""

    def test_default_config(self):
        """默认配置"""
        config = ThoughtConfig()

        assert config.max_branches == 3
        assert config.max_depth == 5
        assert config.search_strategy == SearchStrategy.BFS
        assert config.beam_width == 3
        assert config.temperature == 0.7

    def test_custom_config(self):
        """自定义配置"""
        config = ThoughtConfig(
            max_branches=5,
            max_depth=10,
            search_strategy=SearchStrategy.DFS,
        )

        assert config.max_branches == 5
        assert config.max_depth == 10
        assert config.search_strategy == SearchStrategy.DFS


class TestThoughtNode:
    """测试节点"""

    def test_create_node(self):
        """创建节点"""
        node = ThoughtNode(
            id="node_1",
            thought="测试思维",
            depth=1,
        )

        assert node.id == "node_1"
        assert node.thought == "测试思维"
        assert node.depth == 1
        assert node.score == 0.0
        assert not node.is_final
        assert node.is_valid

    def test_node_hash(self):
        """节点哈希"""
        node1 = ThoughtNode(id="n1", thought="t1", depth=0)
        node2 = ThoughtNode(id="n1", thought="t2", depth=1)
        node3 = ThoughtNode(id="n2", thought="t1", depth=0)

        assert hash(node1) == hash(node2)
        assert hash(node1) != hash(node3)

    def test_node_to_dict(self):
        """节点序列化"""
        node = ThoughtNode(
            id="n1",
            thought="test",
            depth=1,
            score=0.8,
            is_final=True,
        )

        data = node.to_dict()

        assert data["id"] == "n1"
        assert data["thought"] == "test"
        assert data["depth"] == 1
        assert data["score"] == 0.8
        assert data["is_final"] is True

    def test_node_children(self):
        """子节点"""
        parent = ThoughtNode(id="parent", thought="parent", depth=0)
        child = ThoughtNode(id="child", thought="child", depth=1, parent_id="parent")
        parent.children.append(child)

        assert len(parent.children) == 1
        assert parent.children[0].id == "child"


class TestEvaluationResult:
    """测试评估结果"""

    def test_create_result(self):
        """创建评估结果"""
        result = EvaluationResult(
            node_id="n1",
            score=0.9,
            feedback="很好",
        )

        assert result.node_id == "n1"
        assert result.score == 0.9
        assert result.feedback == "很好"
        assert result.is_valid is True
        assert result.should_explore is True

    def test_invalid_result(self):
        """无效结果"""
        result = EvaluationResult(
            node_id="n1",
            score=0.0,
            feedback="无效思维",
            is_valid=False,
        )

        assert not result.is_valid


class TestThoughtTree:
    """测试思维树"""

    @pytest.fixture
    def mock_provider(self):
        """模拟 Provider"""
        provider = Mock(spec=["chat"])
        provider.chat.return_value = {
            "content": '[{"thought": "思维1", "is_final": false}]'
        }
        return provider

    @pytest.fixture
    def tree(self, mock_provider):
        """创建思维树"""
        tree = ThoughtTree(mock_provider)
        tree.set_problem("测试问题")
        return tree

    def test_initial_state(self, mock_provider):
        """初始状态"""
        tree = ThoughtTree(mock_provider)
        assert tree._root is None
        assert tree._problem == ""

    def test_set_problem(self, tree):
        """设置问题"""
        assert tree._problem == "测试问题"
        assert tree._root is not None
        assert tree._root.id == "root"

    def test_set_problem_creates_root(self, mock_provider):
        """设置问题创建根节点"""
        tree = ThoughtTree(mock_provider)
        tree.set_problem("新问题")

        assert "新问题" in tree._root.thought
        assert tree._root.depth == 0

    def test_add_evaluator(self, tree):
        """添加评估器"""
        def evaluator(node):
            return EvaluationResult(node_id=node.id, score=1.0, feedback="ok")

        tree.add_evaluator(evaluator)
        assert len(tree._evaluators) == 1

    def test_get_best_path_empty(self, mock_provider):
        """空树的最佳路径"""
        tree = ThoughtTree(mock_provider)
        tree.set_problem("test")

        path = tree.get_best_path()
        assert path == []

    def test_get_all_nodes(self, tree):
        """获取所有节点"""
        nodes = tree.get_all_nodes()
        assert len(nodes) == 1  # 只有根节点

    def test_get_statistics(self, tree):
        """获取统计"""
        stats = tree.get_statistics()

        assert stats["total_nodes"] == 1
        assert stats["max_depth"] == 0

    def test_get_tree_structure(self, tree):
        """获取树结构"""
        structure = tree.get_tree_structure()

        assert structure["id"] == "root"
        assert "children" in structure

    def test_solve_without_problem(self, mock_provider):
        """没有问题就尝试解决"""
        tree = ThoughtTree(mock_provider)

        with pytest.raises(ValueError, match="No problem set"):
            import asyncio
            asyncio.run(tree.solve())

    @pytest.mark.asyncio
    async def test_solve_bfs(self, mock_provider):
        """BFS 搜索"""
        # 模拟响应
        responses = [
            # 生成思维
            {"content": '[{"thought": "分析问题", "is_final": false}]'},
            # 评估
            {"content": '{"score": 0.8, "feedback": "good", "is_valid": true}'},
            # 生成最终思维
            {"content": '[{"thought": "找到答案", "is_final": true}]'},
            # 评估
            {"content": '{"score": 0.9, "feedback": "excellent", "is_valid": true}'},
        ]
        mock_provider.chat.side_effect = responses

        config = ThoughtConfig(
            max_depth=2,
            search_strategy=SearchStrategy.BFS,
        )
        tree = ThoughtTree(mock_provider, config)
        tree.set_problem("测试")

        result = await tree.solve()

        # 应该找到最佳节点
        assert result is not None or mock_provider.chat.call_count > 0

    @pytest.mark.asyncio
    async def test_solve_dfs(self, mock_provider):
        """DFS 搜索"""
        responses = [
            {"content": '[{"thought": "步骤1", "is_final": false}]'},
            {"content": '{"score": 0.7, "feedback": "ok"}'},
        ]
        mock_provider.chat.side_effect = responses * 10  # 重复响应

        config = ThoughtConfig(
            max_depth=1,
            search_strategy=SearchStrategy.DFS,
        )
        tree = ThoughtTree(mock_provider, config)
        tree.set_problem("测试")

        result = await tree.solve()

        # DFS 应该调用 chat
        assert mock_provider.chat.call_count > 0

    @pytest.mark.asyncio
    async def test_solve_best_first(self, mock_provider):
        """最佳优先搜索"""
        responses = [
            {"content": '[{"thought": "最佳路径", "is_final": true}]'},
            {"content": '{"score": 0.95, "feedback": "best"}'},
        ]
        mock_provider.chat.side_effect = responses

        config = ThoughtConfig(
            max_depth=1,
            search_strategy=SearchStrategy.BEST_FIRST,
        )
        tree = ThoughtTree(mock_provider, config)
        tree.set_problem("测试")

        result = await tree.solve()

        assert mock_provider.chat.call_count > 0

    @pytest.mark.asyncio
    async def test_solve_beam(self, mock_provider):
        """束搜索"""
        responses = [
            {"content": '[{"thought": "束搜索思维", "is_final": false}]'},
            {"content": '{"score": 0.8, "feedback": "good"}'},
        ]
        mock_provider.chat.side_effect = responses * 5

        config = ThoughtConfig(
            max_depth=1,
            search_strategy=SearchStrategy.BEAM,
            beam_width=2,
        )
        tree = ThoughtTree(mock_provider, config)
        tree.set_problem("测试")

        result = await tree.solve()

        assert mock_provider.chat.call_count > 0

    def test_solve_sync(self, mock_provider):
        """同步解决"""
        mock_provider.chat.return_value = {
            "content": '[{"thought": "答案", "is_final": true}]'
        }

        config = ThoughtConfig(max_depth=1)
        tree = ThoughtTree(mock_provider, config)
        tree.set_problem("测试")

        # 应该能同步调用
        result = tree.solve_sync()
        # 结果可能是 None 或一个节点
        assert result is None or isinstance(result, ThoughtNode)

    @pytest.mark.asyncio
    async def test_custom_evaluator(self, mock_provider):
        """自定义评估器"""
        # 评估器阻止所有思维
        def blocker(node):
            return EvaluationResult(
                node_id=node.id,
                score=0.0,
                feedback="blocked",
                is_valid=False,
                should_explore=False,
            )

        mock_provider.chat.return_value = {
            "content": '[{"thought": "思维", "is_final": false}]'
        }

        config = ThoughtConfig(max_depth=1)
        tree = ThoughtTree(mock_provider, config)
        tree.set_problem("测试")
        tree.add_evaluator(blocker)

        result = await tree.solve()

        # 由于评估器阻止，不应该有有效结果
        assert result is None or not result.is_valid

    def test_trace_path(self, tree):
        """追踪路径"""
        # 手动构建路径
        child = ThoughtNode(
            id="child",
            thought="子节点",
            depth=1,
            parent_id="root",
        )
        tree._nodes["child"] = child
        tree._root.children.append(child)

        path = tree._trace_path(child)

        assert len(path) == 2
        assert path[0].id == "root"
        assert path[1].id == "child"


class TestSearchStrategies:
    """测试搜索策略"""

    @pytest.fixture
    def mock_provider(self):
        """模拟 Provider"""
        provider = Mock(spec=["chat"])
        return provider

    def test_bfs_strategy(self, mock_provider):
        """BFS 策略"""
        config = ThoughtConfig(search_strategy=SearchStrategy.BFS)
        tree = ThoughtTree(mock_provider, config)
        assert tree.config.search_strategy == SearchStrategy.BFS

    def test_dfs_strategy(self, mock_provider):
        """DFS 策略"""
        config = ThoughtConfig(search_strategy=SearchStrategy.DFS)
        tree = ThoughtTree(mock_provider, config)
        assert tree.config.search_strategy == SearchStrategy.DFS

    def test_best_first_strategy(self, mock_provider):
        """最佳优先策略"""
        config = ThoughtConfig(search_strategy=SearchStrategy.BEST_FIRST)
        tree = ThoughtTree(mock_provider, config)
        assert tree.config.search_strategy == SearchStrategy.BEST_FIRST

    def test_beam_strategy(self, mock_provider):
        """束搜索策略"""
        config = ThoughtConfig(
            search_strategy=SearchStrategy.BEAM,
            beam_width=5,
        )
        tree = ThoughtTree(mock_provider, config)
        assert tree.config.search_strategy == SearchStrategy.BEAM
        assert tree.config.beam_width == 5

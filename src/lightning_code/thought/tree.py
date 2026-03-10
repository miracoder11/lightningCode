"""
Tree of Thoughts (ToT) - 思维树推理

基于论文 "Tree of Thoughts: Deliberate Problem Solving with Large Language Models"
实现多路径探索和回溯推理
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable
from uuid import uuid4

from ..provider import ClaudeProvider


class SearchStrategy(Enum):
    """搜索策略"""
    BFS = "bfs"  # 广度优先搜索
    DFS = "dfs"  # 深度优先搜索
    BEST_FIRST = "best_first"  # 最佳优先搜索
    BEAM = "beam"  # 束搜索


@dataclass
class ThoughtConfig:
    """ToT 配置"""
    # 分支配置
    max_branches: int = 3  # 每个节点的最大分支数
    max_depth: int = 5  # 最大深度

    # 搜索配置
    search_strategy: SearchStrategy = SearchStrategy.BFS
    beam_width: int = 3  # 束搜索宽度

    # 评估配置
    evaluation_steps: int = 3  # 评估步骤数
    min_score: float = 0.5  # 最低分数阈值

    # 生成配置
    temperature: float = 0.7  # 生成温度
    max_tokens: int = 500  # 最大 token 数


@dataclass
class ThoughtNode:
    """思维节点"""
    id: str
    thought: str  # 思维内容
    depth: int = 0
    score: float = 0.0  # 评估分数 (0-1)
    is_final: bool = False  # 是否是最终答案
    is_valid: bool = True  # 是否有效
    parent_id: str | None = None
    children: list["ThoughtNode"] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __hash__(self):
        return hash(self.id)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "thought": self.thought,
            "depth": self.depth,
            "score": self.score,
            "is_final": self.is_final,
            "is_valid": self.is_valid,
            "parent_id": self.parent_id,
            "children": [c.to_dict() for c in self.children],
        }


@dataclass
class EvaluationResult:
    """评估结果"""
    node_id: str
    score: float
    feedback: str
    is_valid: bool = True
    should_explore: bool = True


class ThoughtTree:
    """
    思维树 (Tree of Thoughts)

    实现 ToT 推理策略：
    1. 思维分解 - 将问题分解为多个思维步骤
    2. 思维生成 - 为每个步骤生成多个候选思维
    3. 思维评估 - 评估每个候选思维的质量
    4. 搜索策略 - 使用搜索策略探索思维树
    5. 回溯 - 从死路回溯到更好的路径

    使用示例：
        tree = ThoughtTree(provider)

        # 添加初始问题
        tree.set_problem("如何优化这个算法？")

        # 运行推理
        result = await tree.solve()

        # 获取最佳路径
        path = tree.get_best_path()
    """

    def __init__(
        self,
        provider: ClaudeProvider,
        config: ThoughtConfig | None = None,
    ):
        self.provider = provider
        self.config = config or ThoughtConfig()

        # 树结构
        self._root: ThoughtNode | None = None
        self._nodes: dict[str, ThoughtNode] = {}

        # 问题
        self._problem: str = ""

        # 评估器
        self._evaluators: list[Callable] = []

        # 最佳路径缓存
        self._best_path: list[ThoughtNode] | None = None

    def set_problem(self, problem: str) -> None:
        """设置问题"""
        self._problem = problem
        self._root = ThoughtNode(
            id="root",
            thought=f"问题: {problem}",
            depth=0,
        )
        self._nodes = {"root": self._root}
        self._best_path = None

    def add_evaluator(self, evaluator: Callable) -> None:
        """添加评估器"""
        self._evaluators.append(evaluator)

    async def solve(self) -> ThoughtNode | None:
        """
        运行 ToT 推理

        Returns:
            最佳解决方案节点
        """
        if not self._root:
            raise ValueError("No problem set. Call set_problem() first.")

        # 根据搜索策略选择方法
        if self.config.search_strategy == SearchStrategy.BFS:
            return await self._bfs_search()
        elif self.config.search_strategy == SearchStrategy.DFS:
            return await self._dfs_search()
        elif self.config.search_strategy == SearchStrategy.BEST_FIRST:
            return await self._best_first_search()
        elif self.config.search_strategy == SearchStrategy.BEAM:
            return await self._beam_search()

        return None

    def solve_sync(self) -> ThoughtNode | None:
        """同步运行 ToT 推理"""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, self.solve())
                return future.result()
        else:
            return asyncio.run(self.solve())

    async def _bfs_search(self) -> ThoughtNode | None:
        """广度优先搜索"""
        from collections import deque

        queue = deque([self._root])
        best_node = None
        best_score = 0

        while queue:
            node = queue.popleft()

            # 检查深度限制
            if node.depth >= self.config.max_depth:
                continue

            # 生成子节点
            children = await self._generate_thoughts(node)
            node.children = children

            for child in children:
                # 评估子节点
                eval_result = await self._evaluate_thought(child)

                if not eval_result.is_valid:
                    child.is_valid = False
                    continue

                child.score = eval_result.score
                self._nodes[child.id] = child

                # 检查是否是最终答案
                if child.is_final and child.score > best_score:
                    best_node = child
                    best_score = child.score

                # 加入队列继续探索
                if eval_result.should_explore:
                    queue.append(child)

        self._best_path = self._trace_path(best_node) if best_node else None
        return best_node

    async def _dfs_search(self) -> ThoughtNode | None:
        """深度优先搜索"""
        best_node = None
        best_score = 0

        async def dfs(node: ThoughtNode) -> None:
            nonlocal best_node, best_score

            if node.depth >= self.config.max_depth:
                return

            children = await self._generate_thoughts(node)
            node.children = children

            # 按分数排序
            scored_children = []
            for child in children:
                eval_result = await self._evaluate_thought(child)
                child.score = eval_result.score
                child.is_valid = eval_result.is_valid

                if eval_result.is_valid:
                    scored_children.append((child.score, child))
                    self._nodes[child.id] = child

                    if child.is_final and child.score > best_score:
                        best_node = child
                        best_score = child.score

            # 按分数降序排序并递归
            scored_children.sort(key=lambda x: -x[0])
            for _, child in scored_children:
                await dfs(child)

        await dfs(self._root)
        self._best_path = self._trace_path(best_node) if best_node else None
        return best_node

    async def _best_first_search(self) -> ThoughtNode | None:
        """最佳优先搜索"""
        import heapq

        # 优先队列：(负分数, 节点)
        heap = [(0, self._root)]
        best_node = None
        best_score = 0

        while heap:
            _, node = heapq.heappop(heap)

            if node.depth >= self.config.max_depth:
                continue

            children = await self._generate_thoughts(node)
            node.children = children

            for child in children:
                eval_result = await self._evaluate_thought(child)

                if not eval_result.is_valid:
                    continue

                child.score = eval_result.score
                self._nodes[child.id] = child

                if child.is_final and child.score > best_score:
                    best_node = child
                    best_score = child.score

                if eval_result.should_explore:
                    heapq.heappush(heap, (-child.score, child))

        self._best_path = self._trace_path(best_node) if best_node else None
        return best_node

    async def _beam_search(self) -> ThoughtNode | None:
        """束搜索"""
        current_beam = [self._root]
        best_node = None
        best_score = 0

        for depth in range(self.config.max_depth):
            if not current_beam:
                break

            next_beam = []

            for node in current_beam:
                children = await self._generate_thoughts(node)
                node.children = children

                for child in children:
                    eval_result = await self._evaluate_thought(child)

                    if eval_result.is_valid:
                        child.score = eval_result.score
                        self._nodes[child.id] = child
                        next_beam.append(child)

                        if child.is_final and child.score > best_score:
                            best_node = child
                            best_score = child.score

            # 保留 top-k
            next_beam.sort(key=lambda x: -x.score)
            current_beam = next_beam[:self.config.beam_width]

        self._best_path = self._trace_path(best_node) if best_node else None
        return best_node

    async def _generate_thoughts(self, node: ThoughtNode) -> list[ThoughtNode]:
        """生成子思维"""
        prompt = self._build_generation_prompt(node)

        try:
            response = await asyncio.to_thread(
                self.provider.chat,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
            )

            content = response.get("content", "")
            return self._parse_thoughts(content, node)

        except Exception:
            return []

    def _build_generation_prompt(self, node: ThoughtNode) -> str:
        """构建生成提示"""
        path = self._trace_path(node)

        context = "\n".join([
            f"步骤 {i+1}: {n.thought}"
            for i, n in enumerate(path)
        ])

        return f"""你正在使用思维树方法解决问题。

原始问题: {self._problem}

已完成的推理步骤:
{context}

请生成 {self.config.max_branches} 个可能的下一步思维。
每个思维应该是解决问题的关键步骤。

输出格式（JSON 数组）:
[
  {{"thought": "下一步思维内容", "is_final": false}},
  {{"thought": "另一个思维", "is_final": false}},
  {{"thought": "最终答案（如果是）", "is_final": true}}
]
"""

    def _parse_thoughts(self, content: str, parent: ThoughtNode) -> list[ThoughtNode]:
        """解析生成的思维"""
        import json
        import re

        nodes = []

        # 尝试提取 JSON
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            try:
                thoughts = json.loads(json_match.group())
                for t in thoughts[:self.config.max_branches]:
                    node = ThoughtNode(
                        id=str(uuid4()),
                        thought=t.get("thought", ""),
                        depth=parent.depth + 1,
                        is_final=t.get("is_final", False),
                        parent_id=parent.id,
                    )
                    nodes.append(node)
            except json.JSONDecodeError:
                pass

        # 如果解析失败，按行分割
        if not nodes:
            lines = [l.strip() for l in content.split("\n") if l.strip()]
            for line in lines[:self.config.max_branches]:
                # 移除列表标记
                line = re.sub(r'^\d+\.?\s*', '', line)
                line = re.sub(r'^[-*]\s*', '', line)

                if line:
                    node = ThoughtNode(
                        id=str(uuid4()),
                        thought=line,
                        depth=parent.depth + 1,
                        parent_id=parent.id,
                    )
                    nodes.append(node)

        return nodes

    async def _evaluate_thought(self, node: ThoughtNode) -> EvaluationResult:
        """评估思维"""
        # 运行自定义评估器
        for evaluator in self._evaluators:
            try:
                result = evaluator(node)
                if result and not result.is_valid:
                    return result
            except Exception:
                pass

        # LLM 评估
        prompt = self._build_evaluation_prompt(node)

        try:
            response = await asyncio.to_thread(
                self.provider.chat,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.3,
            )

            return self._parse_evaluation(response.get("content", ""), node.id)

        except Exception:
            return EvaluationResult(
                node_id=node.id,
                score=0.0,
                feedback="Evaluation failed",
                is_valid=False,
                should_explore=False,
            )

    def _build_evaluation_prompt(self, node: ThoughtNode) -> str:
        """构建评估提示"""
        return f"""评估以下思维步骤的质量。

问题: {self._problem}

当前思维: {node.thought}

请评估这个思维步骤:
1. 是否与问题相关？
2. 是否是有效的推理步骤？
3. 是否可能导向正确的解决方案？

输出格式（JSON）:
{{
  "score": 0.8,
  "feedback": "评估反馈",
  "is_valid": true,
  "should_explore": true
}}

分数范围 0-1，其中 1 表示非常好。
"""

    def _parse_evaluation(self, content: str, node_id: str) -> EvaluationResult:
        """解析评估结果"""
        import json
        import re

        # 尝试提取 JSON
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group())
                return EvaluationResult(
                    node_id=node_id,
                    score=float(data.get("score", 0.5)),
                    feedback=data.get("feedback", ""),
                    is_valid=data.get("is_valid", True),
                    should_explore=data.get("should_explore", True),
                )
            except (json.JSONDecodeError, ValueError):
                pass

        # 默认返回
        return EvaluationResult(
            node_id=node_id,
            score=0.5,
            feedback="Could not parse evaluation",
            is_valid=True,
            should_explore=True,
        )

    def _trace_path(self, node: ThoughtNode | None) -> list[ThoughtNode]:
        """追踪从根到节点的路径"""
        if not node:
            return []

        path = []
        current = node

        while current:
            path.append(current)
            if current.parent_id:
                current = self._nodes.get(current.parent_id)
            else:
                break

        return list(reversed(path))

    def get_best_path(self) -> list[ThoughtNode]:
        """获取最佳路径"""
        if self._best_path:
            return self._best_path
        return []

    def get_tree_structure(self) -> dict:
        """获取树结构"""
        if not self._root:
            return {}

        return self._root.to_dict()

    def get_all_nodes(self) -> list[ThoughtNode]:
        """获取所有节点"""
        return list(self._nodes.values())

    def get_statistics(self) -> dict:
        """获取统计信息"""
        nodes = list(self._nodes.values())

        return {
            "total_nodes": len(nodes),
            "max_depth": max((n.depth for n in nodes), default=0),
            "avg_score": sum(n.score for n in nodes) / len(nodes) if nodes else 0,
            "final_nodes": sum(1 for n in nodes if n.is_final),
            "valid_nodes": sum(1 for n in nodes if n.is_valid),
        }

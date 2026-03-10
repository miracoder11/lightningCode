"""
SemanticMemory 测试
"""

import pytest

from lightning_code.memory.semantic import Knowledge, KnowledgeType, SemanticMemory


@pytest.fixture
def semantic_memory():
    """创建语义记忆实例"""
    return SemanticMemory()


def test_initial_state(semantic_memory):
    """测试初始状态"""
    assert len(semantic_memory.knowledge) == 0


def test_add_knowledge(semantic_memory):
    """测试添加知识"""
    knowledge = semantic_memory.add_knowledge(
        type=KnowledgeType.PATTERN,
        key="error_handling",
        value="Always use try-except for file operations",
    )

    assert len(semantic_memory.knowledge) == 1
    assert knowledge.type == KnowledgeType.PATTERN
    assert knowledge.key == "error_handling"


def test_find_knowledge(semantic_memory):
    """测试查找知识"""
    semantic_memory.add_knowledge(
        type=KnowledgeType.PATTERN,
        key="naming_convention",
        value="Use snake_case for functions",
    )

    found = semantic_memory.find_knowledge("naming_convention")
    assert found is not None
    assert found.value == "Use snake_case for functions"

    not_found = semantic_memory.find_knowledge("nonexistent")
    assert not_found is None


def test_search(semantic_memory):
    """测试搜索"""
    semantic_memory.add_knowledge(
        type=KnowledgeType.PATTERN,
        key="error_handling",
        value="Use try-except for file operations",
    )
    semantic_memory.add_knowledge(
        type=KnowledgeType.PREFERENCE,
        key="testing",
        value="Write unit tests for all functions",
    )
    semantic_memory.add_knowledge(
        type=KnowledgeType.CONVENTION,
        key="documentation",
        value="Document all public functions",
    )

    results = semantic_memory.search("file")
    # 由于置信度加成，所有条目都会有分数
    # 但包含 "file" 的条目应该排在前面
    assert len(results) >= 1
    # 第一个结果应该是包含 "file" 的
    assert "file" in results[0].value.lower()


def test_get_by_type(semantic_memory):
    """测试按类型获取"""
    semantic_memory.add_knowledge(type=KnowledgeType.PATTERN, key="p1", value="v1")
    semantic_memory.add_knowledge(type=KnowledgeType.PREFERENCE, key="pr1", value="v2")
    semantic_memory.add_knowledge(type=KnowledgeType.PATTERN, key="p2", value="v3")

    patterns = semantic_memory.get_by_type(KnowledgeType.PATTERN)
    assert len(patterns) == 2

    preferences = semantic_memory.get_by_type(KnowledgeType.PREFERENCE)
    assert len(preferences) == 1


def test_get_patterns(semantic_memory):
    """测试获取代码模式"""
    semantic_memory.add_knowledge(type=KnowledgeType.PATTERN, key="p1", value="v1")
    semantic_memory.add_knowledge(type=KnowledgeType.PREFERENCE, key="pr1", value="v2")

    patterns = semantic_memory.get_patterns()
    assert len(patterns) == 1


def test_get_preferences(semantic_memory):
    """测试获取用户偏好"""
    semantic_memory.add_knowledge(type=KnowledgeType.PREFERENCE, key="pref1", value="v1")
    semantic_memory.add_knowledge(type=KnowledgeType.PATTERN, key="p1", value="v2")

    prefs = semantic_memory.get_preferences()
    assert len(prefs) == 1


def test_get_error_solutions(semantic_memory):
    """测试获取错误解决方案"""
    semantic_memory.add_knowledge(
        type=KnowledgeType.ERROR_SOLUTION,
        key="FileNotFoundError",
        value="Check if file exists before reading",
    )
    semantic_memory.add_knowledge(type=KnowledgeType.PATTERN, key="p1", value="v1")

    solutions = semantic_memory.get_error_solutions()
    assert len(solutions) == 1


def test_mark_used(semantic_memory):
    """测试标记使用"""
    knowledge = semantic_memory.add_knowledge(
        type=KnowledgeType.PATTERN,
        key="test",
        value="value",
    )

    initial_count = knowledge.use_count
    semantic_memory.mark_used(knowledge.id)

    assert knowledge.use_count == initial_count + 1


def test_update_existing_knowledge(semantic_memory):
    """测试更新已存在的知识"""
    # 第一次添加
    k1 = semantic_memory.add_knowledge(
        type=KnowledgeType.PATTERN,
        key="test_key",
        value="test_value",
        confidence=0.5,
    )

    # 再次添加相同 key
    k2 = semantic_memory.add_knowledge(
        type=KnowledgeType.PATTERN,
        key="test_key",
        value="test_value",
    )

    # 应该是同一个对象，置信度增加
    assert k1 is k2
    assert k1.confidence > 0.5
    assert len(semantic_memory.knowledge) == 1


def test_get_context_string(semantic_memory):
    """测试获取上下文字符串"""
    semantic_memory.add_knowledge(
        type=KnowledgeType.PATTERN,
        key="pattern1",
        value="Use list comprehension",
    )
    semantic_memory.add_knowledge(
        type=KnowledgeType.PREFERENCE,
        key="pref1",
        value="Use type hints",
    )

    context = semantic_memory.get_context_string()

    assert "pattern" in context.lower()
    assert "preference" in context.lower()


def test_knowledge_serialization():
    """测试知识序列化"""
    knowledge = Knowledge(
        id="know_001",
        type=KnowledgeType.PATTERN,
        key="test_key",
        value="test_value",
        confidence=0.8,
    )

    data = knowledge.to_dict()
    assert data["type"] == "pattern"
    assert data["key"] == "test_key"

    # 反序列化
    k2 = Knowledge.from_dict(data)
    assert k2.id == knowledge.id
    assert k2.type == knowledge.type


def test_semantic_memory_serialization(semantic_memory):
    """测试语义记忆序列化"""
    semantic_memory.add_knowledge(
        type=KnowledgeType.PATTERN,
        key="p1",
        value="v1",
    )

    data = semantic_memory.to_dict()
    assert "knowledge" in data

    # 反序列化
    memory2 = SemanticMemory.from_dict(data)
    assert len(memory2.knowledge) == 1
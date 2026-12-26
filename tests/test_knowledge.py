"""课程资料与本地检索质量检查。"""

from collections import Counter

import pytest

from app.config import TEST_DIR
from app.rag.excerpt import relevant_text
from app.rag.knowledge_base import KnowledgeBase
from app.rag.vector_store import VectorStore


def test_load_is_repeatable():
    kb = KnowledgeBase()
    assert kb.load_from_directory() == 89
    first = kb.get_all()
    assert kb.load_from_directory() == len(first)
    assert kb.get_all() == first
    assert Counter(p.filename for p in kb.passages) == {
        "faq.txt": 9,
        "产品售后服务手册.pdf": 1,
        "产品手册.txt": 13,
        "会员权益.txt": 6,
        "智核公司简介.docx": 60,
    }


def test_pdf_citation():
    kb = KnowledgeBase()
    kb.load_from_directory()
    page = next(p for p in kb.passages if p.filename.endswith(".pdf"))
    quote = relevant_text(
        page.text, "延保期间摔坏了能免费修吗？", "延保期内不包括人为损坏。"
    )
    assert quote.startswith("七、延保服务") and "人为损坏" in quote
    assert "退货申请审核" not in quote
    assert relevant_text("短问答", "问题", "答复") == "短问答"


def test_history():
    from app.core.conversation import ConversationManager

    manager = ConversationManager(max_history=3)
    for i in range(5):
        manager.add_turn("a", f"Q{i}", f"A{i}")
    manager.add_turn("b", "单独问题", "单独回答")
    assert [m.content for m in manager.get_history("a")] == [
        "Q2",
        "A2",
        "Q3",
        "A3",
        "Q4",
        "A4",
    ]
    manager.reset("a")
    assert manager.get_history("a") == []
    assert manager.get_history("b")[0].content == "单独问题"


def test_vector_store_optional_metadata():
    vs = VectorStore("pytest_minimal", TEST_DIR)
    vs.clear()
    assert vs.search("怎么退货？") == []
    with pytest.raises(ValueError):
        vs.add_documents(["甲", "乙"], metadatas=[{"source": "faq"}])
    with pytest.raises(ValueError):
        vs.add_documents(["甲", "乙"], ids=["copy", "copy"])
    vs.add_documents(["退货政策：7天内可无理由退货。"])
    rows = vs.search("怎么退货？", 5)
    assert len(rows) == 1 and rows[0]["metadata"] == {}
    assert vs.search("    ", 2) == []
    assert vs.search("怎么退货？", 0) == []

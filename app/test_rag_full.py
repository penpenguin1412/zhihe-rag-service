"""练习 2。全量写入知识库，观察 VectorStore.search() 实际返回的字段。"""

import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import TEST_DIR
from app.rag.knowledge_base import KnowledgeBase
from app.rag.vector_store import VectorStore


def main():
    kb = KnowledgeBase()
    kb.load_from_directory()
    vs = VectorStore("practice_metadata", TEST_DIR)
    vs.clear()
    vs.add_documents(kb.get_all(), ids=[f"doc_{i:03}" for i in range(1, kb.size() + 1)])
    assert vs.count() == kb.size()
    print(
        f"集合 = {vs.collection.name}    加载 {kb.size()} 条    count() = {vs.count()}"
    )
    print('调用 vs.search("怎么退货？", 2)')
    rows = vs.search("怎么退货？", 2)
    assert len(rows) == 2
    for rank, row in enumerate(rows, 1):
        excerpt = " ".join(row["text"].split())
        print(f"\n[{rank}]  id = {row['id']}    distance = {row['distance']:.4f}")
        print(f"     text = {excerpt[:38]}{'…' if len(excerpt) > 38 else ''}")
        print(f"     字段 = {', '.join(row.keys())}")
        print(f"     metadata = {row.get('metadata', '未返回')}")
    assert all(set(row) == {"id", "text", "distance"} for row in rows)
    print("\n基线  两条结果均只有 text、distance 和 id")


if __name__ == "__main__":
    main()

"""同步正式集合，用稳定 ID 复用没有变化的向量。课堂练习另外使用独立的测试库。"""

from collections import Counter
from hashlib import sha256

from app.rag.knowledge_base import KnowledgeBase, Passage
from app.rag.vector_store import VectorStore


def document_id(p: Passage) -> str:
    value = f"{p.filename}\n{p.position}\n{p.text}"
    return "kb_" + sha256(value.encode("utf-8")).hexdigest()[:24]


def synchronize(vs: VectorStore) -> dict:
    kb = KnowledgeBase()
    kb.load_from_directory()
    rows = {document_id(p): p for p in kb.passages}
    current = set(vs.collection.get(include=[])["ids"])
    added = [key for key in rows if key not in current]
    if added:
        vs.add_documents(
            [rows[k].text for k in added],
            metadatas=[rows[k].metadata for k in added],
            ids=added,
        )
    stale = [key for key in current if key.startswith("kb_") and key not in rows]
    if stale:
        vs.collection.delete(ids=stale)
    if vs.count() != len(rows):
        raise RuntimeError("集合数量和知识库不一致，请核对 knowledge 集合中的记录。")
    return {
        "count": vs.count(),
        "added": len(added),
        "removed": len(stale),
        "files": dict(Counter(p.filename for p in kb.passages)),
    }


if __name__ == "__main__":
    info = synchronize(VectorStore())
    for file, n in info["files"].items():
        print(f"{file}  {n} 条")
    print(
        f"knowledge 共 {info['count']} 条，新增 {info['added']} 条，移除过期记录 {info['removed']} 条。"
    )

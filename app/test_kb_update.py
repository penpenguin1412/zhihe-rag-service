"""练习 3。对比一份 7 条 FAQ 的知识库和新增两条以后的知识库。"""

import argparse
import shutil
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import KNOWLEDGE_DIR, TEST_DIR
from app.rag.knowledge_base import KnowledgeBase
from app.rag.vector_store import VectorStore

NEW_QUESTIONS = ("退货审核通过后多久要寄回商品？", "购买后还能办理延保吗？")
OLD_QUESTION = "如何申请发票？"


def original_directory() -> Path:
    """在已更新的工作区也能重跑基线，保留正式目录里的新增问答。"""
    source = KNOWLEDGE_DIR / "faq.txt"
    rows = source.read_text(encoding="utf-8").splitlines()
    original = [s for s in rows if not s.startswith(NEW_QUESTIONS)]
    if original == rows:
        return KNOWLEDGE_DIR
    baseline = TEST_DIR / "baseline" / "knowledge_base"
    baseline.mkdir(parents=True, exist_ok=True)
    for file in KNOWLEDGE_DIR.iterdir():
        if file.is_file() and file != source:
            shutil.copyfile(file, baseline / file.name)
    (baseline / source.name).write_text("\n".join(original) + "\n", encoding="utf-8")
    return baseline


def update(vs: VectorStore, stage: str):
    after = stage == "after"
    directory = KNOWLEDGE_DIR if after else original_directory()
    previous = vs.count()
    if after:
        assert previous == 87, "请先执行 --step before，建立修改前的 87 条数据"
    kb = KnowledgeBase(directory)
    print(f"集合 = {vs.collection.name}    数据源 = knowledge_base/faq.txt")
    if after:
        print(f"同步前  count() = {previous}")
    vs.clear()
    kb.load_from_directory()
    vs.add_documents(kb.get_all(), metadatas=kb.metadatas())
    faq = [p.text for p in kb.passages if p.filename == "faq.txt"]
    print("vs.clear()  ->  kb.load_from_directory()  ->  vs.add_documents()")
    print(
        f"FAQ 共 {len(faq)} 条    其他资料共 {kb.size() - len(faq)} 条    count() = {vs.count()}"
    )
    assert vs.count() == kb.size() == (89 if after else 87)
    if after:
        print(
            f"同步结果  {previous} -> {vs.count()}    新增 {vs.count() - previous} 条"
        )
    for question in (*NEW_QUESTIONS, OLD_QUESTION):
        hits = vs.search(question, 2)
        first = hits[0]
        meta = first["metadata"]
        exact = first["text"].startswith(question)
        print(f"\n查询  {question}")
        print(
            f"Top 1  {meta['file']} 第 {meta['position']} {meta['unit']}    distance = {first['distance']:.4f}"
        )
        if question == OLD_QUESTION or after:
            assert exact and meta["file"] == "faq.txt"
            print("命中  " + first["text"][len(question) :])
        else:
            assert not any(text.startswith(question) for text in faq)
            print("原 FAQ 中尚无此问答")
    if after:
        print("\nPASS  两条新问答均排在首位，原发票问答仍可检索")
    else:
        print("\nPASS  已建立更新前的知识库，原发票问答检索正常")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--step", choices=["all", "before", "after"], default="all")
    step = parser.parse_args().step
    vs = VectorStore("practice_update", TEST_DIR)
    for action in ["before", "after"] if step == "all" else [step]:
        update(vs, action)


if __name__ == "__main__":
    main()

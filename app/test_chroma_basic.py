"""练习 1。主进程依次启动独立的 Python 进程，真正重开数据库验证持久化。"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import EMBEDDING_MODEL, TEST_DIR

DOCS = {
    "return": "退货政策：7天内可无理由退货。",
    "exchange": "换货政策：15天内可换货。",
    "shipping": "发货时间：24小时内发货。",
}
QUERY = "怎么退货？"


def run_step(step: str) -> None:
    from app.rag.vector_store import VectorStore

    vs = VectorStore("practice_kb", TEST_DIR)
    print(
        f"进程 PID = {os.getpid()}    集合 = {vs.collection.name}    路径 = ./{TEST_DIR.name}"
    )
    print(f"向量模型 = {EMBEDDING_MODEL}")
    if step == "before":
        print(f"打开集合  count() = {vs.count()}")
        vs.clear()
        assert vs.count() == 0
        print(f"清空集合  count() = {vs.count()}")
        vs.add_documents(list(DOCS.values()), ids=list(DOCS))
        print(f"写入文档  count() = {vs.count()}")
        assert vs.count() == 3
        for key, doc in DOCS.items():
            print(f"  {key:<10} {doc}")
        hits = vs.search(QUERY, 2)
        print(f"\n检索「{QUERY}」    top_k = 2    返回 {len(hits)} 条")
        for i, row in enumerate(hits, 1):
            print(f"  [{i}]  distance = {row['distance']:.4f}    {row['text']}")
        assert len(hits) == 2 and hits[0]["id"] == "return"
        print("PASS  首条命中退货政策")
    elif step == "delete":
        before = vs.count()
        assert before == 3, "请先运行 --step before"
        print(f"删除前    count() = {before}")
        print("删除记录  id = exchange")
        vs.collection.delete(ids=["exchange"])
        print(f"删除后    count() = {vs.count()}")
        assert vs.count() == 2
    else:
        records = vs.collection.get(include=["documents"])
        remaining = dict(zip(records["ids"], records["documents"]))
        print(f"重新打开  count() = {vs.count()}")
        for key, doc in sorted(remaining.items()):
            print(f"  {key:<10} {doc}")
        assert remaining == {k: DOCS[k] for k in ("return", "shipping")}
        assert vs.search(QUERY, 2)[0]["id"] == "return"
        print("PASS  删除后仅余 2 条，重启进程后内容与检索结果一致")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--step", choices=["all", "before", "after", "delete", "verify"], default="all"
    )
    step = parser.parse_args().step
    if step in ("all", "after"):
        steps = (
            ["before", "delete", "verify"] if step == "all" else ["delete", "verify"]
        )
        for action in steps:
            print(f"\n--- {action} ---", flush=True)
            subprocess.run(
                [sys.executable, "-u", __file__, "--step", action], check=True
            )
    else:
        run_step(step)


if __name__ == "__main__":
    main()

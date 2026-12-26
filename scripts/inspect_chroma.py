"""通过 SQLite 的只读连接查看 Chroma 原始元数据，按向量 ID 和字段排序。"""
import sqlite3
from contextlib import closing
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "app" / "chroma_db" / "chroma.sqlite3"


def main() -> None:
    if not DB.is_file():
        raise SystemExit("请先在项目根目录运行 python -m app.sync_kb")
    with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)) as conn:
        print("数据库  app/chroma_db/chroma.sqlite3")
        for name, dimension in conn.execute("SELECT name, dimension FROM collections"):
            print(f"集合  {name}    维度  {dimension}")
        for table in ("embeddings", "embedding_metadata"):
            count = conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            print(f"{table:<22} {count} 行")
        sql = """
            SELECT id, key, COALESCE(string_value, int_value, float_value, bool_value)
            FROM embedding_metadata
            WHERE id IN (
                SELECT id FROM embedding_metadata
                WHERE key='file' AND string_value='faq.txt'
                INTERSECT
                SELECT id FROM embedding_metadata
                WHERE key='position' AND int_value IN (8, 9)
            )
            ORDER BY id, key
        """
        print(f"\n{'id':>4}  {'key':<18} value")
        for doc_id, key, value in conn.execute(sql):
            print(f"{doc_id:>4}  {key:<18} {value}")


if __name__ == "__main__":
    main()

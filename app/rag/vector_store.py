"""Chroma 持久化集合。应用库和课堂练习可以使用不同的目录和集合。"""

from pathlib import Path
from uuid import uuid4

import chromadb
from chromadb.config import Settings

from app.config import COLLECTION, DB_DIR
from app.rag.embeddings import bge_embedding


class VectorStore:
    def __init__(self, collection_name: str = COLLECTION, path: str | Path = DB_DIR):
        self.path = Path(path).resolve()
        self.client = chromadb.PersistentClient(
            path=str(self.path), settings=Settings(anonymized_telemetry=False)
        )
        self.bge_embedding = bge_embedding()
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            embedding_function=self.bge_embedding,
            configuration={"hnsw": {"space": "cosine"}},
        )

    def count(self) -> int:
        return self.collection.count()

    def clear(self) -> None:
        """只清空当前集合中的记录，不触碰其他集合。"""
        ids = self.collection.get(include=[])["ids"]
        if ids:
            self.collection.delete(ids=ids)

    def add_documents(
        self,
        documents: list[str],
        metadatas: list[dict] | None = None,
        ids: list[str] | None = None,
    ) -> None:
        if metadatas is not None and len(metadatas) != len(documents):
            raise ValueError("元数据与文档数量必须一致")
        if ids is None:
            ids = [uuid4().hex for _ in documents]
        if len(ids) != len(documents) or len(set(ids)) != len(ids):
            raise ValueError("文档 ID 必须逐条对应且不能重复")
        for start in range(0, len(documents), 12):
            group = slice(start, start + 12)
            self.collection.add(
                ids=ids[group],
                documents=documents[group],
                metadatas=metadatas[group] if metadatas is not None else None,
            )

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        k = min(top_k, self.count())
        if k <= 0 or not query.strip():
            return []
        results = self.collection.query(
            query_texts=[query.strip()],
            n_results=k,
            include=["documents", "distances", "metadatas"],
        )
        return [
            {
                "text": results["documents"][0][i],
                "distance": results["distances"][0][i],
                "id": doc_id,
                "metadata": results["metadatas"][0][i] or {},
            }
            for i, doc_id in enumerate(results["ids"][0])
        ]

    def get_all(self) -> list[str]:
        return self.collection.get(include=["documents"])["documents"] or []

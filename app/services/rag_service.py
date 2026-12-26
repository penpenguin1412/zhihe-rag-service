"""从 Chroma 获取带出处的知识，在同一个会话中保留最近三轮。"""

import re
from collections.abc import Iterator
from threading import Lock

from app.config import TOP_K
from app.core.conversation import ConversationManager
from app.rag.vector_store import VectorStore
from app.services.langchain_service import LangChainChatService
from app.services.llm.codex_chat import GenerationError


class RagChatService:
    def __init__(self, store: VectorStore, llm: LangChainChatService | None):
        self.store = store
        self.llm = llm
        self.history = ConversationManager()
        self._locks = [Lock() for _ in range(64)]

    @property
    def model(self) -> str:
        return self.llm.llm.model if self.llm else "extractive"

    def _session_lock(self, sid: str):
        return self._locks[hash(sid) % len(self._locks)]

    def reset(self, sid: str) -> None:
        with self._session_lock(sid):
            self.history.reset(sid)

    def retrieve(self, question: str, history: list, top_k: int = TOP_K) -> list[dict]:
        # 短追问常省略商品或服务名，合并上一轮问题，避免丢失主体。
        follow_up = re.match(r"^(那|如果|它|这个|这些|之后|还要|还能|可以再)", question)
        if history and (follow_up or len(question) <= 8):
            question = f"{history[-2].content[:130]}\n追问：{question}"
        return self.store.search(question, top_k)

    def events(self, sid: str, question: str) -> Iterator[dict]:
        with self._session_lock(sid):
            history = self.history.get_history(sid)
            sources = self.retrieve(question, history)
            yield {"type": "sources", "sources": sources, "model": self.model}
            if not sources:
                raise GenerationError("没有检索到可用资料，请检查知识库同步状态。")
            if self.llm:
                answer = self.llm.answer(question, history, sources)
            else:
                answer = sources[0]["text"] + " [1]"
            if not answer.strip():
                raise GenerationError("未能获得答复，请重新提问。")
            # CLI 给出完整消息。按自然段传输，不模拟逐字输出。
            for paragraph in answer.splitlines(keepends=True):
                yield {"type": "delta", "content": paragraph}
            self.history.add_turn(sid, question, answer)
            yield {
                "type": "done",
                "session_id": sid,
                "turns": len(self.history.get_history(sid)) // 2,
                "model": self.model,
            }

    def chat(self, sid: str, question: str) -> dict:
        data = {"answer": "", "session_id": sid, "model": self.model}
        for event in self.events(sid, question):
            if event["type"] == "sources":
                data["sources"] = event["sources"]
            elif event["type"] == "delta":
                data["answer"] += event["content"]
            elif event["type"] == "done":
                data["turns"] = event["turns"]
        return data

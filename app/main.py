"""智核客服 FastAPI 后端，提供检索、同步问答、SSE 事件流和会话重置。"""

import json
from contextlib import asynccontextmanager
from uuid import uuid4

from chromadb.errors import ChromaError
from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from app.config import CHAT_PROVIDER, COLLECTION, EMBEDDING_MODEL, HISTORY_TURNS
from app.rag.vector_store import VectorStore
from app.services.langchain_service import LangChainChatService
from app.services.llm.codex_chat import CodexChat, GenerationError, find_codex
from app.services.rag_service import RagChatService
from app.sync_kb import synchronize


@asynccontextmanager
async def lifespan(app: FastAPI):
    if CHAT_PROVIDER not in {"codex", "extractive"}:
        raise RuntimeError("CHAT_PROVIDER 仅支持 codex 或 extractive。")
    store = VectorStore()
    info = synchronize(store)
    use_model = CHAT_PROVIDER == "codex" and bool(find_codex())
    llm = LangChainChatService(CodexChat()) if use_model else None
    app.state.rag = RagChatService(store, llm)
    app.state.files = info["files"]
    print(
        f"知识库就绪，共 {info['count']} 条。回答模式 {app.state.rag.model}", flush=True
    )
    yield


app = FastAPI(title="智核商城智能客服", version="1.0.0", lifespan=lifespan)


class Session(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    session_id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")


class ChatRequest(Session):
    session_id: str = Field(
        default_factory=lambda: uuid4().hex,
        min_length=1,
        max_length=80,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    message: str = Field(min_length=1, max_length=1000, examples=["如何申请发票？"])


def success(data):
    return {"code": 0, "msg": "success", "data": data}


@app.exception_handler(RequestValidationError)
async def on_validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "code": 422,
            "msg": "请核对会话 ID、请求参数和问题长度。",
            "data": None,
        },
    )


@app.exception_handler(GenerationError)
async def on_model_error(request: Request, exc: GenerationError):
    return JSONResponse(
        status_code=503, content={"code": 503, "msg": str(exc), "data": None}
    )


@app.get("/", summary="服务入口")
def index():
    return success({"name": "智核商城智能客服", "docs": "/docs", "health": "/health"})


@app.get("/health", summary="服务与知识库状态")
def health():
    rag = app.state.rag
    return success(
        {
            "status": "healthy",
            "model": rag.model,
            "embedding": EMBEDDING_MODEL,
            "collection": COLLECTION,
            "count": rag.store.count(),
            "files": app.state.files,
            "history_turns": HISTORY_TURNS,
        }
    )


@app.get("/api/search", summary="仅检索资料，返回距离和元数据")
def search(
    q: str = Query(min_length=1, max_length=1000), top_k: int = Query(3, ge=1, le=10)
):
    return success(app.state.rag.store.search(q, top_k))


@app.post("/api/chat", summary="知识库问答")
def chat(body: ChatRequest):
    return success(app.state.rag.chat(body.session_id, body.message))


@app.post("/api/chat/stream", summary="依次发送检索依据、答复段落和完成事件")
def stream(body: ChatRequest):
    def encode(event):
        return "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"

    def iter_events():
        try:
            for event in app.state.rag.events(body.session_id, body.message):
                yield encode(event)
        except GenerationError as exc:
            yield encode({"type": "error", "message": str(exc)})
        except (ChromaError, RuntimeError, OSError, ValueError):
            yield encode(
                {"type": "error", "message": "检索服务遇到错误，请检查知识库或重试。"}
            )

    return StreamingResponse(
        iter_events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/chat/reset", summary="清空指定会话中的多轮历史")
def reset(body: Session):
    app.state.rag.reset(body.session_id)
    return success({"session_id": body.session_id})

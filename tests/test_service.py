"""使用独立的真实 BGE / Chroma 集合测试接口，不发起在线生成请求。"""

import json

import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import TEST_DIR
from app.rag.vector_store import VectorStore
from app.sync_kb import synchronize


@pytest.fixture(scope="module")
def api():
    store = VectorStore("pytest_service", TEST_DIR)
    with pytest.MonkeyPatch.context() as changes:
        changes.setattr(main, "VectorStore", lambda: store)
        changes.setattr(main, "CHAT_PROVIDER", "extractive")
        with TestClient(main.app) as client:
            yield client


def test_status_and_repeated_sync(api):
    assert api.get("/docs").status_code == 200
    info = api.get("/health").json()["data"]
    assert info["count"] == 89 == sum(info["files"].values())
    assert info["model"] == "extractive"
    assert info["embedding"] == "BAAI/bge-small-zh-v1.5"
    store = main.app.state.rag.store
    assert synchronize(store)["added"] == 0
    embedding = store.collection.get(limit=1, include=["embeddings"])["embeddings"][0]
    assert len(embedding) == 512


@pytest.mark.parametrize(
    ("question", "line"),
    [
        ("退货审核通过后多久要寄回商品？", 8),
        ("购买后还能办理延保吗？", 9),
        ("如何申请发票？", 4),
    ],
)
def test_ranking_and_sources(api, question, line):
    response = api.get("/api/search", params={"q": question, "top_k": 2})
    first, second = response.json()["data"]
    assert first["distance"] <= second["distance"]
    assert first["text"].startswith(question)
    assert first["metadata"] == {
        "source": "knowledge_base",
        "type": "faq",
        "file": "faq.txt",
        "position": line,
        "unit": "行",
    }


@pytest.mark.parametrize("message", ["", "  ", "字" * 1001])
def test_bad_input(api, message):
    resp = api.post(
        "/api/chat", json={"session_id": "length_check", "message": message}
    )
    assert resp.status_code == 422 and resp.json()["code"] == 422


def test_request_bounds(api):
    assert api.get("/api/search", params={"q": "退货", "top_k": 0}).status_code == 422
    assert api.post("/api/chat/reset", json={"session_id": ""}).status_code == 422
    assert (
        api.post(
            "/api/chat", json={"message": "你好", "session_id": "bad id"}
        ).status_code
        == 422
    )
    assert (
        api.post(
            "/api/chat", json={"message": "你好", "session_id": "valid-123"}
        ).status_code
        == 200
    )


def test_chat_and_session_isolation(api):
    request = {"message": "如何申请发票？", "session_id": "shop-a"}
    data = api.post("/api/chat", json=request).json()["data"]
    assert data["turns"] == 1 and "电子发票" in data["answer"]
    assert data["sources"][0]["metadata"]["position"] == 4
    other = api.post("/api/chat", json={**request, "session_id": "shop-b"}).json()[
        "data"
    ]
    assert other["turns"] == 1
    assert (
        api.post("/api/chat/reset", json={"session_id": "shop-a"}).json()["code"] == 0
    )
    memory = main.app.state.rag.history
    assert memory.get_history("shop-a") == []
    assert len(memory.get_history("shop-b")) == 2


def test_sse(api):
    with api.stream(
        "POST", "/api/chat/stream", json={"message": "购买后还能办理延保吗？"}
    ) as r:
        assert r.status_code == 200 and r.headers["content-type"].startswith(
            "text/event-stream"
        )
        events = [json.loads(s[6:]) for s in r.iter_lines() if s.startswith("data: ")]
    assert events[0]["type"] == "sources"
    assert events[-1]["type"] == "done" and events[-1]["session_id"]
    assert events[0]["sources"][0]["metadata"]["file"] == "faq.txt"
    assert "30天" in "".join(e["content"] for e in events if e["type"] == "delta")

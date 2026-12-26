"""用 Chroma 的 SentenceTransformer 接口绑定本地 BGE 模型。"""

from functools import lru_cache

from app.config import MODEL_DIR


@lru_cache(maxsize=1)
def bge_embedding():
    from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

    if not (MODEL_DIR / "model.safetensors").exists():
        raise FileNotFoundError(
            "未找到 BGE 权重，请先运行 python scripts/prepare_model.py"
        )
    return SentenceTransformerEmbeddingFunction(
        model_name=str(MODEL_DIR),
        device="cpu",
        normalize_embeddings=True,
        local_files_only=True,
        trust_remote_code=False,
    )

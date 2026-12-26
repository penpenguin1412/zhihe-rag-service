"""所有路径均以源码所在的目录为基准，支持从项目根目录或 app/ 运行。"""

import os
from pathlib import Path

from dotenv import load_dotenv

APP = Path(__file__).resolve().parent
ROOT = APP.parent
load_dotenv(ROOT / ".env")

KNOWLEDGE_DIR = APP / "knowledge_base"
DB_DIR = APP / "chroma_db"
TEST_DIR = APP / "chroma_db_test"
MODEL_DIR = ROOT / ".models" / "bge-small-zh-v1.5"
EMBEDDING_MODEL = "BAAI/bge-small-zh-v1.5"
COLLECTION = "knowledge"
HISTORY_TURNS = 3
TOP_K = 3
CHAT_MODEL = os.getenv("CHAT_MODEL", "gpt-6.3-astra")
CHAT_PROVIDER = os.getenv("CHAT_PROVIDER", "codex").strip().lower()
CODEX_TIMEOUT = int(os.getenv("CODEX_TIMEOUT", "100"))
API_PORT = int(os.getenv("API_PORT", "8000"))
UI_PORT = int(os.getenv("UI_PORT", "8501"))
API_URL = f"http://127.0.0.1:{API_PORT}"

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")

"""只取 BGE 运行需要的文件。优先 ModelScope，断线可续传，写入前校验文件哈希。"""

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / ".models" / "bge-small-zh-v1.5"
MANIFEST = json.loads(Path(__file__).with_name("bge.json").read_text(encoding="utf-8"))
SOURCES = (
    "https://modelscope.cn/models/BAAI/bge-small-zh-v1.5/resolve/master/",
    "https://www.modelscope.cn/models/BAAI/bge-small-zh-v1.5/resolve/master/",
    "https://huggingface.co/BAAI/bge-small-zh-v1.5/resolve/main/",
)
BLOCK = 2 * 1024 * 1024


def valid(file: Path, length: int, checksum: str) -> bool:
    if not file.exists() or file.stat().st_size != length:
        return False
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == checksum


def read_range(name: str, start: int, end: int, total: int) -> bytes:
    for attempt in range(6):
        try:
            url = SOURCES[attempt % len(SOURCES)] + name
            headers = {"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"}
            with requests.get(
                url, headers=headers, timeout=(12, 35), stream=True
            ) as response:
                response.raise_for_status()
                if response.status_code == 206:
                    if (
                        response.headers.get("Content-Range")
                        != f"bytes {start}-{end}/{total}"
                    ):
                        raise ValueError("下载位置不匹配")
                elif start != 0 or end != total - 1:
                    raise ValueError("服务器未提供分段下载")
                content = response.content
                if len(content) != end - start + 1:
                    raise ValueError("下载内容不完整")
                return content
        except (requests.RequestException, ValueError):
            time.sleep(min(1 + attempt, 4))
    raise RuntimeError(
        f"无法下载 {name} 的第 {start} 至 {end} 字节，请检查网络后重新运行。"
    )


def download(name: str, length: int, checksum: str) -> None:
    dest = DEST / name
    if valid(dest, length, checksum):
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    start = part.stat().st_size if part.exists() else 0
    if start >= length:
        start = 0

    def block(offset: int) -> bytes:
        return read_range(name, offset, min(offset + BLOCK, length) - 1, length)

    with (
        part.open("ab" if start else "wb") as f,
        ThreadPoolExecutor(max_workers=5) as pool,
    ):
        for data in pool.map(block, range(start, length, BLOCK)):
            f.write(data)
            if length > BLOCK:
                print(f"\r{name}  {f.tell() / length:6.1%}", end="", flush=True)
    if not valid(part, length, checksum):
        raise RuntimeError(f"{name} 文件校验不符，请重新运行。")
    part.replace(dest)
    print(f"\r已校验  {name}              ")


def main() -> None:
    for name, (length, checksum) in MANIFEST.items():
        download(name, length, checksum)
    print("BAAI/bge-small-zh-v1.5 准备就绪。")


if __name__ == "__main__":
    main()

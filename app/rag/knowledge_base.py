"""课程知识库：文本按行、Word 按段、PDF 按页，各条均可定位回原文。"""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from app.config import KNOWLEDGE_DIR


@dataclass(frozen=True)
class Passage:
    text: str
    filename: str
    position: int
    unit: str

    @property
    def metadata(self) -> dict:
        kind = "faq" if self.filename == "faq.txt" else Path(self.filename).suffix[1:]
        return {
            "source": "knowledge_base",
            "type": kind,
            "file": self.filename,
            "position": self.position,
            "unit": self.unit,
        }


def _content(file: Path) -> Iterator[tuple[int, str, str]]:
    suffix = file.suffix.lower()
    if suffix in {".txt", ".md"}:
        for n, line in enumerate(file.read_text(encoding="utf-8-sig").splitlines(), 1):
            yield n, "行", line
    elif suffix == ".docx":
        from docx import Document

        for n, para in enumerate(Document(file).paragraphs, 1):
            yield n, "段", para.text
    elif suffix == ".pdf":
        from pypdf import PdfReader

        with file.open("rb") as stream:
            for n, page in enumerate(PdfReader(stream).pages, 1):
                yield n, "页", page.extract_text(extraction_mode="layout") or ""


class KnowledgeBase:
    def __init__(self, kb_dir: Path | str = KNOWLEDGE_DIR):
        self.kb_dir = Path(kb_dir)
        self.passages: list[Passage] = []

    def load_from_directory(self) -> int:
        """重新加载时替换快照，避免对同一实例反复调用造成重复入库。"""
        rows = []
        for file in sorted(self.kb_dir.iterdir(), key=lambda p: p.name):
            if not file.is_file() or file.name.startswith(("~$", ".")):
                continue
            for n, unit, text in _content(file):
                text = text.strip()
                if (
                    not text
                    or text.startswith("#")
                    or (text.startswith("【") and text.endswith("】"))
                ):
                    continue
                if unit == "页":
                    text = "\n".join(
                        line.strip() for line in text.splitlines() if line.strip()
                    )
                rows.append(Passage(text, file.name, n, unit))
        if not rows:
            raise ValueError("知识库为空，请检查目录和文件格式。")
        self.passages = rows
        return len(rows)

    def size(self) -> int:
        return len(self.passages)

    def get_all(self) -> list[str]:
        return [p.text for p in self.passages]

    def metadatas(self) -> list[dict]:
        return [p.metadata for p in self.passages]

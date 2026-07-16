from __future__ import annotations

from pathlib import Path

from app.utils.logger import get_logger

logger = get_logger(__name__)


class DocumentService:
    def __init__(self, knowledge_dir: str | Path = "data/knowledge") -> None:
        self.knowledge_dir = Path(knowledge_dir)

    def load_documents(self) -> list[dict[str, str]]:
        documents: list[dict[str, str]] = []
        for path in sorted(self.knowledge_dir.glob("*")):
            if path.suffix.lower() in {".md", ".txt"}:
                documents.append({"source": path.name, "content": path.read_text(encoding="utf-8")})
            elif path.suffix.lower() == ".pdf":
                text = self._load_pdf(path)
                documents.append({"source": path.name, "content": text})
        logger.info("Loaded %s knowledge documents", len(documents))
        return documents

    def split_documents(
        self, documents: list[dict[str, str]], chunk_size: int = 420, overlap: int = 80
    ) -> list[dict[str, str]]:
        chunks: list[dict[str, str]] = []
        step = max(chunk_size - overlap, 1)
        for document in documents:
            content = " ".join(document["content"].split())
            if not content:
                continue
            for start in range(0, len(content), step):
                chunk = content[start : start + chunk_size]
                if len(chunk) < 40:
                    continue
                chunks.append({"source": document["source"], "content": chunk})
        logger.info("Split documents into %s chunks", len(chunks))
        return chunks

    def _load_pdf(self, path: Path) -> str:
        try:
            from pypdf import PdfReader
        except ImportError:
            logger.warning("pypdf is not installed; skipping PDF %s", path.name)
            return ""

        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

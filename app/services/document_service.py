from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.config.settings import settings
from app.models.rag import DocumentChunk, DocumentMetadata, RagError, RagErrorCode
from app.utils.logger import get_logger

logger = get_logger(__name__)

SUPPORTED_EXTENSIONS = {".md", ".txt", ".pdf"}


@dataclass(frozen=True)
class ParsedDocument:
    metadata: DocumentMetadata
    content: str
    relative_path: str


@dataclass(frozen=True)
class _TextUnit:
    content: str
    start_char: int
    end_char: int
    section_title: str | None


class DocumentService:
    def __init__(
        self,
        knowledge_dir: str | Path | None = None,
        chunk_size: int | None = None,
        overlap: int | None = None,
        min_chunk_chars: int | None = None,
        log_events: bool = True,
    ) -> None:
        self.knowledge_dir = self._resolve_path(knowledge_dir or settings.rag_knowledge_path)
        self.chunk_size = chunk_size or settings.rag_chunk_size
        self.overlap = overlap if overlap is not None else settings.rag_chunk_overlap
        self.min_chunk_chars = min_chunk_chars or settings.rag_min_chunk_chars
        self.log_events = log_events
        self.errors: list[RagError] = []

    def load_documents(self) -> list[ParsedDocument]:
        self.errors = []
        if not self.knowledge_dir.exists():
            self.errors.append(
                RagError(
                    error_code=RagErrorCode.KNOWLEDGE_DIR_MISSING,
                    message="Knowledge directory is not available.",
                )
            )
            logger.warning("Knowledge directory missing", extra={"error_code": "RAG_KNOWLEDGE_DIR_MISSING"})
            return []

        documents: list[ParsedDocument] = []
        seen_checksums: set[str] = set()
        for path in sorted(item for item in self.knowledge_dir.rglob("*") if item.is_file()):
            if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            document = self._load_document(path)
            if document is None:
                continue
            if document.metadata.checksum in seen_checksums:
                logger.info(
                    "Skipped duplicate knowledge document",
                    extra={"event": "rag_duplicate_document", "source": document.metadata.source},
                )
                continue
            seen_checksums.add(document.metadata.checksum)
            documents.append(document)

        if not documents:
            self.errors.append(
                RagError(
                    error_code=RagErrorCode.EMPTY_KNOWLEDGE_BASE,
                    message="No usable knowledge documents were found.",
                )
            )
        if self.log_events:
            logger.info("Loaded knowledge documents", extra={"event": "rag_documents_loaded", "count": len(documents)})
        return documents

    def split_documents(self, documents: list[ParsedDocument]) -> list[DocumentChunk]:
        chunks: list[DocumentChunk] = []
        seen_chunk_hashes: set[str] = set()
        for document in documents:
            document_chunks = self._split_document(document)
            for chunk in document_chunks:
                content_hash = self._hash_text(chunk.content)
                if content_hash in seen_chunk_hashes:
                    logger.info(
                        "Skipped duplicate knowledge chunk",
                        extra={"event": "rag_duplicate_chunk", "source": chunk.metadata.source},
                    )
                    continue
                seen_chunk_hashes.add(content_hash)
                chunks.append(chunk)
        if self.log_events:
            logger.info("Split documents into chunks", extra={"event": "rag_chunks_created", "count": len(chunks)})
        return chunks

    def load_and_split(self) -> list[DocumentChunk]:
        return self.split_documents(self.load_documents())

    def source_checksum(self, documents: list[ParsedDocument]) -> str:
        payload = "|".join(f"{doc.relative_path}:{doc.metadata.checksum}" for doc in documents)
        return self._hash_text(payload)

    def _load_document(self, path: Path) -> ParsedDocument | None:
        try:
            if path.suffix.lower() in {".md", ".txt"}:
                raw_text = path.read_text(encoding="utf-8")
            else:
                raw_text = self._load_pdf(path)
        except UnicodeDecodeError:
            self.errors.append(
                RagError(
                    error_code=RagErrorCode.DOCUMENT_PARSE_ERROR,
                    message=f"Document {path.name} could not be decoded as UTF-8.",
                )
            )
            logger.warning("Knowledge document decode failed", extra={"error_code": "RAG_DOCUMENT_PARSE_ERROR"})
            return None
        except Exception:
            self.errors.append(
                RagError(
                    error_code=RagErrorCode.DOCUMENT_PARSE_ERROR,
                    message=f"Document {path.name} could not be parsed.",
                )
            )
            logger.exception("Knowledge document parse failed", extra={"error_code": "RAG_DOCUMENT_PARSE_ERROR"})
            return None

        content = self._clean_text(raw_text)
        if not content:
            return None

        relative_path = path.relative_to(self.knowledge_dir).as_posix()
        checksum = self._hash_text(content)
        metadata = DocumentMetadata(
            document_id=self._document_id(relative_path),
            title=self._extract_title(content, path),
            source=relative_path,
            document_type=path.suffix.lower().lstrip("."),
            disease_area=self._infer_disease_tags(content, path.name),
            project_type=self._infer_project_tags(content),
            updated_at=datetime.fromtimestamp(path.stat().st_mtime, timezone.utc),
            checksum=checksum,
        )
        return ParsedDocument(metadata=metadata, content=content, relative_path=relative_path)

    def _split_document(self, document: ParsedDocument) -> list[DocumentChunk]:
        units = self._semantic_units(document.content)
        chunks: list[DocumentChunk] = []
        buffer: list[_TextUnit] = []
        chunk_index = 0

        def flush_buffer() -> None:
            nonlocal buffer, chunk_index
            if not buffer:
                return
            content = "\n\n".join(unit.content for unit in buffer).strip()
            if len(content) >= self.min_chunk_chars:
                chunks.append(self._chunk(document, content, chunk_index, buffer[0].start_char, buffer[-1].end_char, buffer[0].section_title))
                chunk_index += 1
            buffer = []

        for unit in units:
            if len(unit.content) > self.chunk_size:
                flush_buffer()
                for content, start, end in self._window_text(unit):
                    if len(content) >= self.min_chunk_chars:
                        chunks.append(self._chunk(document, content, chunk_index, start, end, unit.section_title))
                        chunk_index += 1
                continue

            buffered_len = sum(len(item.content) for item in buffer) + max(len(buffer) - 1, 0) * 2
            if buffer and buffered_len + len(unit.content) + 2 > self.chunk_size:
                flush_buffer()
            buffer.append(unit)

        flush_buffer()
        return chunks

    def _chunk(
        self,
        document: ParsedDocument,
        content: str,
        chunk_index: int,
        start_char: int | None,
        end_char: int | None,
        section_title: str | None,
    ) -> DocumentChunk:
        chunk_hash = self._hash_text(content)[:16]
        chunk_id = f"{document.metadata.document_id}_c{chunk_index:04d}_{chunk_hash}"
        return DocumentChunk(
            chunk_id=chunk_id,
            document_id=document.metadata.document_id,
            content=content,
            chunk_index=chunk_index,
            start_char=start_char,
            end_char=end_char,
            section_title=section_title,
            metadata=document.metadata,
        )

    def _semantic_units(self, content: str) -> list[_TextUnit]:
        units: list[_TextUnit] = []
        current_section: str | None = None
        pattern = re.compile(r"(^#{1,6}\s+.+$)|([^\n]+(?:\n(?!\n)[^\n]+)*)", re.MULTILINE)
        for match in pattern.finditer(content):
            text = match.group(0).strip()
            if not text:
                continue
            if text.startswith("#"):
                current_section = text.lstrip("#").strip()
                continue
            units.append(
                _TextUnit(
                    content=text,
                    start_char=match.start(),
                    end_char=match.end(),
                    section_title=current_section,
                )
            )
        return units or [_TextUnit(content=content, start_char=0, end_char=len(content), section_title=None)]

    def _window_text(self, unit: _TextUnit) -> list[tuple[str, int, int]]:
        windows: list[tuple[str, int, int]] = []
        step = max(self.chunk_size - self.overlap, 1)
        for relative_start in range(0, len(unit.content), step):
            content = unit.content[relative_start : relative_start + self.chunk_size].strip()
            if not content:
                continue
            start = unit.start_char + relative_start
            end = start + len(content)
            windows.append((content, start, end))
            if relative_start + self.chunk_size >= len(unit.content):
                break
        return windows

    def _clean_text(self, text: str) -> str:
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        normalized = "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in normalized.split("\n"))
        normalized = re.sub(r"\n{3,}", "\n\n", normalized)
        return normalized.strip()

    def _extract_title(self, content: str, path: Path) -> str:
        for line in content.splitlines():
            if line.startswith("#"):
                title = line.lstrip("#").strip()
                if title:
                    return title
        return path.stem.replace("_", " ").replace("-", " ").strip() or path.name

    def _document_id(self, relative_path: str) -> str:
        normalized = relative_path.replace("\\", "/").lower()
        return f"doc_{self._hash_text(normalized)[:16]}"

    def _hash_text(self, text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def _infer_disease_tags(self, content: str, filename: str) -> list[str]:
        haystack = f"{filename}\n{content}"
        tags = []
        for keyword in ("阿尔茨海默病", "糖尿病", "肺癌"):
            if keyword in haystack:
                tags.append(keyword)
        return tags

    def _infer_project_tags(self, content: str) -> list[str]:
        tags = []
        mapping = {
            "市场准入": "market_access",
            "竞品": "competitor_analysis",
            "专家访谈": "expert_interview",
            "Proposal": "proposal",
            "市场研究": "market_research",
        }
        for keyword, tag in mapping.items():
            if keyword in content:
                tags.append(tag)
        return tags

    def _load_pdf(self, path: Path) -> str:
        try:
            from pypdf import PdfReader
        except ImportError:
            logger.warning("pypdf is not installed; skipping PDF %s", path.name)
            return ""

        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    def _resolve_path(self, path: str | Path) -> Path:
        candidate = Path(path)
        if candidate.is_absolute():
            return candidate
        return settings.project_root / candidate

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.config.settings import settings
from app.services.document_service import DocumentService
from app.services.milvus_retriever import MilvusRetriever
from app.services.retrievers import TfidfRetriever


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a RAG retrieval index.")
    parser.add_argument("--backend", choices=["tfidf", "milvus"], default=settings.rag_retriever_type)
    parser.add_argument("--force", action="store_true", help="Overwrite or rebuild an existing index.")
    parser.add_argument("--dry-run", action="store_true", help="Parse documents and print build summary without writing.")
    parser.add_argument("--drop-collection", action="store_true", help="Dangerous: drop Milvus collection before rebuild.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if settings.is_production and not args.force:
        print("Production rebuild requires explicit --force.")
        return 1
    if settings.is_production and args.drop_collection:
        print("Production rebuild cannot use --drop-collection.")
        return 1

    document_service = DocumentService()
    documents = document_service.load_documents()
    chunks = document_service.split_documents(documents)
    if not chunks:
        print("RAG index build failed: no usable chunks were produced.")
        for error in document_service.errors:
            print(f"- {error.error_code.value}: {error.message}")
        return 1

    print(
        "RAG index build summary: "
        f"backend={args.backend}, documents={len(documents)}, chunks={len(chunks)}, "
        f"embedding_model={settings.embedding_model}, embedding_dimension={settings.embedding_dimension}, "
        f"embedding_batch_size={settings.embedding_batch_size}, milvus_batch_size={settings.milvus_batch_size}"
    )

    if args.dry_run:
        print("Dry run complete: no index or collection data were written.")
        return 0

    if args.backend == "tfidf":
        return _build_tfidf(chunks, args.force)
    return _build_milvus(chunks, args.drop_collection)


def _build_tfidf(chunks, force: bool) -> int:
    retriever = TfidfRetriever()
    if retriever.index_file.exists() and retriever.manifest_file.exists() and not force:
        try:
            if not retriever.is_stale():
                info = retriever.get_index_info()
                print(f"Existing TF-IDF index is current: version={info.index_version}")
                return 0
        except Exception:
            pass
        print("Existing TF-IDF index is stale or invalid. Re-run with --force to overwrite it.")
        return 1

    result = retriever.build_index(chunks)
    if not result.success:
        print("TF-IDF index build failed.")
        for error in result.errors:
            print(f"- {error.error_code.value}: {error.message}")
        return 1
    assert result.index_info is not None
    print(
        "TF-IDF index built: "
        f"version={result.index_info.index_version}, documents={result.index_info.document_count}, "
        f"chunks={result.index_info.chunk_count}, manifest={retriever.manifest_file.name}"
    )
    return 0


def _build_milvus(chunks, drop_collection: bool) -> int:
    try:
        retriever = MilvusRetriever(drop_collection_on_rebuild=drop_collection)
    except Exception as exc:
        print(f"Milvus index build failed: {type(exc).__name__}: {exc}")
        return 1
    try:
        result = retriever.build_index(chunks)
    finally:
        retriever.close()
    if not result.success:
        print("Milvus index build failed.")
        for error in result.errors:
            print(f"- {error.error_code.value}: {error.message}")
        return 1
    assert result.index_info is not None
    print(
        "Milvus index built: "
        f"version={result.index_info.index_version}, collection={result.index_info.collection_name}, "
        f"documents={result.index_info.document_count}, chunks={result.index_info.chunk_count}, "
        f"embedded={result.index_info.embedded_count}, inserted={result.index_info.inserted_count}, "
        f"failed={result.index_info.failed_count}, manifest={result.index_info.index_file}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone

from app.utils.request_context import get_request_id


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", get_request_id()),
        }
        for key in (
            "event",
            "node_name",
            "status",
            "error_code",
            "retryable",
            "duration_ms",
            "database",
            "workflow_id",
            "agent_name",
            "model",
            "provider_host",
            "attempt",
            "prompt_tokens",
            "completion_tokens",
            "total_tokens",
            "provider_status_code",
            "mock",
            "output_type",
            "prompt_chars",
            "prompt_hash",
            "response_chars",
            "citation_count",
            "batch_size",
            "embedded_count",
            "inserted_count",
            "failed_count",
            "collection_name",
            "embedding_dimension",
            "index_type",
            "metric_type",
        ):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger

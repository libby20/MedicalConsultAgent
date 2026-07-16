from __future__ import annotations

import httpx

from app.config.settings import Settings, settings

_client: httpx.Client | None = None


def create_llm_client(config: Settings = settings) -> httpx.Client:
    timeout = httpx.Timeout(
        connect=config.llm_connect_timeout,
        read=config.llm_read_timeout,
        write=config.llm_write_timeout,
        pool=config.llm_pool_timeout,
    )
    limits = httpx.Limits(max_connections=20, max_keepalive_connections=10)
    return httpx.Client(timeout=timeout, limits=limits)


def initialize_llm_client(config: Settings = settings) -> httpx.Client:
    global _client
    if _client is None or _client.is_closed:
        _client = create_llm_client(config)
    return _client


def get_llm_client() -> httpx.Client | None:
    return _client


def close_llm_client() -> None:
    global _client
    if _client is not None and not _client.is_closed:
        _client.close()
    _client = None

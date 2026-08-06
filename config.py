"""Centralized configuration loading with safe defaults."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


load_dotenv(override=False)


def _get_int(name: str, default: int) -> int:
    try:
        raw_value = os.getenv(name, "")
        return int(raw_value) if raw_value.strip() else default
    except (TypeError, ValueError):
        return default


def _get_float(name: str, default: float) -> float:
    try:
        raw_value = os.getenv(name, "")
        return float(raw_value) if raw_value.strip() else default
    except (TypeError, ValueError):
        return default


def _get_str(name: str, default: str) -> str:
    try:
        raw_value = os.getenv(name, "")
        return raw_value.strip() or default
    except (TypeError, ValueError, AttributeError):
        return default


def _get_bool(name: str, default: bool) -> bool:
    try:
        raw_value = os.getenv(name, "")
        if not raw_value.strip():
            return default
        return raw_value.strip().lower() in {"1", "true", "yes", "on"}
    except (TypeError, ValueError, AttributeError):
        return default


@dataclass(frozen=True)
class AppConfig:
    host: str = "0.0.0.0"
    port: int = 8000
    ws_port: int = 8001
    environment: str = "development"
    api_version: str = "v1"
    application_version: str = "1.0.0"
    embedding_model: str = "local-hash-embedding-v1"
    confidence_threshold: float = 0.4
    top_k: int = 2
    heartbeat_seconds: int = 15
    cooldown_seconds: int = 15
    chroma_db_path: str = "./chroma_db"
    cors_allow_all: bool = True
    cors_allow_credentials: bool = False
    log_level: str = "INFO"
    llm_api_key: str = "your_key"
    deepgram_api_key: str = "your_key"

    @property
    def chroma_path(self) -> Path:
        return Path(self.chroma_db_path).expanduser().resolve()


def load_config() -> AppConfig:
    """Return a resilient application configuration object."""

    try:
        return AppConfig(
            host=_get_str("HOST", "0.0.0.0"),
            port=_get_int("PORT", 8000),
            ws_port=_get_int("WS_PORT", 8001),
            environment=_get_str("ENVIRONMENT", "development"),
            api_version=_get_str("API_VERSION", "v1"),
            application_version=_get_str("APP_VERSION", "1.0.0"),
            embedding_model=_get_str("EMBEDDING_MODEL", "local-hash-embedding-v1"),
            confidence_threshold=_get_float("CONFIDENCE_THRESHOLD", 0.4),
            top_k=_get_int("TOP_K", 2),
            heartbeat_seconds=_get_int("HEARTBEAT_SECONDS", 15),
            cooldown_seconds=_get_int("COOLDOWN_SECONDS", 15),
            chroma_db_path=_get_str("CHROMA_DB_PATH", "./chroma_db"),
            cors_allow_all=_get_bool("CORS_ALLOW_ALL", True),
            cors_allow_credentials=_get_bool("CORS_ALLOW_CREDENTIALS", False),
            log_level=_get_str("LOG_LEVEL", "INFO"),
            llm_api_key=_get_str("LLM_API_KEY", "your_key"),
            deepgram_api_key=_get_str("DEEPGRAM_API_KEY", "your_key"),
        )
    except (TypeError, ValueError):
        return AppConfig()


SETTINGS = load_config()


def as_dict() -> dict[str, Any]:
    try:
        return {
            "host": SETTINGS.host,
            "port": SETTINGS.port,
            "ws_port": SETTINGS.ws_port,
            "environment": SETTINGS.environment,
            "api_version": SETTINGS.api_version,
            "application_version": SETTINGS.application_version,
            "embedding_model": SETTINGS.embedding_model,
            "confidence_threshold": SETTINGS.confidence_threshold,
            "top_k": SETTINGS.top_k,
            "heartbeat_seconds": SETTINGS.heartbeat_seconds,
            "cooldown_seconds": SETTINGS.cooldown_seconds,
            "chroma_db_path": SETTINGS.chroma_db_path,
            "cors_allow_all": SETTINGS.cors_allow_all,
            "cors_allow_credentials": SETTINGS.cors_allow_credentials,
            "log_level": SETTINGS.log_level,
            "llm_api_key": SETTINGS.llm_api_key,
            "deepgram_api_key": SETTINGS.deepgram_api_key,
        }
    except (AttributeError, TypeError):
        return {
            "host": "0.0.0.0",
            "port": 8000,
            "ws_port": 8001,
            "environment": "development",
            "api_version": "v1",
            "application_version": "1.0.0",
            "embedding_model": "local-hash-embedding-v1",
            "confidence_threshold": 0.4,
            "top_k": 2,
            "heartbeat_seconds": 15,
            "cooldown_seconds": 15,
            "chroma_db_path": "./chroma_db",
            "cors_allow_all": True,
            "cors_allow_credentials": False,
            "log_level": "INFO",
            "llm_api_key": "your_key",
            "deepgram_api_key": "your_key",
        }
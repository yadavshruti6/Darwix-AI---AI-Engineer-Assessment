"""Production-grade knowledge base engine backed by ChromaDB."""

from __future__ import annotations

import hashlib
import html
import logging
import json
import re
import time
import threading
from pathlib import Path
from typing import Any, Iterable

import chromadb
from chromadb.config import Settings

from config import SETTINGS


EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_PATTERN = re.compile(r"(?:(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{2,4}\)?[-.\s]?){1,3}\d{3,4})")
SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
AADHAAR_PATTERN = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")
HTML_BLOCK_PATTERN = re.compile(r"<(script|style|nav|header|footer)[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
HTML_TAG_PATTERN = re.compile(r"<[^>]+>")
WHITESPACE_PATTERN = re.compile(r"\s+")
NAVIGATION_LINE_PATTERN = re.compile(
    r"^(?:home|about|services|contact|privacy policy|terms of use|cookie policy|subscribe|login|sign in|menu|navigation)$",
    re.IGNORECASE,
)
COMMON_TEMPLATE_PATTERNS = (
    re.compile(r"^page \d+ of \d+$", re.IGNORECASE),
    re.compile(r"^copyright\b", re.IGNORECASE),
    re.compile(r"^all rights reserved\.?$", re.IGNORECASE),
    re.compile(r"^back to top$", re.IGNORECASE),
)

logger = logging.getLogger(__name__)

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "for",
    "from",
    "how",
    "i",
    "in",
    "is",
    "it",
    "loan",
    "of",
    "on",
    "or",
    "our",
    "please",
    "required",
    "the",
    "to",
    "what",
    "which",
    "with",
    "you",
    "your",
}

TERM_SYNONYMS = {
    "tenure": {"history", "operating", "operation", "operations", "operational"},
    "turnover": {"revenue", "income", "sales", "turnover"},
    "startup": {"startup", "startups", "new", "early-stage"},
    "documents": {"document", "documents", "checklist", "paperwork"},
    "doc": {"document", "documents", "checklist"},
    "repayment": {"repayment", "prepayment", "early", "penalty"},
    "penalty": {"penalty", "fee", "fees", "charge"},
    "credit": {"credit", "card", "cards", "consumer"},
    "cards": {"credit", "card", "cards"},
    "apr": {"apr", "rate", "rates", "interest"},
}

CATEGORY_PENALTIES = {
    "scope": 0.35,
}


class LocalHashEmbeddingFunction:
    """Deterministic local embedding function with no external model dependency."""

    def __init__(self, dimensions: int = 384) -> None:
        self.dimensions = dimensions

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return re.findall(r"[A-Za-z0-9']+", text.lower())

    def __call__(self, input: Iterable[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in input:
            vector = [0.0] * self.dimensions
            tokens = self._tokenize(text)
            if not tokens:
                vectors.append(vector)
                continue

            for token in tokens:
                digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
                index = int(digest[:8], 16) % self.dimensions
                weight = 1.0 + (len(token) / 12.0)
                vector[index] += weight

            norm = sum(value * value for value in vector) ** 0.5 or 1.0
            vectors.append([value / norm for value in vector])
        return vectors


class KnowledgeBaseEngine:
    """ChromaDB-backed retrieval engine with seed data and PII scrubbing."""

    def __init__(self, db_path: str | None = None, collection_name: str = "darwix_assessment_kb") -> None:
        self.db_path = Path(db_path or SETTINGS.chroma_db_path).expanduser().resolve()
        self.db_path.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name
        self.embedding_function = LocalHashEmbeddingFunction()
        self._lock = threading.RLock()
        self._content_hashes: set[str] = set()
        self._started_at = time.monotonic()
        self._client = self._build_client()
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            embedding_function=self.embedding_function,
            metadata={"hnsw:space": "cosine"},
        )
        self._load_existing_hashes()
        self._seed_default_documents()

    def _build_client(self) -> chromadb.PersistentClient:
        try:
            return chromadb.PersistentClient(
                path=str(self.db_path),
                settings=Settings(anonymized_telemetry=False, allow_reset=False),
            )
        except (TypeError, ValueError, OSError):
            logger.warning("Persistent Chroma client unavailable; falling back to ephemeral storage.")
            return chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False, allow_reset=False))

    @staticmethod
    def scrub_pii(text: str) -> tuple[str, bool]:
        try:
            scrubbed = text or ""
            has_pii = False

            for pattern, replacement in (
                (EMAIL_PATTERN, "[REDACTED_EMAIL]"),
                (PHONE_PATTERN, "[REDACTED_PHONE]"),
                (SSN_PATTERN, "[REDACTED_SSN]"),
                (AADHAAR_PATTERN, "[REDACTED_AADHAAR]"),
            ):
                scrubbed, replacements = pattern.subn(replacement, scrubbed)
                has_pii = has_pii or replacements > 0

            return scrubbed, has_pii
        except (TypeError, ValueError, AttributeError, re.error):
            return text, False

    @staticmethod
    def clean_text(text: str) -> str:
        try:
            cleaned = html.unescape(text or "")
            cleaned = HTML_BLOCK_PATTERN.sub(" ", cleaned)
            cleaned = HTML_TAG_PATTERN.sub(" ", cleaned)
            cleaned = cleaned.replace("\r", "\n")

            kept_lines: list[str] = []
            seen_templates: set[str] = set()
            for raw_line in cleaned.split("\n"):
                line = WHITESPACE_PATTERN.sub(" ", raw_line).strip()
                if not line:
                    continue
                normalized = line.lower()
                if NAVIGATION_LINE_PATTERN.match(normalized):
                    continue
                if any(pattern.match(normalized) for pattern in COMMON_TEMPLATE_PATTERNS):
                    continue
                if normalized in seen_templates:
                    continue
                if len(line) <= 2:
                    continue
                seen_templates.add(normalized)
                kept_lines.append(line)

            merged = " ".join(kept_lines)
            merged = WHITESPACE_PATTERN.sub(" ", merged)
            return merged.strip()
        except (TypeError, ValueError, AttributeError):
            fallback = html.unescape(text or "")
            return WHITESPACE_PATTERN.sub(" ", fallback).strip()

    @staticmethod
    def _chunk_text(text: str, chunk_size: int = 800, overlap: int = 150) -> list[str]:
        try:
            if not text.strip():
                return []
            if chunk_size <= overlap:
                overlap = max(0, chunk_size // 4)

            sentences = [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+|\n+", text) if sentence.strip()]
            if not sentences:
                return [text.strip()]

            chunks: list[str] = []
            window: list[str] = []
            window_length = 0

            for sentence in sentences:
                sentence_length = len(sentence) + (1 if window else 0)
                if window and window_length + sentence_length > chunk_size:
                    chunk = " ".join(window).strip()
                    if chunk:
                        chunks.append(chunk)

                    carry: list[str] = []
                    carry_length = 0
                    for carry_sentence in reversed(window):
                        carry.insert(0, carry_sentence)
                        carry_length += len(carry_sentence) + 1
                        if carry_length >= overlap:
                            break
                    window = carry
                    window_length = len(" ".join(window))

                window.append(sentence)
                window_length = len(" ".join(window))

            final_chunk = " ".join(window).strip()
            if final_chunk:
                chunks.append(final_chunk)
            return chunks
        except (TypeError, ValueError, AttributeError, re.error):
            return [text] if text else []

    def _load_existing_hashes(self) -> None:
        try:
            with self._lock:
                existing = self._collection.get(include=["metadatas"])
                for metadata in existing.get("metadatas", []) or []:
                    content_hash = metadata.get("content_hash")
                    if content_hash:
                        self._content_hashes.add(str(content_hash))
        except (AttributeError, KeyError, TypeError, ValueError):
            self._content_hashes = set()

    @staticmethod
    def _sha256(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    @staticmethod
    def _tokenize(text: str) -> set[str]:
        try:
            tokens = {token.lower() for token in re.findall(r"[A-Za-z0-9']+", text or "")}
            return {token for token in tokens if token and token not in STOPWORDS}
        except (TypeError, ValueError, AttributeError, re.error):
            return set()

    @staticmethod
    def _expand_query_tokens(tokens: set[str]) -> set[str]:
        expanded = set(tokens)
        for token in list(tokens):
            expanded.update(TERM_SYNONYMS.get(token, set()))
        return {token for token in expanded if token and token not in STOPWORDS}

    @classmethod
    def _lexical_confidence(cls, query_text: str, document: str, metadata: dict[str, Any]) -> float:
        try:
            raw_query_tokens = cls._tokenize(query_text)
            expanded_query_tokens = cls._expand_query_tokens(raw_query_tokens)
            document_text = " ".join(
                str(value or "")
                for value in (
                    document,
                    metadata.get("title"),
                    metadata.get("category"),
                    metadata.get("source"),
                )
            )
            document_tokens = cls._tokenize(document_text)
            if not raw_query_tokens or not document_tokens:
                return 0.0

            matched_terms = len((raw_query_tokens | expanded_query_tokens).intersection(document_tokens))
            overlap = matched_terms / max(1, len(raw_query_tokens))
            penalty = CATEGORY_PENALTIES.get(str(metadata.get("category", "")).lower(), 1.0)
            return max(0.0, min(1.0, overlap * penalty))
        except (TypeError, ValueError, AttributeError, re.error):
            return 0.0

    def add_document(
        self,
        *,
        record_id: str,
        title: str,
        category: str,
        source: str,
        version: str,
        raw_text: str,
    ) -> bool:
        try:
            cleaned_text = self.clean_text(raw_text)
            if not cleaned_text:
                return False

            scrubbed_text, has_pii = self.scrub_pii(cleaned_text)
            content_hash = self._sha256(scrubbed_text)
            with self._lock:
                if content_hash in self._content_hashes:
                    return False

                chunks = self._chunk_text(scrubbed_text)
                if not chunks:
                    return False

                ids: list[str] = []
                documents: list[str] = []
                metadatas: list[dict[str, Any]] = []
                for chunk_index, chunk in enumerate(chunks):
                    chunk_id = f"{record_id}:{chunk_index}"
                    ids.append(chunk_id)
                    documents.append(chunk)
                    metadatas.append(
                        {
                            "record_id": record_id,
                            "title": title,
                            "category": category,
                            "source": source,
                            "version": version,
                            "has_pii": has_pii,
                            "chunk_index": chunk_index,
                            "content_hash": content_hash,
                        }
                    )

                self._collection.add(ids=ids, documents=documents, metadatas=metadatas)
                self._content_hashes.add(content_hash)
            return True
        except (AttributeError, TypeError, ValueError, RuntimeError):
            return False

    def _seed_default_documents(self) -> None:
        documents = [
            {
                "record_id": "loan_rules_core",
                "title": "Core underwriting rules",
                "category": "eligibility",
                "source": "Assessment Seed Pack",
                "version": "1.0",
                "raw_text": (
                    "Business loan eligibility requires at least 2 years of operating history, "
                    "minimum annual revenue of $150,000, a verified business registration, "
                    "and a clean repayment history. The standard rate begins at 8.5% APR. "
                    "Applicants should provide bank statements, tax returns, a government ID, "
                    "proof of address, and basic business ownership evidence."
                ),
            },
            {
                "record_id": "loan_rules_startup_path",
                "title": "Startup exception pathway",
                "category": "eligibility",
                "source": "Assessment Seed Pack",
                "version": "1.0",
                "raw_text": (
                    "Startups may qualify through an exception pathway when they have at least 6 months "
                    "of active operations, strong founder verification, business bank statements, "
                    "and projected annualized revenue that demonstrates repayment capacity. "
                    "The exception path still requires manual review before approval."
                ),
            },
            {
                "record_id": "loan_rules_documents",
                "title": "Required document checklist",
                "category": "documents",
                "source": "Assessment Seed Pack",
                "version": "1.0",
                "raw_text": (
                    "Required documents include: government-issued ID, proof of address, business registration, "
                    "last 6 months of bank statements, recent tax returns, profit and loss statement, "
                    "and ownership or incorporation evidence. Additional documents may be requested during review."
                ),
            },
            {
                "record_id": "loan_rules_repayment",
                "title": "Early repayment terms",
                "category": "pricing",
                "source": "Assessment Seed Pack",
                "version": "1.0",
                "raw_text": (
                    "Early repayment is allowed. A penalty of 2% of the outstanding principal applies only "
                    "if the facility is closed within the first 12 months. After month 12, early repayment "
                    "does not carry a penalty, though accrued interest remains payable."
                ),
            },
            {
                "record_id": "loan_rules_out_of_scope",
                "title": "Out-of-scope consumer products",
                "category": "scope",
                "source": "Assessment Seed Pack",
                "version": "1.0",
                "raw_text": (
                    "Consumer personal credit cards, unsecured retail credit, and unrelated consumer banking "
                    "topics are outside the scope of this business lending knowledge base. Escalate those "
                    "requests to a human support team."
                ),
            },
        ]

        for document in documents:
            self.add_document(**document)

    def query(self, user_query: str, top_k: int = 2) -> list[dict[str, Any]]:
        try:
            query_text = (user_query or "").strip()
            if not query_text:
                return []

            with self._lock:
                results = self._collection.query(
                    query_texts=[query_text],
                    n_results=max(1, top_k * 4),
                    include=["documents", "metadatas", "distances"],
                )

            documents = results.get("documents", [[]])
            metadatas = results.get("metadatas", [[]])
            distances = results.get("distances", [[]])
            if not documents or not documents[0]:
                return []

            retrieved: list[dict[str, Any]] = []
            for document, metadata, distance in zip(documents[0], metadatas[0], distances[0]):
                safe_distance = float(distance) if distance is not None else 1.0
                base_confidence = max(0.0, min(1.0, 1.0 - safe_distance))
                lexical_confidence = self._lexical_confidence(query_text, document, metadata or {})
                metadata_score = 0.0
                category = str((metadata or {}).get("category", "")).lower()
                title = str((metadata or {}).get("title", "")).lower()
                normalized_query = query_text.lower()
                if category and category in normalized_query:
                    metadata_score += 0.1
                if title and any(token in title for token in normalized_query.split()):
                    metadata_score += 0.1

                confidence = max(base_confidence, lexical_confidence, min(1.0, lexical_confidence + metadata_score))
                retrieved.append(
                    {
                        "content": document,
                        "metadata": metadata or {},
                        "distance": safe_distance,
                        "confidence": confidence,
                        "confidence_breakdown": {
                            "vector": base_confidence,
                            "lexical": lexical_confidence,
                            "metadata": metadata_score,
                        },
                        "source_reference": f"{(metadata or {}).get('title', 'Unknown Source')} | {(metadata or {}).get('source', 'Unknown')} | v{(metadata or {}).get('version', '1.0')}",
                    }
                )
            retrieved.sort(key=lambda item: float(item.get("confidence", 0.0)), reverse=True)
            return retrieved[: max(1, top_k)]
        except (AttributeError, TypeError, ValueError, RuntimeError):
            return []

    def health(self) -> dict[str, Any]:
        try:
            return {
                "collection_name": self.collection_name,
                "db_path": str(self.db_path),
                "document_count": self._collection.count(),
                "indexed_documents": self._collection.count(),
                "uptime_seconds": round(time.monotonic() - self._started_at, 2),
                "embedding_model": SETTINGS.embedding_model,
                "application_version": SETTINGS.application_version,
            }
        except (AttributeError, TypeError, ValueError, RuntimeError) as exc:
            return {"collection_name": self.collection_name, "error": str(exc)}


if __name__ == "__main__":
    engine = KnowledgeBaseEngine()
    print(json.dumps(engine.health(), indent=2))
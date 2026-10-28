"""Embedding providers. Default is a deterministic local feature-hashing embedder so the
knowledge base works offline and no conversation text leaves the machine."""

from __future__ import annotations

import hashlib
import math
from typing import Protocol

import httpx

from app.core.config import get_settings
from app.core.text import keywords


class Embedder(Protocol):
    model: str
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class LocalHashEmbedder:
    """Signed feature hashing over unigrams + bigrams, L2-normalised."""

    model = "local-hash-v1"

    def __init__(self, dim: int | None = None) -> None:
        self.dim = dim or get_settings().embedding_dim

    def _vector(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        words = keywords(text)
        feats = words + [f"{a}_{b}" for a, b in zip(words, words[1:], strict=False)]
        for f in feats:
            h = hashlib.blake2b(f.encode(), digest_size=8).digest()
            idx = int.from_bytes(h[:4], "little") % self.dim
            sign = 1.0 if h[4] & 1 else -1.0
            vec[idx] += sign * (1.0 if "_" not in f else 0.5)
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]


class OpenAIEmbedder:
    def __init__(self) -> None:
        s = get_settings()
        assert s.openai_api_key is not None
        self.model = s.openai_embedding_model
        self.dim = s.embedding_dim
        self._client = httpx.Client(
            base_url="https://api.openai.com/v1",
            headers={"Authorization": f"Bearer {s.openai_api_key.get_secret_value()}"},
            timeout=s.ai_timeout_seconds,
        )

    def embed(self, texts: list[str]) -> list[list[float]]:
        resp = self._client.post("/embeddings", json={"model": self.model, "input": texts, "dimensions": self.dim})
        resp.raise_for_status()
        return [item["embedding"] for item in resp.json()["data"]]


def get_embedder() -> Embedder:
    s = get_settings()
    if s.embedding_provider == "openai" and s.openai_api_key:
        return OpenAIEmbedder()
    return LocalHashEmbedder()


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)

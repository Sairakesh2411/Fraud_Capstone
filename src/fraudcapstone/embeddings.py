import hashlib
import math
import os
import re
from typing import Protocol

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class Embedder(Protocol):
    def embed(self, text: str) -> list[float]:
        """Return a vector representation for policy retrieval."""


class DeterministicHashEmbedder:
    """Offline-safe hashed embedding provider for the synthetic capstone corpus.

    This is not a semantic foundation-model embedding. It exists so local development and tests do
    not transmit banking-like data externally. Replace it with an approved embedding provider in a
    governed deployment.
    """

    def __init__(self, dimensions: int = 256) -> None:
        self.dimensions = dimensions

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for token in set(_TOKEN_RE.findall(text.lower())):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector))
        return [value / norm for value in vector] if norm else vector


class GeminiEmbedder:
    """Optional approved embedding endpoint, enabled explicitly through environment configuration."""

    def __init__(self, model: str = "gemini-embedding-001") -> None:
        from google import genai

        self.model = model
        self.client = genai.Client(api_key=os.environ.get("GOOGLE_API_KEY"))

    def embed(self, text: str) -> list[float]:
        response = self.client.models.embed_content(model=self.model, contents=text)
        embedding = response.embeddings[0]
        return list(embedding.values)


def build_embedder() -> Embedder:
    if os.getenv("FRAUDCAPSTONE_ENABLE_LLM", "").lower() == "true":
        return GeminiEmbedder(os.getenv("FRAUDCAPSTONE_EMBEDDING_MODEL", "gemini-embedding-001"))
    return DeterministicHashEmbedder()

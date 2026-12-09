"""Vendor-neutral embedding contracts for semantic memory."""
from __future__ import annotations

import json
import os
import urllib.request
import urllib.parse
import hashlib
from typing import List, Optional, Protocol


class EmbeddingProvider(Protocol):
    def embed(self, text: str) -> List[float]: ...


class OpenAICompatibleEmbeddingProvider:
    """Works with any OpenAI-compatible embedding endpoint, not one vendor."""
    def __init__(self, model: str, base_url: str, api_key: Optional[str] = None, api_key_env: str = "OPENAI_API_KEY"):
        self.model, self.base_url = model, base_url.rstrip("/")
        self.api_key = api_key or os.getenv(api_key_env, "")

    def embed(self, text: str) -> List[float]:
        if not self.api_key:
            raise RuntimeError("An embedding API key is required")
        if urllib.parse.urlparse(self.base_url).scheme.lower() not in ("http", "https"):
            raise ValueError(f"Invalid base_url scheme. Only http/https are allowed: {self.base_url}")
        request = urllib.request.Request(
            self.base_url + "/embeddings",
            data=json.dumps({"model": self.model, "input": text[:8000]}).encode(),
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            return list(json.loads(response.read())["data"][0]["embedding"])



class LocalHashEmbeddingProvider:
    """Offline 2048-dimensional fallback with CJK bigram support.

    A host should replace this with OpenAICompatibleEmbeddingProvider for model
    quality; the fallback guarantees the default standalone runtime never loses
    the vector write/recall data path (including Chinese/CJK text) when external
    embedding credentials are absent.
    """
    def __init__(self, dimensions: int = 2048):
        self.dimensions = dimensions

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        import re
        lowered = text.lower()
        tokens = re.findall(r"[a-z0-9_]+", lowered)
        # Split contiguous CJK runs into overlapping bigrams (plus unigrams for 1-char runs)
        for run in re.findall(r"[\u4e00-\u9fff\u3400-\u4dbf]+", lowered):
            if len(run) == 1:
                tokens.append(run)
            else:
                tokens.extend(run[i:i + 2] for i in range(len(run) - 1))
        return tokens

    def embed(self, text: str) -> List[float]:
        vector = [0.0] * self.dimensions
        for token in self._tokenize(text):
            index = int.from_bytes(hashlib.sha256(token.encode("utf-8")).digest()[:4], "big") % self.dimensions
            vector[index] += 1.0
        return vector

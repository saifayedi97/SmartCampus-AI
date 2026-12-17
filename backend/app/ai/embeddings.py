"""Embedding backends.

* ``hash`` (default): deterministic, dependency-free embeddings built from word
  unigrams/bigrams and character n-grams, hashed into a fixed 384-d space. The
  text is first normalised and expanded with canonical concepts (text.expand_query)
  so French, Derja and Arabizi queries land close to the French corpus.
* ``sentence-transformers``: a real multilingual encoder (384-d MiniLM by default).
"""

import hashlib
import math
from functools import lru_cache

from app.ai.text import basic_normalize, expand_query, tokens
from app.core.config import settings

_STOPWORDS = {
    "le", "la", "les", "de", "des", "du", "un", "une", "et", "en", "a", "au", "aux", "pour", "par", "sur", "dans", "est",
    "que", "qui", "quoi", "quel", "quelle", "quels", "quelles", "ce", "ces", "se", "sa", "son", "ses", "vos", "votre",
    "nous", "vous", "je", "il", "elle", "on", "the", "of", "and", "to", "in", "is", "mta3", "el", "fel", "w", "fi", "bech",
    "chnowa", "chniya", "c'est", "d'", "l'", "avec", "plus", "ou",
}


class HashEmbedder:
    def __init__(self, dim: int) -> None:
        self.dim = dim

    def _features(self, text: str) -> dict[str, float]:
        feats: dict[str, float] = {}
        toks = [t for t in tokens(expand_query(text)) if t not in _STOPWORDS]
        for t in toks:
            feats[f"w:{t}"] = feats.get(f"w:{t}", 0.0) + 1.0
            padded = f"#{t}#"
            for n in (3, 4):
                for i in range(len(padded) - n + 1):
                    key = f"c{n}:{padded[i:i + n]}"
                    feats[key] = feats.get(key, 0.0) + 0.35
        for a, b in zip(toks, toks[1:]):
            feats[f"b:{a}_{b}"] = feats.get(f"b:{a}_{b}", 0.0) + 0.7
        return feats

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for feat, weight in self._features(text).items():
            h = int.from_bytes(hashlib.blake2b(feat.encode(), digest_size=8).digest(), "little")
            idx = h % self.dim
            sign = 1.0 if (h >> 63) & 1 else -1.0
            vec[idx] += sign * (1.0 + math.log(weight))
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(t) for t in texts]


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str, dim: int) -> None:
        from sentence_transformers import SentenceTransformer  # optional dependency

        self.model = SentenceTransformer(model_name)
        self.dim = dim

    def embed(self, text: str) -> list[float]:
        return self.embed_many([text])[0]

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        vectors = self.model.encode([basic_normalize(t) for t in texts], normalize_embeddings=True)
        return [list(map(float, v[: self.dim])) for v in vectors]


@lru_cache(maxsize=1)
def get_embedder() -> HashEmbedder | SentenceTransformerEmbedder:
    if settings.embedding_backend == "sentence-transformers":
        try:
            return SentenceTransformerEmbedder(settings.embedding_model, settings.embedding_dim)
        except Exception:  # noqa: BLE001 - fall back to the offline embedder
            pass
    return HashEmbedder(settings.embedding_dim)


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))

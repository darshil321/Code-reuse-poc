"""A stand-in for the model, so that no download is needed."""

import hashlib

import numpy as np

from indexed.words.text import tokens
from meaning.specs import EMBEDDER


class FakeEmbedder:
    """A bag of words in hashed buckets: same words, same direction."""

    name, size = EMBEDDER.name, 256

    def embed(self, texts):
        out = np.zeros((len(texts), self.size), np.float32)
        for i, text in enumerate(texts):
            for word in tokens(text):
                out[i, int(hashlib.md5(word.encode()).hexdigest(), 16) % self.size] += 1
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)

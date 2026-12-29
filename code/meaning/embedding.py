"""From texts to vectors that can be compared."""

import numpy as np

from meaning import download
from meaning.specs import EMBEDDER

EMBED_BATCH = 4096


class Embedder:
    """Text to unit vectors; the dot product of two is their similarity."""

    def __init__(self, spec=EMBEDDER):
        weights, tokenizer = download.require(spec)
        from safetensors.numpy import load_file
        from tokenizers import Tokenizer

        self._vectors = load_file(weights)["embeddings"].astype(np.float32)
        self._tokenizer = Tokenizer.from_file(tokenizer)
        self._tokenizer.no_padding()
        self._tokenizer.no_truncation()
        self._unknown = self._tokenizer.token_to_id("[UNK]")
        self.name, self.size = spec.name, self._vectors.shape[1]

    def embed(self, texts):
        out = np.zeros((len(texts), self.size), np.float32)
        for start in range(0, len(texts), EMBED_BATCH):
            batch = self._tokenizer.encode_batch(texts[start : start + EMBED_BATCH], add_special_tokens=False)
            for offset, encoded in enumerate(batch):
                ids = [token for token in encoded.ids if token != self._unknown]
                if ids:
                    out[start + offset] = self._vectors[ids].mean(0)
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)

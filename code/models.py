"""The two small models behind the search. Both run on this machine; no code leaves it.

Embedder: one learned vector per token, averaged. Trained to put a request next to the code that answers
it, and fast enough to cover every function of a large repo in seconds. It does not read word order.
Reranker: a transformer that reads the request and one candidate together. Far slower, so it only
re-orders the first few results. The search works without it.

`python3 graph.py models` downloads them once from Hugging Face, at a fixed revision, and refuses a
file whose SHA-256 is not the one written here.
"""
import hashlib
import os
import tempfile
import threading
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np

FOLDER = Path(os.environ.get("CODE_GRAPH_MODELS", Path(__file__).resolve().parent / "models"))
DOWNLOAD_TIMEOUT = 60
RERANK_BATCH = 16
EMBED_BATCH = 4096


class ModelMissing(RuntimeError):
    """The model files are not on this machine."""


@dataclass(frozen=True)
class Spec:
    name: str
    repo: str
    revision: str
    files: tuple  # (path in the repo, sha256)

    def path(self, file):
        return FOLDER / self.name / os.path.basename(file)


EMBEDDER = Spec(
    name="potion-code-16M-v2",
    repo="minishlab/potion-code-16M-v2",
    revision="e9d2a44ca6a05ac6685f3b23709ea57eb7352d5b",
    files=(
        ("model.safetensors", "75cf7a6c2171b230ad19b1e7d8e0b1aee86da5a02af8e7cacedd9921d227623c"),
        ("tokenizer.json", "107bbdcbad4bff1d299b7a4c3a2fb17c52890688b7dd0e4c9deab79d3c4f3d45"),
    ),
)
RERANKER = Spec(
    name="gte-reranker-modernbert-base",
    repo="Alibaba-NLP/gte-reranker-modernbert-base",
    revision="f7481e6055501a30fb19d090657df9ec1f79ab2c",
    files=(
        ("onnx/model_int8.onnx", "ecc6a0ae67cee3d898167802383112d9185ca9250e07bd5d1fa65019b050179d"),
        ("tokenizer.json", "2aea6ff4701d063e7e029b6be695a1659f2caaa2ae4fb0e8b18285818271becd"),
    ),
)
RERANKER_MAX_TOKENS = 256
REQUEST_MAX_TOKENS = 160  # leaves room for the code


def installed(spec):
    return all(spec.path(file).exists() for file, _ in spec.files)


def download(spec):
    """Fetch what is missing. A file only gets its final name after its checksum is right."""
    for file, expected in spec.files:
        target = spec.path(file)
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://huggingface.co/{spec.repo}/resolve/{spec.revision}/{file}"
        digest = hashlib.sha256()
        handle, partial = tempfile.mkstemp(dir=target.parent, suffix=".part")
        try:
            with os.fdopen(handle, "wb") as out, urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT) as response:
                while chunk := response.read(1 << 20):
                    digest.update(chunk)
                    out.write(chunk)
            if digest.hexdigest() != expected:
                raise RuntimeError(f"{url}: checksum is {digest.hexdigest()}, expected {expected}")
            os.replace(partial, target)
        finally:
            if os.path.exists(partial):
                os.remove(partial)


def require(spec):
    if not installed(spec):
        raise ModelMissing(f"{spec.name} is not in {FOLDER}: run python3 graph.py models")
    return (str(spec.path(file)) for file, _ in spec.files)


class Embedder:
    """Text to unit vectors; the dot product of two is their similarity."""

    def __init__(self, spec=EMBEDDER):
        weights, tokenizer = require(spec)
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


class Reranker:
    """Scores (request, code) pairs, 0 to 1. Good for ordering; not a probability of being right."""

    def __init__(self, spec=RERANKER, threads=None):
        weights, tokenizer = require(spec)
        import onnxruntime
        from tokenizers import Tokenizer

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads or int(os.environ.get("CODE_GRAPH_THREADS") or max(1, (os.cpu_count() or 2) - 2))
        self._session = onnxruntime.InferenceSession(weights, options, providers=["CPUExecutionProvider"])
        self._inputs = {item.name for item in self._session.get_inputs()}
        self._uncut = Tokenizer.from_file(tokenizer)
        self._uncut.no_truncation()
        self._uncut.no_padding()  # the file pads by default, and padding would count as text
        self._tokenizer = Tokenizer.from_file(tokenizer)
        self._tokenizer.enable_truncation(RERANKER_MAX_TOKENS, strategy="only_second")
        self._tokenizer.no_padding()
        self._lock = threading.Lock()
        self._turn = threading.Lock()  # one uses all processor cores; several at once would only slow each other down

    def _shorten(self, request):
        """Only the code side is cut by the tokenizer, so a very long request has to be cut here."""
        offsets = self._uncut.encode(request, add_special_tokens=False).offsets
        return request[: offsets[REQUEST_MAX_TOKENS - 1][1]] if len(offsets) > REQUEST_MAX_TOKENS else request

    def score(self, request, passages, patience=-1):
        """One score per passage, or None when others were served for `patience` seconds and it is still not our turn."""
        if not passages:
            return np.zeros(0, np.float32)
        if not self._turn.acquire(timeout=patience):
            return None
        try:
            return self._score(request, passages)
        finally:
            self._turn.release()

    def _score(self, request, passages):
        with self._lock:
            request = self._shorten(request)
            encoded = self._tokenizer.encode_batch([(request, passage) for passage in passages])
        scores = np.zeros(len(encoded), np.float32)
        by_length = sorted(range(len(encoded)), key=lambda i: len(encoded[i].ids))  # little padding per batch
        for start in range(0, len(by_length), RERANK_BATCH):
            batch = by_length[start : start + RERANK_BATCH]
            width = max(len(encoded[i].ids) for i in batch)
            ids, mask = np.zeros((len(batch), width), np.int64), np.zeros((len(batch), width), np.int64)
            for row, i in enumerate(batch):
                size = len(encoded[i].ids)
                ids[row, :size], mask[row, :size] = encoded[i].ids, 1
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self._inputs:
                feed["token_type_ids"] = np.zeros_like(ids)
            scores[batch] = self._session.run(None, feed)[0].reshape(len(batch))
        return 1 / (1 + np.exp(-scores))


def load_reranker():
    """The reranker, or None when it was never downloaded. The caller must say which one it got."""
    try:
        return Reranker()
    except ModelMissing:
        return None

"""Read a request and its best candidates together, and say how well they fit."""

import os
import threading

import numpy as np

from meaning.batches import batches, feed
from meaning.download import require
from meaning.specs import RERANKER, ModelMissing

RERANKER_MAX_TOKENS = 256
REQUEST_MAX_TOKENS = 160  # leaves room for the code


def load_reranker():
    """The reranker, or None when it was never downloaded. The caller must say which one it got."""
    try:
        return Reranker()
    except ModelMissing:
        return None


class Reranker:
    """Scores (request, code) pairs, 0 to 1. Good for ordering; not a probability of being right."""

    def __init__(self, spec=RERANKER, threads=None):
        weights, tokenizer = require(spec)
        self._session = _session(weights, threads)
        self._inputs = {item.name for item in self._session.get_inputs()}
        self._uncut, self._tokenizer = _tokenizer(tokenizer), _tokenizer(tokenizer)
        self._uncut.no_truncation()
        self._tokenizer.enable_truncation(RERANKER_MAX_TOKENS, strategy="only_second")
        self._lock = threading.Lock()
        self._turn = threading.Lock()  # one uses all processor cores; several at once would only slow each other down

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
        for batch in batches(encoded):
            answer = self._session.run(None, feed(encoded, batch, self._inputs))
            scores[batch] = answer[0].reshape(len(batch))
        return 1 / (1 + np.exp(-scores))

    def _shorten(self, request):
        """Only the code side is cut by the tokenizer, so a very long request has to be cut here."""
        offsets = self._uncut.encode(request, add_special_tokens=False).offsets
        return request[: offsets[REQUEST_MAX_TOKENS - 1][1]] if len(offsets) > REQUEST_MAX_TOKENS else request


def _session(weights, threads):
    import onnxruntime

    options = onnxruntime.SessionOptions()
    spared = max(1, (os.cpu_count() or 2) - 2)
    options.intra_op_num_threads = threads or int(os.environ.get("CODE_GRAPH_THREADS") or spared)
    return onnxruntime.InferenceSession(weights, options, providers=["CPUExecutionProvider"])


def _tokenizer(file):
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(file)
    tokenizer.no_padding()  # the file pads by default, and padding would count as text
    return tokenizer

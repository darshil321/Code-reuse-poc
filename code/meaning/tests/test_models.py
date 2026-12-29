"""What the two models do."""

import threading

import pytest

from meaning import specs
from meaning.download import installed
from meaning.embedding import Embedder
from meaning.reranking import Reranker, load_reranker


def test_no_reranker_is_none_not_a_crash(monkeypatch, tmp_path):
    monkeypatch.setattr(specs, "FOLDER", tmp_path)
    assert load_reranker() is None


needs_models = pytest.mark.skipif(
    not (installed(specs.EMBEDDER) and installed(specs.RERANKER)), reason="models not downloaded"
)


@needs_models
def test_the_real_models_put_the_right_code_first():
    request = "give up on a slow promise after a deadline"
    right = "async function withTimeout(promise, ms) { return Promise.race([promise, rejectAfter(ms)]) }"
    wrong = "function formatPrice(amount, currency) { return new Intl.NumberFormat('en', {currency}).format(amount) }"
    vectors = Embedder().embed([request, right, wrong])
    assert vectors[0] @ vectors[1] > vectors[0] @ vectors[2]
    reranker = Reranker()
    first, second = reranker.score(request, [right, wrong])
    assert first > 0.7 > 0.4 > second  # with the request lost on the way, both came out near 0.8
    assert len(reranker.score(request, [])) == 0


@needs_models
def test_only_a_very_long_request_is_shortened():
    reranker = Reranker()
    request = "give up on a slow promise after a deadline"
    assert reranker._shorten(request) == request
    long = request + " please" * 400
    assert reranker._shorten(long).startswith(request) and len(reranker._shorten(long)) < len(long)
    assert len(reranker.score(long, ["function a() {}"])) == 1


def test_the_reranker_serves_one_at_a_time_and_does_not_keep_others_waiting(monkeypatch):
    """Without the turns, 24 questions at once took 44 seconds each."""
    reranker = object.__new__(Reranker)
    reranker._turn = threading.Lock()
    started, go_on, inside = threading.Event(), threading.Event(), []

    def slow(request, passages):
        inside.append(request)
        started.set()
        go_on.wait(5)
        return [1.0]

    monkeypatch.setattr(reranker, "_score", slow)
    first = threading.Thread(target=reranker.score, args=("first", ["x"]))
    first.start()
    assert started.wait(5)
    assert reranker.score("second", ["x"], patience=0.05) is None and inside == ["first"]
    go_on.set()
    first.join()
    assert reranker.score("third", ["x"], patience=0.05) == [1.0]

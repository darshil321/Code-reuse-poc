import hashlib
import io
import threading

import models
import pytest


@pytest.fixture
def spec(tmp_path, monkeypatch):
    monkeypatch.setattr(models, "FOLDER", tmp_path)
    return models.Spec("small", "owner/small", "abc", (("onnx/model.bin", hashlib.sha256(b"good").hexdigest()),))


def test_download_keeps_a_file_with_the_right_checksum(spec, monkeypatch):
    asked = []
    monkeypatch.setattr(models.urllib.request, "urlopen", lambda url, timeout: asked.append(url) or io.BytesIO(b"good"))
    assert not models.installed(spec)
    models.download(spec)
    models.download(spec)  # already there: no second request
    assert models.installed(spec) and asked == ["https://huggingface.co/owner/small/resolve/abc/onnx/model.bin"]


def test_download_refuses_a_wrong_checksum_and_leaves_nothing(spec, monkeypatch, tmp_path):
    monkeypatch.setattr(models.urllib.request, "urlopen", lambda url, timeout: io.BytesIO(b"tampered"))
    with pytest.raises(RuntimeError, match="checksum"):
        models.download(spec)
    assert not models.installed(spec) and not list((tmp_path / "small").iterdir())


def test_missing_models_are_named(spec):
    with pytest.raises(models.ModelMissing, match="graph.py models"):
        models.Embedder(spec)


def test_no_reranker_is_none_not_a_crash(monkeypatch, tmp_path):
    monkeypatch.setattr(models, "FOLDER", tmp_path)
    assert models.load_reranker() is None


needs_models = pytest.mark.skipif(
    not (models.installed(models.EMBEDDER) and models.installed(models.RERANKER)), reason="models not downloaded"
)


@needs_models
def test_the_real_models_put_the_right_code_first():
    request = "give up on a slow promise after a deadline"
    right = "async function withTimeout(promise, ms) { return Promise.race([promise, rejectAfter(ms)]) }"
    wrong = "function formatPrice(amount, currency) { return new Intl.NumberFormat('en', {currency}).format(amount) }"
    vectors = models.Embedder().embed([request, right, wrong])
    assert vectors[0] @ vectors[1] > vectors[0] @ vectors[2]
    reranker = models.Reranker()
    first, second = reranker.score(request, [right, wrong])
    assert first > 0.7 > 0.4 > second  # with the request lost on the way, both came out near 0.8
    assert len(reranker.score(request, [])) == 0


@needs_models
def test_only_a_very_long_request_is_shortened():
    reranker = models.Reranker()
    request = "give up on a slow promise after a deadline"
    assert reranker._shorten(request) == request
    long = request + " please" * 400
    assert reranker._shorten(long).startswith(request) and len(reranker._shorten(long)) < len(long)
    assert len(reranker.score(long, ["function a() {}"])) == 1


def test_the_reranker_serves_one_at_a_time_and_does_not_keep_others_waiting(monkeypatch):
    """Without the turns, 24 questions at once took 44 seconds each."""
    reranker = object.__new__(models.Reranker)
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

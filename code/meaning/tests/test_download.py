"""Getting the model files."""

import hashlib
import io
import urllib.request

import pytest

from meaning import specs
from meaning.download import download, installed
from meaning.embedding import Embedder


@pytest.fixture
def spec(tmp_path, monkeypatch):
    monkeypatch.setattr(specs, "FOLDER", tmp_path)
    return specs.Spec("small", "owner/small", "abc", (("onnx/model.bin", hashlib.sha256(b"good").hexdigest()),))


def test_download_keeps_a_file_with_the_right_checksum(spec, monkeypatch):
    asked = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda url, timeout: asked.append(url) or io.BytesIO(b"good"))
    assert not installed(spec)
    download(spec)
    download(spec)  # already there: no second request
    assert installed(spec) and asked == ["https://huggingface.co/owner/small/resolve/abc/onnx/model.bin"]


def test_download_refuses_a_wrong_checksum_and_leaves_nothing(spec, monkeypatch, tmp_path):
    monkeypatch.setattr(urllib.request, "urlopen", lambda url, timeout: io.BytesIO(b"tampered"))
    with pytest.raises(RuntimeError, match="checksum"):
        download(spec)
    assert not installed(spec) and not list((tmp_path / "small").iterdir())


def test_missing_models_are_named(spec):
    with pytest.raises(specs.ModelMissing, match="graph.py models"):
        Embedder(spec)

"""Each language: which functions and types are found, where, whether they are public, and with which comment."""

import pytest

from parse.extract import extract
from search.finder import Finder
from testing.indexing import index_repo
from testing.repos import make_repo
from testing.samples.phones import PHONES
from testing.samples.systems import SYSTEMS
from testing.samples.web import WEB
from testing.stand_ins.fake_embedder import FakeEmbedder

SAMPLES = {**PHONES, **WEB, **SYSTEMS}


@pytest.mark.parametrize("path", SAMPLES)
def test_functions_and_types(path):
    code, expected = SAMPLES[path]
    found = extract(path, code.encode())["syms"]
    assert [
        (s["kind"], s["name"], s["parent"], s["exported"], s["line"], s["end"], s["doc"]) for s in found
    ] == expected


def test_calls_are_read():
    called = [name for name, _, _ in extract("a.kt", b"fun a() { b(); x.c() }\n")["calls"]]
    assert called == ["b", "x.c"]


def test_every_new_language_goes_through_the_whole_pipeline(own_home, tmp_path):
    index_repo(make_repo(tmp_path / "repo", {path: code for path, (code, _) in SAMPLES.items()}), "mixed")
    finder = Finder(FakeEmbedder())
    for path, names, wanted in (
        ("x.kt", ["formatPrice"], "a.kt#formatPrice"),
        ("x.rs", ["formatPrice"], "a.rs#format_price"),
        ("x.sh", ["deployService"], "a.sh#deploy_service"),
        ("x.tf", ["uploads bucket"], "a.tf#aws_s3_bucket.uploads"),
    ):
        assert [hit["symbol"] for hit in finder.find("mixed", "x", file=path, names=names)][0] == wanted
    assert finder.show("mixed", "a.dart#formatPrice")[0]["code"].endswith("}")

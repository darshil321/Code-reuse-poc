"""graph.py models: get the two search models."""

import sys

from meaning import download
from meaning.specs import EMBEDDER, RERANKER


def fetch_models():
    for spec in (EMBEDDER, RERANKER):
        print(spec.name, "already here" if download.installed(spec) else "downloading", flush=True)
        download.download(spec)


def require_models():
    if not download.installed(EMBEDDER):
        sys.exit("the search models are missing: run python3 graph.py models")

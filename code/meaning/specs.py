"""Which models are used, and where their files are. Both come from Hugging Face at a fixed revision.

Embedder: one learned vector per token, averaged. Trained to put a request next to the code that answers
it, and fast enough to cover every function of a large repo in seconds. It does not read word order.
Reranker: a transformer that reads the request and one candidate together. Far slower, so it only
re-orders the first few results. The search works without it.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from settings import conf

FOLDER = Path(os.environ.get("CODE_GRAPH_MODELS", Path(conf.HERE) / "models"))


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

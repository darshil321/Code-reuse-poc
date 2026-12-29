"""A small real git repo, indexed by the real pipeline. Only the two models are replaced, so no download is needed."""
import hashlib
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pytest

CODE = Path(__file__).resolve().parents[2] / "code"
sys.path.insert(0, str(CODE))

import models  # noqa: E402  (found through the line above)

FILES = {
    "package.json": '{"name": "shop"}',
    "src/async/withTimeout.ts": """/** Stops waiting for a promise after a deadline. */
export async function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  let timer: any;
  const late = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new Error('timed out')), ms);
  });
  return Promise.race([promise, late]).finally(() => clearTimeout(timer));
}
""",
    "src/money/formatPrice.ts": """export function formatPrice(amount: number, currency: string): string {
  const formatter = new Intl.NumberFormat('en', { style: 'currency', currency });
  return formatter.format(amount);
}
""",
    "src/cart/total.ts": """import { formatPrice } from '../money/formatPrice';
import { withTimeout } from '../async/withTimeout';
export async function cartTotal(load: () => Promise<number>) {
  const amount = await withTimeout(load(), 500);
  return formatPrice(amount, 'EUR');
}
""",
    "src/cart/row.ts": """import { formatPrice } from '../money/formatPrice';
export function cartRow(amount: number) {
  return formatPrice(amount, 'EUR');
}
""",
    "tools/slug.py": '''def make_slug(title):
    """Turn a title into a URL part."""
    return "-".join(title.lower().split())
''',
}


class FakeEmbedder:
    """A bag of words in hashed buckets: same words, same direction."""

    name, size = models.EMBEDDER.name, 256  # graph.py re-indexes what another model wrote

    def embed(self, texts):
        from text import tokens

        out = np.zeros((len(texts), self.size), np.float32)
        for i, text in enumerate(texts):
            for word in tokens(text):
                out[i, int(hashlib.md5(word.encode()).hexdigest(), 16) % self.size] += 1
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def git(root, *arguments):
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    return subprocess.run(["git", "-C", str(root), *identity, *arguments], check=True, capture_output=True, text=True).stdout


def write(root, files):
    for path, content in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(content)


@contextmanager
def index_home(home):
    """Keep config, databases and vectors under `home`, for this process and the scripts it starts."""
    import conf

    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CODE_GRAPH_HOME", str(home))
        patch.setattr(conf, "DATA", str(home))
        patch.setattr(conf, "P", str(home / "config.json"))
        yield


def add(repo_root, name=None, failing=None):
    """graph.add with the real scan.py and build_db.py. `failing` names a script that breaks."""
    import build_vectors
    import graph

    run_script = graph.step

    def step(script, *arguments):
        if script == failing:
            raise subprocess.CalledProcessError(1, [sys.executable, script])
        if script == "build_vectors.py":
            build_vectors.build(*arguments)  # in this process, where the embedder is replaced
        else:
            run_script(script, *arguments)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(models, "Embedder", FakeEmbedder)
        patch.setattr(models, "installed", lambda spec: True)
        patch.setattr(graph, "step", step)
        graph.add(str(repo_root), name)


def make_repo(root, files):
    write(root, files)
    git(root, "init", "-q")
    git(root, "add", "-Af")
    git(root, "commit", "-qm", "first")
    return root


@pytest.fixture(scope="session")
def shop(tmp_path_factory):
    """(repo folder, home of the index)"""
    root, home = make_repo(tmp_path_factory.mktemp("shop"), FILES), tmp_path_factory.mktemp("home")
    with index_home(home):
        add(root, "shop")
        yield root, home


@pytest.fixture
def own_home(tmp_path):
    """An empty home for a test that indexes something itself. The folder does not exist yet."""
    with index_home(tmp_path / "home"):
        yield tmp_path / "home"


@pytest.fixture
def finder(shop):
    from finder import Finder

    return Finder(embedder=FakeEmbedder())

"""In how many functions of a project each word is used. All projects together tell how rare a word is."""

import json
import zlib

import numpy as np

from indexed.words.word_arrays import unpack
from settings import conf

SIDES = {"words": "field", "identifiers": "identifier"}


def packed_words(repo):
    """Compressed JSON: {side: {functions, length, used_in: {word: functions}}}"""
    with np.load(conf.vectors(repo)) as stored:
        counted = {side: _counted(unpack(name, stored)) for side, name in SIDES.items()}
    return zlib.compress(json.dumps(counted).encode())


def _counted(counts):
    used_in = np.bincount(counts.columns, minlength=len(counts.words)).tolist()
    return {
        "functions": len(counts.starts) - 1,
        "length": float(counts.values.sum()),
        "used_in": dict(zip(counts.words, used_in, strict=True)),
    }

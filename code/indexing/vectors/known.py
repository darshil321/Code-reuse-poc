"""Vectors of the index in use that can be taken over."""

import hashlib

import numpy as np

KEY_BYTES = 16


def text_key(row, made_by):
    """The same for two rows only if they are the same function in the same version of the same file, read by the same code."""
    parts = (made_by, row["path"], row["blob"], row["name"], row["parent"] or "")
    return hashlib.blake2b("\0".join(parts).encode("utf8", "surrogateescape"), digest_size=KEY_BYTES).digest()


def known_vectors(file, model_name):
    """({key: place}, about, code) of the index in use, or nothing when there is none that fits."""
    try:
        with np.load(file) as stored:
            if str(stored["model"]) == model_name:
                keys = stored["keys"].tobytes()
                places = {keys[i : i + KEY_BYTES]: i // KEY_BYTES for i in range(0, len(keys), KEY_BYTES)}
                return places, stored["about"], stored["code"]
    except Exception:  # missing, damaged or of an earlier version: all vectors are made again
        pass
    return {}, None, None

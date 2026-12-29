"""How rare each word is in all projects of the shared index."""

import json
import math
import threading
import zlib
from collections import Counter

from spanner.store.lookups import IDENTIFIERS, WORDS

SIDES = (WORDS, IDENTIFIERS)


class Corpus:
    def __init__(self):
        self._known, self._lock = {}, threading.Lock()  # {project: (build, its packed counts)}
        self._used_in = {side: Counter() for side in SIDES}
        self._functions, self._length = Counter(), Counter()

    def follow(self, builds, words_of):
        """builds: {project: build} as they are now. words_of(projects): their packed counts."""
        with self._lock:
            changed = [name for name, build in builds.items() if self._known.get(name, (None,))[0] != build]
            packed = words_of(changed) if changed else {}
            for name in [*changed, *(self._known.keys() - builds.keys())]:
                self._replace(name, builds.get(name), packed.get(name))

    def _replace(self, name, build, packed):
        _, old = self._known.pop(name, (None, None))
        if old:
            self._add(old, -1)
        if packed:
            self._add(packed, 1)
            self._known[name] = build, packed

    def _add(self, packed, sign):
        for side, counted in json.loads(zlib.decompress(packed)).items():
            self._functions[side] += sign * counted["functions"]
            self._length[side] += sign * counted["length"]
            self._used_in[side].update({word: sign * count for word, count in counted["used_in"].items()})

    def rarity(self, side, word):
        """The inverse document frequency; 0 for a word that no function uses."""
        used_in = self._used_in[side][word]
        return math.log(1 + (self._functions[side] - used_in + 0.5) / (used_in + 0.5)) if used_in > 0 else 0

    def mean_length(self, side):
        return max(self._length[side] / max(self._functions[side], 1), 1e-9)

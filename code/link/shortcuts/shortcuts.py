"""Shortcuts such as `@/lib/price` that a tsconfig.json or jsconfig.json defines."""

import os
import re

from link.paths import ancestors, inside
from link.shortcuts.tsconfig import NO_RULES, Configs

CONFIG = re.compile(r"^(tsconfig|jsconfig)([\w.-]*)\.json$")


class Shortcuts:
    def __init__(self, files, packages):
        self._files, self._configs = files, Configs(files, packages)
        self._paths = {}  # {folder: its configs}
        for path in sorted(files.paths, key=_main_config_first):
            if CONFIG.match(os.path.basename(path)):
                self._paths.setdefault(os.path.dirname(path), []).append(path)

    def find(self, folder, module):
        """(file or None, whether the module is written like a shortcut that a config defines)."""
        answers = [self._apply(rules, module) for rules in self._rules_for(folder)]
        return next((file for file, _ in answers if file), None), any(fits for _, fits in answers)

    def for_file(self, folder, path):
        """The ways to write a file as a shortcut, shortest first."""
        bare = re.sub(r"(/index)?(\.d)?\.\w+$", "", path)
        wild = [each for rules in self._rules_for(folder) for each in rules.wild.items() if each[0]]
        parts = [
            (before, after, target.partition("*"))
            for before, patterns in wild
            for after, targets in patterns
            for target in targets
        ]
        found = [
            f"{before}{bare[len(start) : len(bare) - len(end)]}{after}"
            for before, after, (start, _, end) in parts
            if bare.startswith(start) and bare.endswith(end)
        ]
        return sorted(found, key=len)

    def _rules_for(self, folder):
        """The nearest folder with a config that says anything about shortcuts decides, as it does for TypeScript: `@/env`
        that is missing in one app is not the `env` of another."""
        for place in ancestors(folder):
            rules = [rules for rules in map(self._configs.rules_of, self._paths.get(place, ())) if rules != NO_RULES]
            if rules:
                return rules
        return []

    def _apply(self, rules, module):
        fits = _fitting(rules, module)
        # the pattern that fits best decides; `*` stands for "anything", so it says nothing about the module
        targets, middle = fits[0] if fits else ((), "")
        best = self._files.first(target.replace("*", middle, 1) for target in targets)
        if best is None and rules.base is not None:
            best = self._files.find(inside(rules.base, module))
        return best, any(middle != module for _, middle in fits)


def _main_config_first(path):
    return os.path.basename(path) not in ("tsconfig.json", "jsconfig.json"), path


def _fitting(rules, module):
    """(files, what the * stands for) of every pattern that fits, the best one first."""
    fits = [(rules.exact[module], "")] if module in rules.exact else []
    for length in rules.lengths:
        for after, targets in rules.wild.get(module[:length], ()):
            if module.endswith(after) and len(module) >= length + len(after):
                fits.append((targets, module[length : len(module) - len(after)]))
    return fits

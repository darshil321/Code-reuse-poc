"""The answers that benchmark/run.py has saved."""

import json
import sys
from pathlib import Path


def load_run(folder):
    answers = {}
    for path in sorted(Path(folder).glob("*.json")):
        answers.update(json.loads(path.read_text()))
    if not answers:
        sys.exit(f"no results in {folder}")
    return answers


def questions_in_all(runs, split, mode):
    return sorted(set.intersection(*(_questions_in(answers, split, mode) for answers in runs.values())))


def _questions_in(answers, split, mode):
    return {i for i, answer in answers.items() if answer["split"] == split and mode in answer}

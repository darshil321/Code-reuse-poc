"""The questions with known answers.

  dev, test   12 and 38 questions from real commits (questions/questions.csv), search terms in blind_terms.json
  practice    64 written questions (questions/practice.json), only for setting weights
  devx_dev, devx_test    49 and 48 moments when a DevX developer began to use an existing function in a new place
                         (questions/devx.json)

Set weights on dev and practice. Look at test once, at the end.
"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FROM_COMMITS = ROOT / "questions" / "questions.csv"
TERMS = ROOT / "questions" / "blind_terms.json"
WRITTEN = (ROOT / "questions" / "practice.json", ROOT / "questions" / "devx.json")
SPLITS = ("practice", "dev", "test", "devx_dev", "devx_test")


def load_questions(repo=None, splits=("dev", "test")):
    questions = _questions_from_commits() + _written_questions()
    return [row for row in questions if row["split"] in splits and repo in (None, row["repo"])]


def _questions_from_commits():
    terms = json.loads(TERMS.read_text())
    with open(FROM_COMMITS, newline="") as handle:
        return [{**row, "terms": terms[row["id"]]} for row in csv.DictReader(handle)]


def _written_questions():
    return [row for file in WRITTEN if file.exists() for row in json.loads(file.read_text())]

#!/usr/bin/env python3
"""Ask the search that ships the questions with known answers, and keep the rank of every right answer.

It asks the same function that the MCP server and the runner use, so the number is what a user gets.

  python3 benchmark/run.py --repo sentry --split dev --out /tmp/ranks/new
  python3 benchmark/run.py --repo sentry --split dev --out /tmp/ranks/all --working-in shop
  python3 benchmark/report.py /tmp/ranks/old /tmp/ranks/new        compare saved runs

With --working-in, every indexed project is loaded and each question is asked twice more, as if somebody
working on that other project had asked it: "others_*" is the rank of the right function among all other
projects, "absent_*" the label given when the right function is taken out and nothing right is left.

Point --code at another copy of code/ to score that one. Indexes must exist first:
python3 code/graph.py add /path/to/sentry --name sentry (checked out at the indexed_commit in questions.csv).
"""

import argparse
import json
import sys
import time
from pathlib import Path

from asking import answer_question
from questions import ROOT, SPLITS, load_questions


def main():
    args = read_arguments()
    finder = load_finder(args)
    started = time.time()
    for repo in args.repo:
        answers = ask_all_questions(finder, repo, args)
        save(answers, repo, Path(args.out))
        print(repo, "questions", len(answers), "after", round(time.time() - started, 1), "s")


def read_arguments():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", nargs="+", required=True)
    parser.add_argument("--working-in", help="also ask every question from this other project")
    parser.add_argument("--out", required=True)
    parser.add_argument("--split", nargs="+", choices=SPLITS, default=["practice", "dev"])
    parser.add_argument("--code", default=str(ROOT / "code"))
    return parser.parse_args()


def load_finder(args):
    """The search of the copy in --code, as its server holds it."""
    sys.path.insert(0, str(Path(args.code).resolve()))
    from agent.server import follow, functions

    if args.working_in:
        follow.load_projects()
    return functions.finder()


def ask_all_questions(finder, repo, args):
    finder.index(repo)
    questions = load_questions(repo, args.split)
    return {question["id"]: answer_question(finder, question, args.working_in) for question in questions}


def save(answers, repo, folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{repo}.json").write_text(json.dumps(answers, indent=1))


if __name__ == "__main__":
    main()

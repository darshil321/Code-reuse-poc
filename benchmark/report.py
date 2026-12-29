#!/usr/bin/env python3
"""Compare saved runs of benchmark/run.py, on the questions that all of them have.

python3 benchmark/report.py /tmp/ranks/old /tmp/ranks/new [--each]
"""

import argparse
from pathlib import Path

from questions import SPLITS
from saved import load_run, questions_in_all
from tables import print_change, print_heading, print_run

MODES = ("todo_only", "with_terms", "others_todo_only", "others_with_terms")


def main():
    args = read_arguments()
    runs = load_run_of_each(args.folders)
    for split in SPLITS:
        for mode in MODES:
            compare(runs, split, mode)
    if args.each:
        print_every_question(runs)


def read_arguments():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folders", nargs="+")
    parser.add_argument("--each", action="store_true", help="also print the rank per question")
    return parser.parse_args()


def load_run_of_each(folders):
    return {Path(folder).name: load_run(folder) for folder in folders}


def compare(runs, split, mode):
    ids = questions_in_all(runs, split, mode)
    if not ids:
        return
    print_heading(split, mode, len(ids))
    for name, answers in runs.items():
        print_run(name, mode, [answers[i] for i in ids])
    if len(runs) > 1:
        first, *_, last = runs
        print_change(first, last, [runs[first][i][mode] for i in ids], [runs[last][i][mode] for i in ids])


def print_every_question(runs):
    for i in sorted(set.intersection(*map(set, runs.values()))):
        print(i, *(f"{name}={answers[i]['todo_only']}/{answers[i]['with_terms']}" for name, answers in runs.items()))


if __name__ == "__main__":
    main()

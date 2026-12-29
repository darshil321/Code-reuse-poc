#!/usr/bin/env python3
"""Score the search that ships, on questions with known answers.

  dev, test   12 and 38 questions from real commits (questions/questions.csv), search terms in blind_terms.json
  practice    64 written questions (questions/practice.json), only for setting weights
  devx_dev, devx_test    49 and 48 moments when a DevX developer began to use an existing function in a new place (questions/devx.json)

Set weights on dev and practice. Look at test once, at the end.

It calls server.find(), the same function the MCP server and the runner use, so the number
is what a user gets. Point --code at another copy of code/ to score an older version.

  python3 tests/benchmark.py run --repo sentry --split dev --out /tmp/ranks/new
  python3 tests/benchmark.py run --repo sentry --split dev --out /tmp/ranks/all --working-in shop
  python3 tests/benchmark.py report /tmp/ranks/old /tmp/ranks/new        compare saved runs

With --working-in, every indexed project is loaded and each question is asked twice more, as if somebody
working on that other project had asked it: "others_*" is the rank of the right function among all other
projects, "absent_*" the label given when the right function is taken out and nothing right is left.

Indexes must exist first: python3 code/graph.py add /path/to/sentry --name sentry
(checked out at the indexed_commit in questions.csv).
"""
import argparse
import csv
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "questions" / "questions.csv"
TERMS = ROOT / "questions" / "blind_terms.json"
WRITTEN = (ROOT / "questions" / "practice.json", ROOT / "questions" / "devx.json")
SPLITS = ("practice", "dev", "test", "devx_dev", "devx_test")
DEPTH = 200          # how far down the list a right answer is still looked for
MISSING = 9999
CUTS = (1, 3, 5, 10, 50, 200)


def load_questions(repo=None, splits=("dev", "test")):
    terms = json.loads(TERMS.read_text())
    with open(QUESTIONS, newline="") as handle:
        rows = [{**row, "terms": terms[row["id"]]} for row in csv.DictReader(handle)]
    rows += [row for file in WRITTEN if file.exists() for row in json.loads(file.read_text())]
    return [row for row in rows if row["split"] in splits and repo in (None, row["repo"])]


def right_answers(row):
    """'a or b' answers come with 'path:line or path:line'; any one of them counts."""
    paths = [part.strip().rsplit(":", 1)[0] for part in row["right_function_file"].split(" or ")]
    names = [part.strip() for part in row["right_function"].split(" or ")]
    return {(path, name) for path in paths for name in names}


def is_right(result, answers):
    """An answer kept under vendor/ is listed in the CSV by its import path, so the end of the path decides."""
    path, symbol = result["symbol"].split("#", 1)
    return any(f"/{path}".endswith(f"/{end}") and symbol.split(".")[-1] == name for end, name in answers)


def rank_of(results, answers):
    return next((place for place, result in enumerate(results, 1) if is_right(result, answers)), MISSING)


def ways_to_ask(row):
    terms = row["terms"]
    return {"todo_only": {}, "with_terms": {name: terms[name] for name in ("names", "phrases", "draft")}}


def ask(server, repo, row, extra, hide):
    started = time.time()
    found = server.find(repo, row["to_do"], file=row["file"], k=DEPTH, hide=hide, **extra)
    return found, round(time.time() - started, 3)


def answer_question(server, row, working_in):
    own = [(row["file"], row["hand_written_function"])] if row.get("hand_written_function") else []
    answer = {"split": row["split"]}
    for mode, extra in ways_to_ask(row).items():
        found, seconds = ask(server, row["repo"], row, extra, own)
        answer.update(outcome(mode, found, seconds, row))
        if working_in:
            elsewhere = {**extra, "scope": "others"}
            hide = [(row["repo"], *symbol) for symbol in own]
            found, seconds = ask(server, working_in, row, elsewhere, hide)
            answer.update(outcome(f"others_{mode}", found, seconds, row))
            # every spelling of the answer goes, also the copies of it
            right = [(hit["project"], *hit["symbol"].split("#")) for hit in found if is_right(hit, right_answers(row))]
            gone = [(project, path, symbol.split(".")[-1]) for project, path, symbol in right]
            found, _ = ask(server, working_in, row, elsewhere, hide + gone)
            answer[f"absent_{mode}_match"] = found[0]["match"] if found else None
    return answer


def outcome(mode, found, seconds, row):
    return {
        mode: rank_of(found, right_answers(row)),
        f"{mode}_seconds": seconds,
        f"{mode}_match": found[0].get("match") if found else None,
        f"{mode}_first": found[0].get("project", "") + ":" + found[0]["symbol"] if found else None,
    }


def run(args):
    sys.path.insert(0, str(Path(args.code).resolve()))
    import server  # the copy of server.py found in --code

    started = time.time()
    if args.working_in:
        server.load_projects()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for repo in args.repo:
        server.index(repo)
        ranks = {row["id"]: answer_question(server, row, args.working_in) for row in load_questions(repo, args.split)}
        (out / f"{repo}.json").write_text(json.dumps(ranks, indent=1))
        print(repo, "questions", len(ranks), "after", round(time.time() - started, 1), "s")


def load_run(folder):
    merged = {}
    for path in sorted(Path(folder).glob("*.json")):
        merged.update(json.loads(path.read_text()))
    if not merged:
        sys.exit(f"no results in {folder}")
    return merged


def paired_interval(old, new, cut, rounds=10_000, seed=7):
    """95% bootstrap interval for the change in 'right answer within cut', same questions in both runs."""
    gains = [(b <= cut) - (a <= cut) for a, b in zip(old, new)]
    pick = random.Random(seed)
    sums = sorted(sum(pick.choices(gains, k=len(gains))) for _ in range(rounds))
    return sums[int(rounds * 0.025)], sums[int(rounds * 0.975)]


def report_confidence(rows, mode):
    for label in ("strong", "likely", "weak"):
        first = [row[mode] == 1 for row in rows if row.get(f"{mode}_match") == label]
        if first:
            print(f"  first result called {label}: {len(first)}, right {sum(first)}")


def report_absent(rows, mode):
    labels = [row.get(f"absent_{mode.removeprefix('others_')}_match") for row in rows]
    if mode.startswith("others_") and any(labels):
        print("  with the right function taken out: " + ", ".join(f"{label} {labels.count(label)}" for label in ("strong", "likely", "weak")))


def report(args):
    runs = {Path(folder).name: load_run(folder) for folder in args.folders}
    for split in SPLITS:
        for mode in ("todo_only", "with_terms", "others_todo_only", "others_with_terms"):
            ids = sorted(set.intersection(*({i for i, r in ranks.items() if r["split"] == split and mode in r} for ranks in runs.values())))
            if not ids:
                continue
            print(f"\n{split}, {mode}, {len(ids)} questions\n{'':24s}" + "".join(f"{f'top{c}':>8s}" for c in CUTS) + "     MRR   sec")
            columns = {}
            for name, ranks in runs.items():
                values = columns[name] = [ranks[i][mode] for i in ids]
                reciprocal = sum(1 / v for v in values if v != MISSING) / len(values)
                seconds = sorted(ranks[i][f"{mode}_seconds"] for i in ids)[len(ids) // 2]
                print(f"{name:24s}" + "".join(f"{sum(v <= c for v in values):8d}" for c in CUTS) + f"{reciprocal:8.3f}{seconds:6.2f}")
                report_confidence([ranks[i] for i in ids], mode)
                report_absent([ranks[i] for i in ids], mode)
            names = list(columns)
            if len(names) > 1:
                low, high = paired_interval(columns[names[0]], columns[names[-1]], 5)
                change = sum(v <= 5 for v in columns[names[-1]]) - sum(v <= 5 for v in columns[names[0]])
                print(f"top5 change {names[0]} to {names[-1]}: {change:+d} (95% interval {low:+d} to {high:+d})")
    if args.each:
        for i in sorted(set.intersection(*map(set, runs.values()))):
            print(i, *(f"{name}={ranks[i]['todo_only']}/{ranks[i]['with_terms']}" for name, ranks in runs.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("run")
    one.add_argument("--repo", nargs="+", required=True)
    one.add_argument("--working-in", help="also ask every question from this other project")
    one.add_argument("--out", required=True)
    one.add_argument("--split", nargs="+", choices=SPLITS, default=["practice", "dev"])
    one.add_argument("--code", default=str(ROOT / "code"))
    many = commands.add_parser("report")
    many.add_argument("folders", nargs="+")
    many.add_argument("--each", action="store_true", help="also print the rank per question")
    args = parser.parse_args()
    {"run": run, "report": report}[args.command](args)


if __name__ == "__main__":
    main()

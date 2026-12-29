"""The printed comparison: how often the right answer is near the top."""

import random

from right import MISSING

CUTS = (1, 3, 5, 10, 50, 200)
LABELS = ("strong", "likely", "weak")


def print_heading(split, mode, count):
    print(f"\n{split}, {mode}, {count} questions")
    print(" " * 24 + "".join(f"{f'top{cut}':>8s}" for cut in CUTS) + "     MRR   sec")


def print_run(name, mode, answers):
    ranks = [answer[mode] for answer in answers]
    reciprocal = sum(1 / rank for rank in ranks if rank != MISSING) / len(ranks)
    seconds = sorted(answer[f"{mode}_seconds"] for answer in answers)[len(answers) // 2]
    print(f"{name:24s}" + "".join(f"{_within(ranks, cut):8d}" for cut in CUTS) + f"{reciprocal:8.3f}{seconds:6.2f}")
    _print_confidence(answers, mode)
    _print_absent(answers, mode)


def _print_confidence(answers, mode):
    for label in LABELS:
        first = [answer[mode] == 1 for answer in answers if answer.get(f"{mode}_match") == label]
        if first:
            print(f"  first result called {label}: {len(first)}, right {sum(first)}")


def _print_absent(answers, mode):
    labels = [answer.get(f"absent_{mode.removeprefix('others_')}_match") for answer in answers]
    if mode.startswith("others_") and any(labels):
        counts = ", ".join(f"{label} {labels.count(label)}" for label in LABELS)
        print(f"  with the right function taken out: {counts}")


def print_change(first, last, old, new):
    low, high = paired_interval(old, new, 5)
    change = _within(new, 5) - _within(old, 5)
    print(f"top5 change {first} to {last}: {change:+d} (95% interval {low:+d} to {high:+d})")


def paired_interval(old, new, cut, rounds=10_000, seed=7):
    """95% bootstrap interval for the change in 'right answer within cut', same questions in both runs."""
    gains = [(b <= cut) - (a <= cut) for a, b in zip(old, new)]
    pick = random.Random(seed)
    sums = sorted(sum(pick.choices(gains, k=len(gains))) for _ in range(rounds))
    return sums[int(rounds * 0.025)], sums[int(rounds * 0.975)]


def _within(ranks, cut):
    return sum(rank <= cut for rank in ranks)

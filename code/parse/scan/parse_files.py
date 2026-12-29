"""Parse many files, in several processes when it pays."""

import re
import subprocess
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

from parse.extract import extract
from parse.file_kinds import TEST, TEST_CASE
from parse.readable import readable

MAX_FILE_BYTES = 500_000
MAX_IDENTIFIER_CHARS = 3000
CHUNK = 300
FEW_FILES = 150  # starting processes takes longer than parsing these
IDENTIFIER = re.compile(r"[A-Za-z_]\w{2,}")
CRASHED = "the parser crashed"


def parse_all(root, files, processes, careful=False):
    """One record per file, in order. A file that takes the parser down with it is found by halving, and marked."""
    jobs = [(root, files[i : i + CHUNK]) for i in range(0, len(files), CHUNK)]
    if len(files) <= FEW_FILES and not careful:
        return [record for job in jobs for record in parse_chunk(job)]
    try:
        with ProcessPoolExecutor(processes) as pool:
            return [record for records in pool.map(parse_chunk, jobs) for record in records]
    except BrokenProcessPool:
        if len(files) == 1:
            return [{"path": files[0][0], "oid": files[0][1], "skipped": CRASHED}]
        half = len(files) // 2
        return parse_all(root, files[:half], processes, True) + parse_all(root, files[half:], processes, True)


def parse_chunk(job):
    root, files = job
    git_reader = subprocess.Popen(
        ["git", "-C", root, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )
    parsed = []
    for path, blob in files:
        git_reader.stdin.write(blob.encode() + b"\n")
        git_reader.stdin.flush()
        size = int(git_reader.stdout.readline().split()[2])
        content = git_reader.stdout.read(size)
        git_reader.stdout.read(1)
        parsed.append(parse(path, blob, content))
    git_reader.stdin.close()
    git_reader.wait()
    return parsed


def parse(path, blob, content):
    text = readable(path, content)  # line numbers and identifiers count in the readable text
    if len(text) > MAX_FILE_BYTES:
        return {"path": path, "oid": blob, "skipped": len(text)}
    try:
        found = extract(path, content)
    except Exception as problem:  # one odd file must not cost the project; the count is in the output
        return {"path": path, "oid": blob, "skipped": str(problem)}
    symbols = [{**symbol, "ids": _identifiers(text[symbol["b0"] : symbol["b1"]])} for symbol in found["syms"]]
    kind = {"is_test": bool(TEST.search(path)), "is_case": bool(TEST_CASE.search(path))}
    return {**found, "syms": symbols, "oid": blob, **kind}


def _identifiers(code):
    return " ".join(sorted(set(IDENTIFIER.findall(code.decode("utf8", "replace")))))[:MAX_IDENTIFIER_CHARS]

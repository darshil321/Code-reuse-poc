"""scan.py NAME COMMIT PROCESSES [careful]    parse every supported file of a repo at a commit, straight from git, no checkout needed.

A file that is the same as in the last scan is taken from there. The result does not depend on that: same files, same order.
careful: also when there is little to do, parse in other processes, so that a file that crashes the parser can be left out.
"""
import os
import pickle
import re
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

import conf
import extract
import version

MAX_FILE_BYTES = 500_000
MAX_IDENTIFIER_CHARS = 3000
CHUNK = 300
FEW_FILES = 150  # starting processes takes longer than parsing these
IDENTIFIER = re.compile(r"[A-Za-z_]\w{2,}")
SYMLINK = "120000"
CRASHED = "the parser crashed"


def git(root, *arguments, check=False):
    done = subprocess.run(["git", "-C", root, *arguments], stdout=subprocess.PIPE, stderr=None if check else subprocess.DEVNULL, check=check)
    return done.stdout.decode("utf8", "surrogateescape")


def own_vendor(root, commit):
    """The folder under vendor/ that belongs to the same organisation as the repo itself, going by its go.mod: k8s.io/kubernetes also owns vendor/k8s.io/."""
    module = re.search(r"^module\s+(\S+)", git(root, "show", f"{commit}:go.mod"), re.M)
    parts = module.group(1).split("/")[:-1] if module else []
    return "vendor/" + "/".join(parts) + "/" if parts and parts != ["github.com"] else None


def skipped_path(path, own):
    return bool(extract.SKIP.search(path.removeprefix("vendor/") if own and path.startswith(own) else path))


def list_files(root, commit):
    """(every file as (path, git id), the ones to parse, how many were left out as generated or foreign)."""
    everything, wanted, left_out, own = [], [], 0, own_vendor(root, commit)
    for line in git(root, "ls-tree", "-r", "-z", commit, check=True).split("\0")[:-1]:
        facts, path = line.split("\t", 1)
        mode, kind, blob = facts.split()
        if "\n" in path or not path.isprintable():
            continue  # cannot be asked for by name
        if kind != "blob":
            continue  # another repo, as a submodule
        everything.append((path, blob))
        if mode == SYMLINK or not extract.lang_of(path):
            continue
        if skipped_path(path, own):
            left_out += 1
        else:
            wanted.append((path, blob))
    return everything, wanted, left_out


def parse(path, blob, content):
    text = extract.languages.readable(path, content)  # line numbers and identifiers count in the readable text
    if len(text) > MAX_FILE_BYTES:
        return {"path": path, "oid": blob, "skipped": len(text)}
    try:
        found = extract.extract(path, content)
    except Exception as problem:  # one odd file must not cost the project; the count is in the output
        return {"path": path, "oid": blob, "skipped": str(problem)}
    symbols = [
        {**symbol, "ids": " ".join(sorted(set(IDENTIFIER.findall(text[symbol["b0"] : symbol["b1"]].decode("utf8", "replace")))))[:MAX_IDENTIFIER_CHARS]}
        for symbol in found["syms"]
    ]
    return {**found, "syms": symbols, "oid": blob, "is_test": bool(extract.TEST.search(path)), "is_case": bool(extract.TESTCASE.search(path))}


def parse_chunk(job):
    root, files = job
    git_reader = subprocess.Popen(["git", "-C", root, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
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


def stays_skipped(record):
    """Too large or deadly today is so tomorrow. Any other error may have been the machine's, so the file gets another try."""
    return isinstance(record["skipped"], int) or record["skipped"] == CRASHED


def known_files(target, reader):
    """{(path, git id): record} of the last scan; nothing when there is none that can be used."""
    try:
        with open(target, "rb") as handle:
            last = pickle.load(handle)
        records = last["files"] + [record for record in last["failed"] if stays_skipped(record)]
        return {(record["path"], record["oid"]): record for record in records} if last["parsed_by"] == reader else {}
    except Exception:  # missing, cut off or of an earlier version: everything is parsed again
        return {}


def scan(name, commit, processes, careful=False):
    root, target, reader = conf.root(name), conf.scan(name), version.reader()
    everything, wanted, left_out = list_files(root, commit)
    known = known_files(target, reader)
    fresh = parse_all(root, [file for file in wanted if file not in known], processes, careful)
    records = {**known, **{(record["path"], record["oid"]): record for record in fresh}}
    files = [records[file] for file in wanted]
    result = {
        "repo": name, "base": commit, "parsed_by": reader, "allpaths": everything, "excluded": left_out,
        "files": [record for record in files if "skipped" not in record], "failed": [record for record in files if "skipped" in record],
    }
    with open(target + ".part", "wb") as handle:
        pickle.dump(result, handle, pickle.HIGHEST_PROTOCOL)
    os.replace(target + ".part", target)
    return result, len(fresh)


def main():
    started = time.time()
    name, commit, processes = sys.argv[1], sys.argv[2], int(sys.argv[3])
    result, parsed = scan(name, commit, processes, "careful" in sys.argv[4:])
    print(name, commit[:9], "files", len(result["files"]), "of them read now", parsed, "excluded", result["excluded"],
          "failed", len(result["failed"]), "symbols", sum(len(f["syms"]) for f in result["files"]), round(time.time() - started, 1), "s")


if __name__ == "__main__":
    main()

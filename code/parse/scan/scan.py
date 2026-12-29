"""scan NAME COMMIT PROCESSES [careful]    parse every supported file of a repo at a commit, straight from git, no checkout needed.

A file that is the same as in the last scan is taken from there. The result does not depend on that: same files, same order.
careful: also when there is little to do, parse in other processes, so that a file that crashes the parser can be left out.
"""

import os
import pickle
import time

from parse.scan.file_list import list_files
from parse.scan.last_scan import known_files
from parse.scan.parse_files import parse_all
from settings import conf, version


def main(arguments):
    started = time.time()
    name, commit, processes, *how = arguments
    result, parsed = scan(name, commit, int(processes), "careful" in how)
    print(
        name,
        commit[:9],
        "files",
        len(result["files"]),
        "of them read now",
        parsed,
        "excluded",
        result["excluded"],
        "failed",
        len(result["failed"]),
        "symbols",
        sum(len(file["syms"]) for file in result["files"]),
        round(time.time() - started, 1),
        "s",
    )


def scan(name, commit, processes, careful=False):
    """(everything read from the repo, how many files were parsed now)"""
    root, target, reader = conf.root(name), conf.scan(name), version.reader()
    everything, wanted, left_out = list_files(root, commit)
    known = known_files(target, reader)
    fresh = parse_all(root, [file for file in wanted if file not in known], processes, careful)
    records = {**known, **{(record["path"], record["oid"]): record for record in fresh}}
    files = [records[file] for file in wanted]
    result = {
        "repo": name,
        "base": commit,
        "parsed_by": reader,
        "allpaths": everything,
        "excluded": left_out,
        "files": [record for record in files if "skipped" not in record],
        "failed": [record for record in files if "skipped" in record],
    }
    _save(result, target)
    return result, len(fresh)


def _save(result, target):
    with open(target + ".part", "wb") as handle:
        pickle.dump(result, handle, pickle.HIGHEST_PROTOCOL)
    os.replace(target + ".part", target)

"""What the last scan read, so that it is not read again."""

import pickle

from parse.scan.parse_files import CRASHED


def known_files(target, reader):
    """{(path, git id): record} of the last scan; nothing when there is none that can be used."""
    try:
        with open(target, "rb") as handle:
            last = pickle.load(handle)
        records = last["files"] + [record for record in last["failed"] if stays_skipped(record)]
        return {(record["path"], record["oid"]): record for record in records} if last["parsed_by"] == reader else {}
    except Exception:  # missing, cut off or of an earlier version: everything is parsed again
        return {}


def stays_skipped(record):
    """Too large or deadly today is so tomorrow. Any other error may have been the machine's, so the file gets another try."""
    return isinstance(record["skipped"], int) or record["skipped"] == CRASHED

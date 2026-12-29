"""The rules that keep this repo easy to read."""

from testing.place import CODE

LINES_PER_FILE, FILES_PER_FOLDER = 80, 10
PLACES = [CODE, CODE.parent / "benchmark"]


def code_files():
    for place in PLACES:
        yield from (path for path in place.rglob("*") if path.suffix in {".py", ".sql", ".mjs"})


def test_no_file_is_too_long():
    lengths = {str(path): len(path.read_text().splitlines()) for path in code_files()}
    assert {path: lines for path, lines in lengths.items() if lines > LINES_PER_FILE} == {}


def test_no_folder_is_too_full():
    folders = [path.parent for path in code_files()]
    assert {str(folder) for folder in folders if folders.count(folder) > FILES_PER_FOLDER} == set()

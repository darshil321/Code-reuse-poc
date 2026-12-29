"""The two texts of a function that become vectors: what it says it does, and its code."""

from indexed.words.text import words

VECTOR_DOC_CHARS = 300
VECTOR_SIGNATURE_CHARS = 200
VECTOR_CODE_CHARS = 2000


def about_text(row):
    return f"{words(row['name'])}. {row['doc'][:VECTOR_DOC_CHARS]}\n{row['signature'][:VECTOR_SIGNATURE_CHARS]}"


def code_texts(rows, source):
    """One text per row. The files are read one after the other."""
    code = {}
    for row in sorted(rows, key=lambda row: row["path"]):
        code[row["id"]] = source.code(row, limit=VECTOR_CODE_CHARS)  # a line is at least one character
    return [_code_text(row, code[row["id"]]) for row in rows]


def _code_text(row, code):
    return f"{row['doc'][:VECTOR_DOC_CHARS]}\n{code[:VECTOR_CODE_CHARS]}"

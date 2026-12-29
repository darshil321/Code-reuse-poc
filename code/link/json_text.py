"""Read JSON as people write it in config files."""

import json
import re

# A string or comment that never ends goes on to the end of the file: giving up on it and starting over at the next quote
# would take hours in a file made for that.
STRING = r'("(?:\\.|[^"\\])*+(?:"|\\?\Z))'
STRING_OR_COMMENT = re.compile(STRING + r"|//[^\n]*|/\*.*?(?:\*/|\Z)", re.S)
STRING_OR_LAST_COMMA = re.compile(STRING + r"|,(?=\s*+[}\]])", re.S)
MAX_CONFIG_CHARS = 1_000_000


def read_json(text):
    """A JSON object with the comments and trailing commas that tsconfig.json may have; {} when it is something else."""

    def keep_strings(match):
        return match.group(1) or ""

    if len(text) > MAX_CONFIG_CHARS:
        return {}
    try:
        value = json.loads(text)
    except (ValueError, RecursionError):
        plain = STRING_OR_COMMENT.sub(keep_strings, text.removeprefix("\ufeff"))
        try:
            value = json.loads(STRING_OR_LAST_COMMA.sub(keep_strings, plain))
        except (ValueError, RecursionError):
            return {}
    return value if isinstance(value, dict) else {}


def as_dict(value):
    return value if isinstance(value, dict) else {}


def as_texts(value):
    return (
        [text for text in value if isinstance(text, str)]
        if isinstance(value, list)
        else [value]
        if isinstance(value, str)
        else []
    )

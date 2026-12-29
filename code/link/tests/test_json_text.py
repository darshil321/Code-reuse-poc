"""JSON with comments."""

import time

import pytest

from link.json_text import read_json


def test_json_with_comments_and_trailing_commas():
    text = '\ufeff{\n // note\n "a": "http://x/*y*/", /* block\n */ "b": ["p/*", ], }'
    assert read_json(text) == {"a": "http://x/*y*/", "b": ["p/*"]}
    assert read_json("not json") == {} and read_json("[1]") == {}


@pytest.mark.parametrize(
    "text",
    [
        '"' + '\\"' * 200_000,
        "/*" * 200_000,
        '{"a": "' + "\\\\" * 200_000,
        "[" * 400_000,
        '{"a":' * 100_000,
        "," * 400_000,
        "," + " " * 400_000,
        "{" + '"' * 400_000,
        "x" * 3_000_000,
    ],
)
def test_a_config_made_to_cost_time_does_not(text):
    started = time.monotonic()
    assert read_json(text) == {} and read_json("// c\n" + text) == {} and time.monotonic() - started < 2

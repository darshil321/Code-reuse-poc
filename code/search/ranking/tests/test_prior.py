"""What counts before the request is looked at."""

import pytest

from search.ranking.prior import nearness, prior

ROW = {"users": 0, "exported": 1, "has_test": 0, "doc": "", "path": "src/a/b.ts"}


@pytest.mark.parametrize(
    "path, file, expected",
    [
        ("src/a/b.ts", "src/a/c.ts", 1),
        ("src/x/b.ts", "src/a/c.ts", 0.5),
        ("lib/b.ts", "src/a/c.ts", 0),
        ("lib/b.ts", "", 0),
    ],
)
def test_nearness(path, file, expected):
    assert nearness(path, file) == expected


def test_prior_prefers_used_exported_and_near():
    plain = prior(ROW, "other/x.ts")
    assert prior({**ROW, "users": 5}, "other/x.ts") > plain
    assert prior({**ROW, "exported": 0}, "other/x.ts") < plain
    assert prior(ROW, "src/a/x.ts") > plain

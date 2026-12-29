"""One question as one query."""

import re

import pytest

from spanner.store.lookups import CODE, IDENTIFIERS, WORDS, ByMeaning, ByName, ByWords, Scope

pytest.importorskip("google.cloud.spanner", reason="needs spanner/requirements.txt")
from spanner.store.question import Question  # noqa: E402

LOOKUPS = [
    ByWords("words", WORDS, {"retry": 2.5, "fetch": 1.0}),
    ByWords("code", IDENTIFIERS, {"signal": 3.0}),
    ByMeaning("request_code", CODE, [0.5, 0.25]),
    ByName("exact_name", ("withretry",)),
]


@pytest.mark.parametrize("approximate", [False, True])
@pytest.mark.parametrize("scope", [Scope("shop", (), "typescript"), Scope(None, ("shop", "secret"), None), Scope()])
def test_every_value_is_a_parameter(scope, approximate):
    question = Question(LOOKUPS, scope, approximate)
    used = set(re.findall(r"@([a-z_0-9]+)", question.sql))
    assert used == question.values.keys() == question.types.keys()
    assert not re.search(r"retry|fetch|signal'|shop|secret|typescript", question.sql)


def test_there_is_one_list_per_lookup():
    question = Question(LOOKUPS, Scope("shop"), False)
    assert question.sql.count("union all") == len(LOOKUPS) - 1
    assert [question.values[f"signal_{i}"] for i in range(4)] == ["words", "code", "request_code", "exact_name"]
    assert question.values["words_0"] == "retry OR fetch"


def test_in_one_repo_only_its_own_rows_are_read():
    question = Question(LOOKUPS[2:3], Scope("shop"), False)
    assert "starts_with(id, @beginning)" in question.sql and question.values["beginning"] == "shop:"


def test_over_all_repos_the_vector_index_is_used():
    """Spanner takes it only when the query is ordered by this one function and nothing else."""
    question = Question(LOOKUPS[2:3], Scope(None, ("secret",)), True)
    assert "force_index=functions_by_code" in question.sql
    assert re.search(r"order by approx_dot_product\([^)]*\) desc limit \d+\)", question.sql)
    assert question.values["without"] == ["secret"]

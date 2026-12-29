"""Finding functions in one project."""

from search.finder import Finder
from testing.indexing import index_repo
from testing.repos import make_repo
from testing.stand_ins.fake_embedder import FakeEmbedder

TIMEOUT = "src/async/withTimeout.ts#withTimeout"
PRICE = "src/money/formatPrice.ts#formatPrice"


def symbols(results):
    return [result["symbol"] for result in results]


def test_finds_by_agent_terms(finder):
    found = finder.find(
        "shop",
        "checkout must not hang",
        names=["promiseWithDeadline", "withTimeout"],
        phrases=["stop waiting for a promise after a deadline"],
        draft="Promise.race([promise, new Promise((_, reject) => setTimeout(reject, ms))])",
    )
    assert symbols(found)[0] == TIMEOUT
    assert found[0]["match"] == "strong" and all(result["match"] is None for result in found[1:])


def test_finds_by_the_request_alone_but_never_calls_it_strong(finder):
    found = finder.find("shop", "stop waiting for a promise after a deadline")
    assert symbols(found)[0] == TIMEOUT and found[0]["match"] == "weak"


def test_describes_a_result(finder):
    result = finder.find("shop", "format price", file="src/cart/other.ts", names=["formatPrice"])[0]
    assert result["symbol"] == PRICE and result["used_by_files"] == 2 and result["exported"]
    assert result["example_call"].startswith("src/cart/") and result["package"] == "shop"


def test_hidden_functions_and_other_languages_stay_out(finder):
    found = finder.find("shop", "format price", file="a.ts", names=["formatPrice", "makeSlug"], hide=[PRICE.split("#")])
    assert PRICE not in symbols(found) and not any("slug" in symbol for symbol in symbols(found))
    assert "tools/slug.py#make_slug" in symbols(finder.find("shop", "slug", file="a.py", names=["make_slug"]))


def test_a_question_that_matches_nothing(finder):
    assert finder.find("shop", "zzz", file="x.java", names=["qqq"]) == []


def test_blank_terms_count_as_no_terms(finder):
    assert finder.find("shop", "deadline promise", names=[" "], phrases=[""]) == finder.find("shop", "deadline promise")


def test_names_made_of_stop_words_are_told_apart(own_home, tmp_path):
    names = ["isString", "isNumber", "isNull", "toString"]
    index_repo(
        make_repo(
            tmp_path / "repo",
            {"guards.ts": "".join(f"export function {name}(x: any) {{\n  return x;\n}}\n" for name in names)},
        ),
        "g",
    )
    finder = Finder(FakeEmbedder())
    for name in names:
        assert symbols(finder.find("g", "guard", names=[name]))[0] == f"guards.ts#{name}"

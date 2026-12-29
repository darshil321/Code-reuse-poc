"""What a path says about a file: its language, and whether it is a test, foreign or generated."""

import re

from parse.table.languages import ENDINGS, LANGUAGES

# fmt: off
LANGUAGE_OF_ENDING = {
    ".ts": "ts", ".mts": "ts", ".cts": "ts", ".tsx": "tsx", ".js": "tsx", ".jsx": "tsx", ".mjs": "tsx",
    ".go": "go", ".py": "py", ".java": "java", ".ipynb": "py", ".vue": "ts", ".svelte": "ts", **ENDINGS,
}
FAMILY = {
    **{name: name for name in LANGUAGES}, "c": "cpp",
    "ts": "typescript", "tsx": "typescript", "go": "go", "py": "python", "java": "java",
}
# fmt: on
COMPONENTS = (".vue", ".svelte")  # the code is only a part of these files
FOREIGN_OR_GENERATED = re.compile(
    r"(^|/)(node_modules|vendor|third_party|dist|build/(?!lib)|\.yarn|__snapshots__|testdata|storybook-static)/|"
    r"(^|/)(Pods|DerivedData|\.dart_tool|\.terraform|\.ipynb_checkpoints)/|\.(g|freezed)\.dart$|\.Designer\.cs$|"
    r"\.min\.js$|\.pb\.go$|\.pb\.gw\.go$|zz_generated|_pb2(_grpc)?\.py|\.d\.ts$|\.gen\.(ts|go)$|_gen\.(ts|go)$|"
    r"\.generated\.|/generated/|/migrations/\d"
)
TEST = re.compile(
    r"(^|/)(tests?|__tests__|__mocks__|e2e|e2e-tests?|test_utils?|test-utils|testing|testutils?|fixtures|mocks?|"
    r"integration-tests|functional_tests|cypress|playwright|scout)(/|$)|"
    r"\.(test|spec|stories|story|cy|mock|mocks)\.[a-z]+$|_test\.go$|(^|/)test_[^/]*\.py$|_test\.py$|conftest\.py$|"
    r"Tests?\.(java|kt|php|cs|swift)$|_(spec|test)\.(rb|dart|rs)$|(^|/)(spec|\w+Tests)/|(^|/)test/"
)
TEST_CASE = re.compile(
    r"\.(test|spec|stories|story|cy)\.[a-z]+$|_test\.go$|(^|/)test_[^/]*\.py$|_test\.py$|"
    r"Tests?\.(java|kt|php|cs|swift)$|_(spec|test)\.(rb|dart|rs)$"
)


def family_of(path):
    """The language people would name, or None."""
    return FAMILY.get(language_of(path))


def language_of(path):
    """The grammar a file is read with, or None when it is not read."""
    ending = path.rfind(".")
    return LANGUAGE_OF_ENDING.get(path[ending:]) if ending > 0 else None

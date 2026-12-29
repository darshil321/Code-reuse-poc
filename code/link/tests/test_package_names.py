"""Two folders with one package name."""

import pytest

from link.package_names import from_outside, main_package


@pytest.mark.parametrize(
    "folders, wanted",
    [
        (["packages/ui"], "packages/ui"),
        (["examples/ui"], "examples/ui"),
        (["packages/ui", "examples/shop/ui"], "packages/ui"),
        (["", "packages/cli/template"], ""),
        (["packages/ui", "packages/ui/legacy"], "packages/ui"),
        (["packages/ui", "other/ui"], None),
        (["packages/ui", "packages/ui-2"], None),
        (["tests/a", "tests/b"], None),
    ],
)
def test_of_two_packages_with_one_name_the_real_one_counts(folders, wanted):
    assert main_package(folders) == main_package(folders[::-1]) == wanted


def test_a_stand_in_among_the_tests_is_not_the_package_from_npm():
    assert main_package(["test/fixtures/react"], comes_from_outside=True) is None
    assert main_package(["packages/ui", "test/fixtures/ui"], comes_from_outside=True) == "packages/ui"
    manifest = {
        "dependencies": {"react": "^19.0.0", "@acme/ui": "workspace:*", "own": "*"},
        "devDependencies": {"@acme/lint": "file:../lint", "vite": "7"},
        "peerDependencies": [],
    }
    assert from_outside(manifest) == {"react", "vite"}

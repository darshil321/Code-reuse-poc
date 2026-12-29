"""Another client's name is found in every spelling."""

import pytest

from bring.client_names import mentions


@pytest.mark.parametrize("project, lines", [("acme-shop", [1, 3]), ("web", []), ("zmz-web", [5, 7, 8])])
def test_names_of_the_other_client_are_found(project, lines):
    assert (
        mentions(
            "// Acme wants this\nconst a = 1\nconst url = 'acme-shop.com'\nconst web = 2\nconst zmzTheme = 1\nconst sezmzent = 1\nconst useZmz = 1\nconst isZMZShop = 1\n",
            project,
        )
        == lines
    )

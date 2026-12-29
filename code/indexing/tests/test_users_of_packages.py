"""Who uses a function, when two packages have the same name."""

import sqlite3

from settings import conf
from testing.indexing import index_repo
from testing.repos import make_repo


def test_users_go_to_the_real_package_not_to_an_example_of_the_same_name(own_home, tmp_path):
    ui = {
        f"{folder}/{file}": text
        for folder in ("packages/ui", "examples/ui")
        for file, text in (
            ("package.json", '{"name": "@acme/ui", "main": "index.ts"}'),
            ("index.ts", "export function button() { return 1; }\n"),
        )
    }
    index_repo(
        make_repo(
            tmp_path / "web",
            {**ui, "app/page.ts": "import { button } from '@acme/ui';\nexport const page = () => button();\n"},
        ),
        "web",
    )
    with sqlite3.connect(conf.db("web")) as connection:
        users = dict(connection.execute("select path,users from symbol where name='button'"))
    assert users == {"packages/ui/index.ts": 1, "examples/ui/index.ts": 0}


def test_a_stand_in_for_react_gets_no_users(own_home, tmp_path):
    files = {
        "package.json": '{"name": "web", "dependencies": {"react": "^19.0.0"}}',
        "test/fixtures/react/package.json": '{"name": "react"}',
        "test/fixtures/react/index.js": "exports.useState = function () {};\n",
        "src/c.tsx": "import { useState } from 'react';\nexport const Counter = () => useState(0);\n",
    }
    index_repo(make_repo(tmp_path / "web", files), "web")
    with sqlite3.connect(conf.db("web")) as connection:
        assert connection.execute("select users from symbol where name='useState'").fetchall() == [(0,)]

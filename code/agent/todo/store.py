"""Where the to-dos are kept, and what happened to them."""

import json
import os
import sqlite3
import sys
import time

from settings import conf

DATABASE = os.environ.get("TODO_DB", os.path.join(conf.HERE, "todo.db"))
SESSION = os.environ.get("TODO_SESSION", "s?")
MAX_DETAIL = 2000
TABLES = """
create table if not exists todo(id text primary key, ord int, repo text, repo_path text, work_file text, orig_file text,
    title text, status text default 'open', must_call text, no_match_reason text, test_command text, hide text,
    tries int default 0, sessions text default '[]', found text, updated text);
create table if not exists log(at text, session text, id text, event text, detail text);
"""


class Store:
    def __init__(self):
        self._connection = sqlite3.connect(DATABASE)
        self._connection.row_factory = sqlite3.Row
        self._connection.executescript(TABLES)

    def add(self, **values):
        """A new to-do at the end of the list."""
        columns = ",".join(values)
        places = ",".join("?" * len(values))
        last = "(select coalesce(max(ord),0)+1 from todo)"
        with self._connection as connection:
            connection.execute(f"insert into todo({columns},ord) values({places},{last})", tuple(values.values()))

    def all(self):
        return self._connection.execute("select * from todo order by ord").fetchall()

    def next(self):
        """A to-do that was started comes before one that was not. None when all are done."""
        started_first = "select * from todo where status!='done' order by status='open',ord limit 1"
        return self._connection.execute(started_first).fetchone()

    def get(self, todo_id):
        todo = self._connection.execute("select * from todo where id=?", (todo_id,)).fetchone()
        return todo or sys.exit("no such to-do")

    def handed_out(self, todo_id):
        """The to-do, if this session got it from `todo.py next`."""
        todo = self.get(todo_id)
        if SESSION not in json.loads(todo["sessions"]) or todo["status"] == "open":
            sys.exit(f"{todo_id} was not handed to this session: run todo.py next first")
        return todo

    def update(self, todo_id, event, detail="", **values):
        """Change a to-do, and write down why."""
        now, changed = time.strftime("%F %T"), ",".join(f"{column}=?" for column in values)
        with self._connection as connection:
            connection.execute(f"update todo set {changed},updated=? where id=?", (*values.values(), now, todo_id))
            entry = now, SESSION, todo_id, event, str(detail)[:MAX_DETAIL]
            connection.execute("insert into log values(?,?,?,?,?)", entry)

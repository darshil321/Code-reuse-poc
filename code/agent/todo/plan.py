"""Fill the list of to-dos, hand them out and show where they are."""

import json
import os
import shlex
import sys

from agent.todo.store import DATABASE, SESSION
from projects.discover import checkout


def add(todos, args):
    root = checkout(args.repo, os.getcwd())
    if not root:
        sys.exit(f"only a copy of {args.repo} without files is indexed: run this inside your own clone of it")
    work_file = os.path.join(root, args.file)
    test = f"cd {shlex.quote(root)} && ({args.test})" if args.test else ""
    todos.add(
        id=args.id,
        repo=args.repo,
        repo_path=args.file,
        work_file=work_file,
        orig_file=_keep_original(work_file, args.id),
        title=args.title,
        test_command=test,
        hide="[]",
    )
    print("added", args.id)


def _keep_original(work_file, todo_id):
    """A copy of the file as it is now, to compare with at the end."""
    kept = f"{os.path.abspath(DATABASE)}.orig/{todo_id}/{os.path.basename(work_file)}"
    os.makedirs(os.path.dirname(kept), exist_ok=True)
    text = ""
    if os.path.exists(work_file):
        with open(work_file) as handle:
            text = handle.read()
    with open(kept, "w") as handle:
        handle.write(text)
    return kept


def hand_out(todos, args):
    todo = todos.next()
    if not todo:
        print("ALL DONE")
        return
    sessions = list(dict.fromkeys([*json.loads(todo["sessions"]), SESSION]))
    status = "started" if todo["status"] == "open" else todo["status"]
    todos.update(todo["id"], "next", sessions=json.dumps(sessions), status=status)
    print(_described(todo))


def _described(todo):
    reason, locked = todo["no_match_reason"], todo["must_call"]
    search = f"todo.py find {todo['id']} --names ... --phrases ..."
    return "\n".join(
        [
            f"TO-DO {todo['id']}  status {todo['status']}",
            todo["title"],
            f"File to edit: {todo['work_file']} ({todo['repo_path']} in {todo['repo']}).",
            *([f"Already locked to: {locked}"] if locked else []),
            *([f"Already recorded that nothing fits: {reason}"] if reason else []),
            f"Next step: {'write the code, then: todo.py submit ' + todo['id'] if locked or reason else search}",
        ]
    )


def show_all(todos, args):
    for todo in todos.all():
        reason = todo["no_match_reason"]
        outcome = todo["must_call"] or (f"own code: {reason[:60]}" if reason else "-")
        print(todo["id"], todo["status"], "tries", todo["tries"], "sessions", todo["sessions"], "->", outcome)

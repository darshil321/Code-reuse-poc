"""Search what already exists, and commit to one function or say why none fits."""

import json
import sys

from tools import client
from tools.texts.search import find_elsewhere, show

RESULTS, SHORTEST_REASON = 10, 60


def find(todos, args):
    todo = todos.handed_out(args.id)
    if not args.names or not args.phrases:
        sys.exit("give 4 to 6 generic --names and 2 or 3 --phrases for the general job, not this feature's own words")
    question = {
        "todo": todo["title"],
        "file": todo["repo_path"],
        "names": args.names.split(","),
        "phrases": args.phrases.split("|"),
    }
    found = client.call("find", repo=todo["repo"], **question, hide=json.loads(todo["hide"]), k=RESULTS)
    symbols = json.dumps([result["symbol"] for result in found])
    todos.update(args.id, "find", f"{args.names} || {args.phrases}", found=symbols)
    print(show(found))
    print("\n" + find_elsewhere(todo["repo"], **question))


def show_code(todos, args):
    for row in client.call("show", repo=todos.get(args.id)["repo"], symbol=args.symbol):
        print(f"{row['path']}:{row['line']}\n{row['code']}")


def lock(todos, args):
    todo = todos.handed_out(args.id)
    _require_search(todo)
    if not client.call("show", repo=todo["repo"], symbol=args.symbol):
        sys.exit("that symbol is not in the index: use the exact path#name")
    if args.symbol.split("#") in json.loads(todo["hide"]):
        sys.exit("that is the function you are asked to write")
    todos.update(args.id, "lock", args.symbol, must_call=args.symbol, no_match_reason=None, status="locked")
    print("locked. Write the code, then: todo.py submit", args.id)


def say_none_fits(todos, args):
    _require_search(todos.get(args.id))
    if len(args.why) < SHORTEST_REASON:
        sys.exit("say for each of the top 5 candidates why it cannot do the job, even wrapped")
    todos.update(args.id, "none", args.why, must_call=None, no_match_reason=args.why, status="locked")
    print("recorded. Write the code, then: todo.py submit", args.id)


def _require_search(todo):
    if not todo["found"]:
        sys.exit("run find first")

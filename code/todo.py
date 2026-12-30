#!/usr/bin/env python3
"""To-do runner. State lives in a SQLite file, not in the chat. One to-do at a time; only the runner can mark one done.
todo.py add ID --repo R --file path/in/repo --title "what to build" [--test "command"]
todo.py next                          next open to-do, with what has to be built and the file to edit
todo.py find ID --names a,b --phrases "x|y"   search what already exists (required before a lock)
todo.py show ID path#name             read a candidate's code
todo.py lock ID path#name             commit to reusing it
todo.py none ID --why "..."           say that no candidate fits, with a reason for each of the top 5
todo.py submit ID                     run the checks; done only if they pass
todo.py status"""

import sys

from settings.conf import UnknownRepo
from tools.client import ServerError
from tools.todo import choose, plan
from tools.todo.arguments import parse_arguments
from tools.todo.store import Store
from tools.todo.submit import submit

COMMANDS = {
    "add": plan.add,
    "next": plan.hand_out,
    "find": choose.find,
    "show": choose.show_code,
    "lock": choose.lock,
    "none": choose.say_none_fits,
    "submit": submit,
    "status": plan.show_all,
}


def main():
    args = parse_arguments(__doc__)
    if args.command in COMMANDS:
        COMMANDS[args.command](Store(), args)


if __name__ == "__main__":
    try:
        main()
    except (ServerError, UnknownRepo) as problem:
        sys.exit(str(problem))

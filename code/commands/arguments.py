"""What can be typed after graph.py."""

import argparse

from commands.upkeep.watch import EVERY, SHORTEST

COMMANDS = ("models", "add", "sync", "watch", "follow", "unfollow", "private", "share", "remove", "list", "stats")
WITHOUT_ARGUMENT = ("models", "list")
TAKE_A_FOLDER = ("add", "sync", "watch", "follow")


def parse_arguments(description):
    parser = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("what", nargs="?")
    parser.add_argument("--name")
    parser.add_argument("--github", metavar="ORG")
    parser.add_argument("--owner", help="with sync FOLDER: only repos cloned from this GitHub owner")
    parser.add_argument(
        "--every", type=int, default=EVERY, metavar="SECONDS", help="with watch: how often to look for new commits"
    )
    args = parser.parse_args()
    _check(parser, args)
    return args


def _check(parser, args):
    can_do_without = args.command in WITHOUT_ARGUMENT or (args.command in ("sync", "watch") and args.github)
    if not args.what and not can_do_without:
        parser.error(f"{args.command} needs {'a folder' if args.command in TAKE_A_FOLDER else 'a name'}")
    if args.every < SHORTEST:
        parser.error(f"--every must be at least {SHORTEST} seconds")

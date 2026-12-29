"""What can be typed after todo.py."""

import argparse


def parse_arguments(description):
    parser = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command")
    parser.add_argument("id", nargs="?")
    parser.add_argument("symbol", nargs="?")
    for text in ("--names", "--phrases", "--why", "--test"):
        parser.add_argument(text, default="")
    for value in ("--repo", "--file", "--title"):
        parser.add_argument(value)
    return parser.parse_args()

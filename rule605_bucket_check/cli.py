import sys
from typing import List

from .checks import classify_line, due_lines, parse_month
from .model import InputError, parse_orders
from .rules import MAX_BYTES, NOTE_USAGE


def read(path: str) -> bytes:
    try:
        if path == "-":
            data: bytes = sys.stdin.buffer.read(MAX_BYTES + 1)
        else:
            with open(path, "rb") as fh:
                data = fh.read(MAX_BYTES + 1)
    except OSError:
        raise InputError("cannot read input")
    return data


def fail(lines: List[str]) -> int:
    sys.stderr.write("".join(x + chr(10) for x in lines))
    return 2


def classify(path: str) -> int:
    try:
        orders, errors = parse_orders(read(path))
    except InputError as exc:
        return fail(["error: classify: %s" % exc])
    if errors:
        return fail(["error: " + e for e in errors])
    sys.stdout.write("".join(classify_line(o) + chr(10) for o in orders))
    return 0


def due(text: str) -> int:
    try:
        year, month = parse_month(text)
    except ValueError as exc:
        return fail(["error: --month: %s" % exc])
    sys.stdout.write("".join(x + chr(10) for x in due_lines(year, month)))
    return 0


def main(argv: List[str]) -> int:
    if len(argv) == 2 and argv[0] == "classify" and argv[1] != "" and not argv[1].startswith("--"):
        return classify(argv[1])
    if len(argv) == 3 and argv[0] == "due" and argv[1] == "--month":
        return due(argv[2])
    return fail([NOTE_USAGE])


def main_cli() -> int:
    """Console-script entry point: run main() on the process arguments."""
    return main(sys.argv[1:])

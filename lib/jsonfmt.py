"""The repo's JSON layout: two-space indents, and a coordinate (an array of 2 or 3 numbers: a
square, a corner, an offset) on one line, since it's one value; any other array has an item per
line (Joseph, PRs #14 and #17). ./lint.sh json checks every JSON file with it, and the scripts
that write JSON files use dumps() so what they write passes.

    python3 lib/jsonfmt.py FILE...           rewrite the files in this layout
    python3 lib/jsonfmt.py --check FILE...   list the files not in this layout (fails if any)
"""

import json
import sys
import typing

if typing.TYPE_CHECKING:
    import lib.settings

WIDTH = 100


def _is_coordinate(value: list["lib.settings.JsonValue"]) -> bool:
    """True for a list of 2 or 3 numbers (null and true/false count as numbers here)."""
    return len(value) in (2, 3) and all(
        item is None or isinstance(item, (int, float)) for item in value
    )


def _layout(value: "lib.settings.JsonValue", indent: int, used: int) -> str:
    """value as text at this indent; `used` is how much of its first line comes before it."""
    pad = " " * (indent + 2)
    if isinstance(value, dict) and value:
        items = []
        for key, item in value.items():
            head = pad + json.dumps(key, ensure_ascii=False) + ": "
            items.append(head + _layout(item, indent + 2, len(head)))
        return "{\n" + ",\n".join(items) + "\n" + " " * indent + "}"
    if isinstance(value, list) and value:
        if _is_coordinate(value):
            one_line = "[" + ", ".join(json.dumps(item) for item in value) + "]"
            if used + len(one_line) + 1 <= WIDTH:   # +1 for a comma after it
                return one_line
        items = [pad + _layout(item, indent + 2, len(pad)) for item in value]
        return "[\n" + ",\n".join(items) + "\n" + " " * indent + "]"
    return json.dumps(value, ensure_ascii=False)


def dumps(value: "lib.settings.JsonValue") -> str:
    """value as JSON text in the repo's layout, ending in a newline."""
    return _layout(value, 0, 0) + "\n"


def main(args: list[str]) -> int:
    """Rewrite the files, or with --check list the ones not in the layout. Returns the exit code."""
    check = "--check" in args
    files = [arg for arg in args if arg != "--check"]
    status = 0
    for path in files:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        wanted = dumps(json.loads(text))
        if text == wanted:
            continue
        if check:
            print(f"{path}: not in the repo's JSON layout (python3 lib/jsonfmt.py {path})")
            status = 1
        else:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(wanted)
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

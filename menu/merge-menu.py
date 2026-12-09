"""Add Vitro's rows to the user's Omarchy menu file, or take them out again.

Usage: python3 -I merge-menu.py add <vitro-menu.jsonc> <omarchy-menu.jsonc>
       python3 -I merge-menu.py remove <omarchy-menu.jsonc>

The rows sit in a marked block at the end of the file. Everything else in the
file stays as it is.
"""
import re
import sys
from pathlib import Path

BEGIN = "  // >>> vitro (written by the Vitro installer, do not edit this block)"
END = "  // <<< vitro"
BLOCK = re.compile(r"\n?" + re.escape(BEGIN) + r".*?" + re.escape(END) + r"[ \t]*", re.S)


def code_positions(text):
    """Where each character sits that is not white space, a comment or inside a string."""
    found, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            found.append(i)
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif text.startswith("//", i):
            i = text.find("\n", i)
            if i < 0:
                break
        elif text.startswith("/*", i):
            i = text.find("*/", i)
            if i < 0:
                break
            i += 1
        elif not c.isspace():
            found.append(i)
        i += 1
    return found


def last_two(text):
    """The closing brace of the menu object and the code character before it."""
    found = code_positions(text)
    if len(found) < 2 or text[found[-1]] != "}":
        sys.exit("The menu file is not a JSON object. Nothing was changed.")
    return found[-1], found[-2]


def rows_of(source):
    lines = Path(source).read_text(encoding="utf-8").splitlines()
    return lines[lines.index("{") + 1 : lines.index("}")]


def add(source, target):
    target = Path(target)
    text = target.read_text(encoding="utf-8") if target.exists() else "{\n}\n"
    text = BLOCK.sub("", text)
    close, before = last_two(text)
    block = "\n".join([BEGIN, *rows_of(source), END]) + "\n"
    head = text[:close].rstrip("\n") + "\n"
    text = head + block + text[close:]
    if text[before] not in "{,":
        text = text[: before + 1] + "," + text[before + 1 :]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def remove(target):
    target = Path(target)
    if not target.exists():
        return
    text = target.read_text(encoding="utf-8")
    if BEGIN not in text:
        return
    text = BLOCK.sub("", text)
    _, before = last_two(text)
    if text[before] == ",":
        text = text[:before] + text[before + 1 :]
    target.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "add":
        add(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 3 and sys.argv[1] == "remove":
        remove(sys.argv[2])
    else:
        sys.exit(__doc__)

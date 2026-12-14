#!/usr/bin/env python3
"""Check Dir/LR and Dir/RL marks in a lexc file.

Makefile.am builds the generator lexc with `grep -v 'Dir/LR'` and the
analyzer lexc with `grep -v 'Dir/RL'`: the string is searched anywhere in
the line, comments included. A stray "Dir/RL" in the comment of a Dir/LR
line therefore removes that line from both transducers.

This check fails (exit 1) if a line
  - contains Dir/LR or Dir/RL more than once (both counted together), or
  - contains it not as a mark: a mark is "! Dir/LR" or "! Dir/RL" inside the
    comment of an entry line, followed by a space, "!" or end of line.
    Commented-out entries ("!колледж:колледж N5 ; ! Dir/LR") are allowed.

Usage: python3 scripts/check_dir_marks.py [apertium-tyv.tyv.lexc]
"""
import re
import sys

DIR = re.compile(r"Dir/(?:LR|RL)")
MARK = re.compile(r"!\s*Dir/(?:LR|RL)(?=\s|!|$)")


def comment_start(line):
    """Index of the first unescaped '!' (lexc comment), or -1."""
    i = 0
    while i < len(line):
        c = line[i]
        if c == "%":
            i += 2
            continue
        if c == "!":
            return i
        i += 1
    return -1


def check(path):
    errors = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.rstrip("\n")
            hits = DIR.findall(line)
            if not hits:
                continue
            if len(hits) > 1:
                errors.append((n, f"Dir/ occurs {len(hits)} times", line))
                continue
            # a commented-out entry ("!колледж:колледж N5 ; ! Dir/LR") keeps
            # its mark: check the entry itself
            body = line.lstrip()
            while body.startswith("!") and ";" in body.split("!")[1]:
                body = body[1:]
            line = body
            c = comment_start(line)
            m = MARK.search(line)
            if c < 0 or m is None or m.start() < c:
                errors.append((n, "Dir/ is not written as a mark \"! Dir/XX\" in the comment", line))
            elif not line[:c].strip():
                errors.append((n, "Dir/ mark on a line without a lexc entry", line))
    return errors


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "apertium-tyv.tyv.lexc"
    errors = check(path)
    for n, msg, line in errors:
        print(f"{path}:{n}: {msg}\n    {line}", file=sys.stderr)
    if errors:
        print(f"check_dir_marks: {len(errors)} errors", file=sys.stderr)
        return 1
    print(f"check_dir_marks: {path} OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

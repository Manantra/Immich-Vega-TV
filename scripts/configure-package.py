#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Set or check the app's display name without changing its stable identity."""
import argparse
import copy
from pathlib import Path
import re
import tomllib

PACKAGE_ID = "com.manantra.immichvegatv"
TITLE = "Immich Vega TV"


def validate_identity(data):
    package = data.get("package", {})
    if package.get("id") != PACKAGE_ID:
        raise ValueError("Unexpected package ID; refusing to modify or approve manifest")
    if not isinstance(package.get("title"), str):
        raise ValueError("Manifest is missing a string package title")


def set_title(source):
    before = tomllib.loads(source)
    validate_identity(before)
    if before["package"]["title"] == TITLE:
        return source
    # Change only a simple single-line title in the top-level [package] section.
    # Reject unexpected layouts rather than rewriting the entire manifest.
    section = re.search(r"(?m)^\[package\][ \t]*(?:#.*)?\n(?:[^\n]*\n?)*?(?=^\[|\Z)", source)
    if section is None:
        raise ValueError("Cannot locate [package] section")
    block, count = re.subn(
        r'(?m)^([ \t]*title[ \t]*=[ \t]*)("(?:[^"\\\n]|\\.)*"|\'[^\'\n]*\')([ \t]*(?:#[^\n]*)?)$',
        lambda m: m[1] + '"' + TITLE + '"' + m[3],
        section.group(),
    )
    if count != 1:
        raise ValueError("Expected exactly one single-line package title")
    result = source[:section.start()] + block + source[section.end():]
    expected = copy.deepcopy(before)
    expected["package"]["title"] = TITLE
    if tomllib.loads(result) != expected:
        raise ValueError("Unexpected manifest change")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = args.manifest.read_text(encoding="utf-8")
    if args.check:
        data = tomllib.loads(source)
        validate_identity(data)
        if data["package"]["title"] != TITLE:
            raise ValueError("Incorrect package title")
    else:
        result = set_title(source)
        if result != source:
            args.manifest.write_text(result, encoding="utf-8")
    print(f"Manifest identity verified: {PACKAGE_ID} / {TITLE}")


if __name__ == "__main__":
    main()

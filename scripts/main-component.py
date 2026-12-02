# SPDX-License-Identifier: GPL-3.0-only
"""Resolve the single interactive entry point without guessing a suffix."""
import re
import sys
import tomllib

with open(sys.argv[1], "rb") as file:
    manifest = tomllib.load(file)
interactive = manifest.get("components", {}).get("interactive", [])
if not isinstance(interactive, list):
    sys.exit("Unexpected interactive component format")
main = [c for c in interactive if "com.amazon.category.main" in c.get("categories", [])]
selected = main if main else interactive
if len(selected) != 1:
    sys.exit("Cannot identify a unique interactive component")
component = selected[0].get("id", "")
if not re.fullmatch(r"com\.manantra\.immichvegatv\.[A-Za-z0-9._-]+", component):
    sys.exit("Unexpected app component identifier")
print(component)

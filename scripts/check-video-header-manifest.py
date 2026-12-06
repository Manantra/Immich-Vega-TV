#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Reject production or ambiguous interactive identity in diagnostic builds."""
import re
import sys
import tomllib
from pathlib import Path

PACKAGE_ID = "com.manantra.immichvideoheaderfixture"


def verify(data):
    if data.get("package", {}).get("id") != PACKAGE_ID:
        raise ValueError("Unexpected diagnostic package ID")
    interactive = data.get("components", {}).get("interactive", [])
    if not isinstance(interactive, list) or len(interactive) != 1:
        raise ValueError("Expected exactly one diagnostic interactive component")
    component = interactive[0].get("id", "")
    if not isinstance(component, str) or not re.fullmatch(re.escape(PACKAGE_ID) + r"\.[A-Za-z0-9_-]+", component):
        raise ValueError("Unexpected diagnostic component ID")
    return component


if __name__ == "__main__":
    print("Verified diagnostic component: " + verify(tomllib.loads(Path(sys.argv[1]).read_text())))

# SPDX-License-Identifier: GPL-3.0-only
"""Bounded text hints from an app-specific, offline CI ACR; not symbolication."""
import re
import sys
from pathlib import Path

MAX_BYTES = 16 * 1024 * 1024
PRIMARY = re.compile(
    r"\b(?:ReferenceError|TypeError|RangeError|SyntaxError|Invariant Violation|"
    r"RuntimeException|CrashReason|SIGABRT|SIGSEGV|abort message|"
    r"uncaught exception|fatal error|assertion failed|"
    r"failed to (?:get system bundle path|load)|"
    r"cannot (?:find module|open shared object))\b", re.I
)
SECONDARY = re.compile(r"(?:libhermes|libreact|libEGL|libGL|w3cmedia|async.?storage|keplerscript)", re.I)
# Never print credential-bearing lines, even in a synthetic-only environment.
SENSITIVE = re.compile(r"api.?key|authorization|bearer\s|password|access.?token|refresh.?token|cookie|secret", re.I)

def hints(data):
    groups = [[], []]
    seen = set()
    for match in re.finditer(rb"[\x20-\x7e]{8,}", data):
        value = match.group().decode("ascii").strip()
        if SENSITIVE.search(value):
            continue
        category = 0 if PRIMARY.search(value) else 1 if SECONDARY.search(value) else None
        if category is None:
            continue
        value = value[:500]
        if value in seen:
            continue
        if len(groups[category]) >= (60 if category == 0 else 20):
            continue
        seen.add(value)
        groups[category].append(value)
    return groups

def main():
    report = Path(sys.argv[1])
    if report.stat().st_size > MAX_BYTES:
        print("Crash report exceeds diagnostic size limit; manual symbolication required.")
        return
    primary, secondary = hints(report.read_bytes())
    print("Exception and failure hints (not a stack trace):")
    print("\n".join(primary) or "(none found)")
    print("Library references (not evidence of causation):")
    print("\n".join(secondary) or "(none found)")

if __name__ == "__main__":
    main()

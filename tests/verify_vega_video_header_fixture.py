#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Strict observation gate; expects a complete per-case, stopped-server log.
Does not establish cache behavior, physical-device safety or trusted routing.
"""
import argparse
import json
from pathlib import Path


CASES = {"a": ("/a.mp4", "a"), "b": ("/b.mp4", "b"),
         "same": ("/same", "a"), "cross": ("/cross", "a"),
         "downgrade": ("/downgrade", "a")}


def verify(case, events, markers):
    if case not in CASES:
        raise ValueError("Invalid case")
    path, key = CASES[case]
    positive = case in ("a", "b")
    expected = (["START", "METADATA", "PROGRESSED", "SEEKED", "CLOSED", "OBSERVATION_COMPLETE"]
                if positive else ["START", "PLAYER_ERROR", "CLOSED", "OBSERVATION_COMPLETE"])
    if markers != expected:
        raise ValueError("Unexpected player markers or cleanup")
    if not 0 < len(events) <= 128:
        raise ValueError("Missing or excessive requests")
    required_fields = {"origin", "route", "method", "key_class", "range_class",
                       "cookie_present", "authorization_present", "status"}
    for event in events:
        if (not isinstance(event, dict) or set(event) != required_fields or
            event["origin"] != "primary" or event["route"] != path or
            event["method"] not in ("GET", "HEAD") or event["key_class"] != key or
            event["range_class"] not in ("none", "bounded", "open", "suffix") or
            event["cookie_present"] is not False or event["authorization_present"] is not False or
            type(event["status"]) is not int or
            event["status"] not in ((200, 206) if positive else (302,))):
            raise ValueError("Unexpected request or authentication behavior")
    if positive and not any(e["method"] == "GET" and e["status"] == 206 and
                            e["range_class"] != "none" for e in events):
        raise ValueError("No actual range evidence")
    return len(events)


def read_bounded(path):
    with path.open('rb') as f:
        data = f.read(65537)
    if len(data) > 65536:
        raise ValueError("Log exceeds diagnostic bound")
    return data.decode('utf-8').splitlines()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('case', choices=CASES)
    p.add_argument('server_log', type=Path)
    p.add_argument('marker_log', type=Path, help='Exact marker names only, scoped to selected case')
    args = p.parse_args()
    try:
        lines = read_bounded(args.server_log)
        if not lines or lines[0] != 'READY':
            raise ValueError('Missing readiness')
        count = verify(args.case, [json.loads(line) for line in lines[1:]], read_bounded(args.marker_log))
    except (OSError, ValueError, UnicodeError, TypeError):
        p.exit(1, 'INCONCLUSIVE OR FAILED: observation gate rejected logs\n')
    print(f'PASS scoped observation gate: {count} expected requests; not release approval')


if __name__ == '__main__':
    main()

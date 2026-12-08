# SPDX-License-Identifier: GPL-3.0-only
"""Bounded D-pad navigation to a quality control; never sends Select."""
QUALITY_IDS={"preview":"quality-preview","thumbnail":"quality-thumbnail"}

def reach_quality(quality, focused, move):
    if quality not in QUALITY_IDS:
        raise ValueError("Unknown quality")
    target=QUALITY_IDS[quality]
    # The settings page has a variable number of rows. Stop on either
    # quality control and choose its horizontal neighbor, if needed.
    for step in range(9):
        current=focused()
        if current==target:
            return
        if current in QUALITY_IDS.values():
            move(106 if quality=="thumbnail" else 105)
            if focused()==target:
                return
            raise AssertionError("Quality neighbor did not receive focus")
        if current=="reset-preferences":
            raise AssertionError("Passed the quality row without reaching it")
        if step==8:
            break
        move(108)
    raise AssertionError("Could not reach quality row within eight Down presses")

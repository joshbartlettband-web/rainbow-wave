#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: each friend's hand-picked buddy (app/buddies.txt), checked and built in: buddies.h, BUDDY_PICK, what a
friend starts with and what "back to hand-picked" brings back (app.c). Every friend in PRESET's order (dsp/crew_list.h)
once, its buddy another friend, the numbers in range.

  python3 app/tools/buddies.py      (from the top)
"""
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
MOVES = ["TOGETHER", "OWN PACE", "OPPOSITE", "STILL"]


def main():
    crew = re.findall(r'F\("([^"]+)"', (APP / "dsp" / "crew_list.h").read_text())
    have = {}
    for n, line in enumerate((APP / "buddies.txt").read_text().splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        friend, _, rest = line.partition(":")
        v = [w.strip() for w in rest.split(",")]
        try:
            with_, octave, level, moves, detune = v[0], int(v[1]), int(v[2]), v[3], int(v[4])
            pace, place = (int(v[5]) if len(v) > 5 else 10), (int(v[6]) if len(v) > 6 else 16)
        except (IndexError, ValueError):
            raise SystemExit(f"buddies.txt:{n}: {line!r}: FRIEND: WITH, OCTAVE, LEVEL, MOVES, DETUNE[, PACE[, PLACE]]")
        if (friend in have or with_ not in crew or moves not in MOVES or not -2 <= octave <= 2 or not 0 <= level <= 32
                or not 0 <= detune <= 50 or not 0 <= pace <= 32 or not 0 <= place <= 32 or len(v) > 7):
            raise SystemExit(f"buddies.txt:{n}: {line!r}: a friend twice, a buddy not in the crew, or a number out of range")
        have[friend] = (crew.index(with_), octave + 2, level, MOVES.index(moves), detune, pace, place)
    missing = [f for f in crew if f not in have]
    if missing or len(have) != len(crew):
        raise SystemExit(f"buddies.txt: no buddy for {missing}; or a friend not in the crew")
    h = ["/* Made by tools/buddies.py from buddies.txt: do not edit. Each friend's hand-picked buddy, in PRESET's order:",
         " * {whose table (the crew's index), octave + 2, level 0..32, moves (WB_*), detune in cents, pace 0..32, place 0..32} */",
         "#pragma once", f"static const uint8_t BUDDY_PICK[{len(crew)}][7] = {{"]
    for f in crew:
        h.append("    {" + ", ".join(map(str, have[f])) + "},   /* " + f + " */")
    h.append("};")
    (APP / "buddies.h").write_text("\n".join(h) + "\n", encoding="utf-8")
    print(f"buddies.h: {len(crew)} friends")


if __name__ == "__main__":
    main()

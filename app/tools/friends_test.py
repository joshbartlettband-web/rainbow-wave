#!/usr/bin/env python3
"""Rainbow Wave: writes app/tests/friends.txt, the host simulator's check of every friend (after JamesOS's habit of
a test that every engine sounds). Each friend in turn, PRESET's order: a C major chord at full strength for most of a
second, then let go. It must be heard (its peak over -40 dBFS) and not be far louder than the rest (under -12: at the
simulator's MASTER the friends peak between about -30 and -20). Run it again when friends come or go; the Build
workflow runs the check after basic.txt:

    python3 app/tools/friends_test.py
    app/build/host/wave_host app/tests/friends.txt app/build/host
"""
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1]


def main():
    names = re.findall(r'F\("([^"]+)"', (APP / "dsp" / "crew_list.h").read_text(encoding="utf-8"))
    out = ["# Made by tools/friends_test.py: every friend plays a chord, heard and not too loud", "wait 3000"]
    for i, name in enumerate(names):
        out += [f"# {name}"] + (["turn PRESET 1"] if i else []) + [
            "wait 400", f"expect friend {i}", "peakreset",
            "key 7 down 127", "key 11 down 127", "key 14 down 127", "wait 900",
            "key 7 up", "key 11 up", "key 14 up",
            "expect peak_db_min -40", "expect peak_db_max -12", "wait 300"]
    (APP / "tests" / "friends.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"tests/friends.txt: {len(names)} friends")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: each friend's 16 waves, by name (app/wave_names.txt, written by hand), checked and built in.

Checks every friend in PRESET's order (dsp/crew_list.h) has 16 names, each one the band can show: at most 14 letters,
no word over 9 (the band's big letters, nine to a line, two lines), only what its letters can draw (kidfont.h:
A to Z, 0 to 9, space and # ! - ? . +). Writes, both committed:

  wave_names.h   WAVE_NAMES[friend][wave], for KNOB 1 to show (app.c)
  words.tsv      each name for the screen reader, added below the ones already there

  python3 app/tools/wave_names.py      (from the top)
"""
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#!-?.+ ")
SAY = {"3 2 1": "three two one", "8 BIT": "eight bit", "808": "eight oh eight", "ZERO G": "zero gee",
       "MIDDLE C": "middle see", "DO RE MI": "doe ray me"}


def spoken(name):
    return SAY.get(name, re.sub(r"\s+", " ", name.lower().replace("-", " ").replace("!", "")).strip())


def main():
    crew = re.findall(r'F\("([^"]+)"', (APP / "dsp" / "crew_list.h").read_text())
    have = {}
    for n, line in enumerate((APP / "wave_names.txt").read_text().splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        friend, _, rest = line.partition(":")
        names = [w.strip() for w in rest.split("|")]
        bad = [w for w in names if len(w) > 14 or any(len(p) > 9 for p in w.split()) or set(w) - CHARS or not w]
        if len(names) != 16 or bad or friend in have:
            raise SystemExit(f"wave_names.txt:{n}: {friend}: {len(names)} names (16 wanted)"
                             + (f", these the band can't show: {bad}" if bad else "")
                             + (", twice" if friend in have else ""))
        have[friend] = names
    missing, extra = [f for f in crew if f not in have], [f for f in have if f not in crew]
    if missing or extra:
        raise SystemExit(f"wave_names.txt: no names for {missing}; not in the crew: {extra}")
    h = ["/* Made by tools/wave_names.py from wave_names.txt: do not edit. Each friend's 16 waves, by name, in PRESET's",
         " * order: wave 1 (KNOB 1 all the way down) to wave 16. */", "#pragma once",
         f"static const char *const WAVE_NAMES[{len(crew)}][16] = {{"]
    for f in crew:
        h.append("    {" + ", ".join(f'"{w}"' for w in have[f]) + "},   /* " + f + " */")
    h.append("};")
    (APP / "wave_names.h").write_text("\n".join(h) + "\n", encoding="utf-8")
    words = (APP / "words.tsv").read_text(encoding="utf-8").splitlines()
    known = {w.split("\t")[0] for w in words if "\t" in w}
    add = []
    for f in crew:
        for w in have[f]:
            if w not in known:
                known.add(w)
                add.append(f"{w}\t{spoken(w)}")
    if add:
        words += ["# each friend's waves, by name (tools/wave_names.py)"] + add
        (APP / "words.tsv").write_text("\n".join(words) + "\n", encoding="utf-8")
    print(f"wave_names.h: {len(crew)} friends, 16 names each; words.tsv: {len(add)} names added")


if __name__ == "__main__":
    main()

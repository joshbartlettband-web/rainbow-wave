#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: the friends' sequences (app/sequences.txt), checked and built in: sequences.h, SEQS (wt.h's wt_seq_t) and
CREW_SEQ, each friend's in PRESET's order (its number in SEQS and one, 0 none). Their names, and the beats', go in
words.tsv for the screen reader. make_pack.py reads names() too.

  python3 app/tools/sequences.py      (from the top)
"""
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
STEP = re.compile(r"[0-9a-g.\-]+")


def read():
    out = []
    for n, line in enumerate((APP / "sequences.txt").read_text().splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        v = [w.strip() for w in line.split("|")]
        if len(v) != 5:
            raise SystemExit(f"sequences.txt:{n}: FRIEND | NAME | BPM | GATE | STEPS")
        friend, name, bpm, gate, steps = v[0], v[1], int(v[2]), int(v[3]), v[4]
        if (not 60 <= bpm <= 149 or not 20 <= gate <= 100 or len(steps) not in (16, 32) or not STEP.fullmatch(steps)
                or name in [o[1] for o in out]):
            raise SystemExit(f"sequences.txt:{n}: {line!r}: a name twice, a number out of range, or {len(steps)} steps")
        out.append((friend, name, bpm, gate, steps))
    return out


def names():
    return [s[1] for s in read()]


def main():
    crew = re.findall(r'F\("([^"]+)"', (APP / "dsp" / "crew_list.h").read_text())
    seqs = read()
    of = {}
    for i, s in enumerate(seqs):
        if s[0] != "-":
            if s[0] not in crew or s[0] in of:
                raise SystemExit(f"sequences.txt: {s[0]}: not in the crew, or twice")
            of[s[0]] = i + 1
    h = ["/* Made by tools/sequences.py from sequences.txt: do not edit. The sequences {name, BPM, gate, steps in all, steps},",
         " * and each friend's: its number in SEQS and one, 0 none. */", "#pragma once", '#include "wt.h"',
         f"#define NSEQS {len(seqs)}u", "static const wt_seq_t SEQS[NSEQS] = {"]
    h += [f'    {{"{n}", {b}, {g}, {len(st)}, "{st}"}},' for _, n, b, g, st in seqs]
    h += ["};", f"static const uint8_t CREW_SEQ[{len(crew)}] = {{"]
    row = [str(of.get(f, 0)) for f in crew]
    h += ["    " + ", ".join(row[i:i + 30]) + "," for i in range(0, len(row), 30)] + ["};"]
    (APP / "sequences.h").write_text("\n".join(h) + "\n", encoding="utf-8")
    words = (APP / "words.tsv").read_text(encoding="utf-8").splitlines()
    known = {w.split("\t")[0] for w in words if "\t" in w}
    beats = re.findall(r'^    \{"([^"]+)"', (APP / "dsp" / "grooves.h").read_text(), re.M)
    add = [f"{w}\t{w.lower()}" for w in dict.fromkeys(["SEQUENCE", "NO BEAT"] + [s[1] for s in seqs] + beats) if w not in known]
    if add:
        words += ["# the sequences and the beats, by name (tools/sequences.py)"] + add
        (APP / "words.tsv").write_text("\n".join(words) + "\n", encoding="utf-8")
    print(f"sequences.h: {len(seqs)} sequences, {len(of)} friends; words.tsv: {len(add)} names added")


if __name__ == "__main__":
    main()

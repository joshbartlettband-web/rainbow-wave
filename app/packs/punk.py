# SPDX-License-Identifier: GPL-3.0-only
"""The Punk pack's pictures and 3D models (tools/make_pack.py): Rainbow Wave's own designs, drawn the way the built-in
friends are (Rainbow mode's tools/gen_kid_art.py Pic). Their names, sounds, buddies and waves are in punk.json."""
import math

from gen_kid_art import C, Pic

C.update(stone=(150, 152, 170), dstone=(104, 104, 126), lstone=(190, 192, 206), coal=(52, 46, 66), lcoal=(86, 80, 106),
         neon=(170, 255, 60), dneon=(104, 196, 36), hot=(255, 60, 160), dhot=(190, 30, 116), stud=(222, 226, 240),
         ox=(156, 34, 52), dox=(108, 20, 40), volt=(255, 226, 40), aqua=(40, 214, 220), grape=(150, 80, 230))


def spikes(p, pts, c):                    # a row of spikes: (base left, base right, tip) each
    for a, b, t in pts:
        p.poly([a, b, t], c)


def punk_rock():                          # PUNK ROCK: a rock. With a mohawk
    p = Pic()
    spikes(p, [((9, 19), (17, 14), (6, 6)), ((14, 15), (22, 12), (15, 3)), ((20, 13), (28, 13), (25, 2)),
               ((26, 13), (34, 16), (35, 3)), ((31, 15), (38, 21), (43, 10))], "neon")
    for a, b in (((13, 16), (9, 9)), ((18, 13), (16, 5)), ((24, 12), (25, 4)), ((30, 14), (34, 7)), ((35, 18), (41, 12))):
        p.line([a, b], "dneon", 1)
    p.poly([(5, 28), (10, 17), (20, 12), (32, 13), (41, 20), (45, 32), (42, 42), (34, 46), (12, 46), (4, 40)], "dstone")
    p.poly([(6, 28), (11, 18), (20, 13), (31, 14), (38, 20), (41, 31), (38, 40), (31, 43), (13, 43), (6, 38)], "stone")
    p.poly([(11, 20), (19, 15), (25, 15), (15, 22)], "lstone")
    p.line([(38, 24), (34, 28), (37, 32)], "dstone", 1)                                  # a crack
    p.eye(17, 27, 4); p.eye(30, 27, 4)
    p.line([(11, 20), (21, 23)], "coal", 2); p.line([(36, 20), (26, 23)], "coal", 2)     # its eyebrows, tough
    p.line([(17, 37), (22, 39), (28, 38), (32, 34)], "black", 1)                         # half a smile
    p.rect(26, 38, 27, 40, "gold")                                                       # a gold tooth
    p.cheek(11, 34); p.cheek(36, 35)
    return p.done()


def skunk():                              # SKUNK: her white stripe dyed hot pink and spiked up, a studded collar
    p = Pic()
    p.ball(38, 24, 8, 17, "coal", "black")                                               # the tail
    p.ell(38, 22, 3, 13, "hot"); p.ell(36, 9, 5, 4, "hot")
    p.ball(20, 39, 11, 8, "coal", "black"); p.ell(20, 41, 6, 5, "white")                 # the body
    p.ell(12, 45, 4, 2, "black"); p.ell(28, 45, 4, 2, "black")
    p.ell(9, 15, 3, 3, "coal"); p.ell(31, 15, 3, 3, "coal")                              # ears
    p.ball(20, 22, 13, 11, "coal", "black")                                              # the head
    spikes(p, [((13, 14), (19, 11), (12, 6)), ((17, 12), (23, 12), (20, 3)), ((21, 11), (27, 14), (28, 6))], "hot")
    p.poly([(17, 12), (23, 12), (21, 19), (19, 19)], "hot")
    p.eye(14, 22, 4); p.eye(26, 22, 4)
    p.ell(20, 28, 5, 3, "white"); p.ell(20, 26, 2, 1, "hot")
    p.smile(20, 29, 2)
    p.cheek(10, 28); p.cheek(30, 28)
    p.rect(11, 33, 29, 35, "lcoal")                                                      # the collar
    for x in (13, 18, 23, 28):
        p.rect(x - 1, 33, x, 34, "stud")
    return p.done()


def rooster():                            # ROOSTER: his comb is a mohawk already; a sleeveless vest with studs
    p = Pic()
    spikes(p, [((12, 13), (18, 9), (9, 5)), ((16, 10), (23, 8), (17, 3)), ((21, 9), (28, 9), (27, 3)),
               ((26, 9), (32, 13), (36, 5))], "red")
    for x, y, c in ((40, 24, "aqua"), (43, 30, "grape"), (41, 36, "hot")):               # the tail
        p.line([(32, 37), (x, y)], c, 4)
    p.ball(22, 34, 13, 10, "white", "dwhite")                                            # the body
    p.ball(22, 18, 11, 10, "white", "dwhite")                                            # the head
    p.poly([(9, 32), (17, 27), (18, 43), (11, 41)], "coal"); p.poly([(35, 32), (27, 27), (26, 43), (33, 41)], "coal")
    for x, y in ((12, 33), (14, 37), (32, 33), (30, 37)):
        p.rect(x, y, x + 1, y + 1, "stud")
    p.ell(16, 29, 1, 1, "volt")                                                          # a badge
    p.eye(17, 16, 3); p.eye(28, 16, 3)
    p.poly([(19, 20), (26, 20), (22, 26)], "gold"); p.line([(19, 21), (26, 21)], "dorange", 1)
    p.ell(22, 28, 2, 2, "red")
    p.cheek(13, 21); p.cheek(31, 21)
    p.line([(17, 43), (17, 46)], "orange", 2); p.line([(27, 43), (27, 46)], "orange", 2)
    p.line([(14, 46), (19, 46)], "orange", 2); p.line([(25, 46), (30, 46)], "orange", 2)
    return p.done()


def hedgehog():                           # HEDGEHOG: spiky all by himself, the tips dyed three colors
    p = Pic()
    for k in range(13):
        a = math.radians(-200 + 220 * k / 12)
        cx, cy = 24, 27
        c, s = math.cos(a), math.sin(a)
        p.poly([(cx + 14 * c - 5 * s, cy + 14 * s + 5 * c), (cx + 14 * c + 5 * s, cy + 14 * s - 5 * c),
                (cx + 23 * c, cy + 23 * s)], ("grape", "aqua", "hot")[k % 3])
    p.ball(24, 28, 17, 16, "brown", "dbrown")
    p.ball(24, 31, 13, 12, "tan", "dtan")
    p.ell(11, 21, 3, 3, "tan"); p.ell(37, 21, 3, 3, "tan")
    p.eye(18, 28, 4); p.eye(30, 28, 4)
    p.ell(24, 34, 2, 2, "black")
    p.smile(24, 38, 3)
    p.cheek(14, 35); p.cheek(34, 35)
    p.line([(10, 24), (8, 27), (11, 28)], "gold", 1)                                     # an earring
    p.ell(17, 45, 4, 2, "dbrown"); p.ell(31, 45, 4, 2, "dbrown")
    return p.done()


def guitar():                             # GUITAR: a star with a neck, strings and a face, plugged in and ready
    p = Pic()
    p.line([(20, 28), (38, 8)], "brown", 5); p.line([(21, 27), (38, 8)], "dbrown", 1)    # the neck
    p.poly([(35, 7), (41, 2), (45, 5), (40, 12)], "coal")                                # its head
    for x, y in ((36, 4), (39, 2), (43, 8), (41, 11)):
        p.ell(x, y, 1, 1, "stud")
    star = []
    for k in range(10):
        a = math.radians(-90 + 36 * k + 8)
        r = 17 if k % 2 == 0 else 9.5
        star.append((19 + r * math.cos(a), 29 + r * math.sin(a)))
    p.poly([(x + 1, y + 1) for x, y in star], "dhot"); p.poly(star, "hot")
    p.ell(18, 31, 9, 8, "coal")                                                          # the pickguard: its face
    p.eye(14, 29, 3); p.eye(22, 29, 3)
    p.smile(18, 34, 3, "white")
    p.rect(12, 38, 24, 39, "stud")                                                       # the bridge
    p.ell(8, 27, 1, 1, "volt"); p.ell(27, 40, 1, 1, "volt")                              # two knobs
    return p.done()


def loud_amp():                           # LOUD AMP: an amp up to eleven, its speaker a big shouting mouth
    p = Pic()
    p.rect(17, 2, 31, 4, "dgrey"); p.rect(16, 3, 17, 7, "dgrey"); p.rect(31, 3, 32, 7, "dgrey")
    p.rect(4, 6, 44, 45, "coal"); p.rect(4, 42, 44, 45, "black")
    for x, y in ((4, 6), (42, 6), (4, 43), (42, 43)):                                    # metal corners
        p.rect(x, y, x + 2, y + 2, "stud")
    p.rect(7, 9, 41, 14, "gold")                                                         # the panel, its knobs
    for x, c in ((11, "black"), (17, "black"), (23, "black"), (29, "black")):
        p.ell(x, 12, 2, 2, c); p.px(x, 10, "white")
    p.ell(37, 12, 2, 2, "red")                                                           # the light, on
    p.rect(7, 17, 41, 41, "lcoal")                                                       # the cloth
    for x in range(8, 41, 3):
        for y in range(18, 41, 3):
            p.px(x, y, "coal")
    p.eye(16, 22, 4); p.eye(32, 22, 4)
    p.ell(24, 34, 10, 7, "black"); p.ell(24, 34, 9, 6, "dred"); p.ell(24, 37, 5, 3, "hpink")   # the shout
    p.rect(20, 28, 23, 30, "white"); p.rect(25, 28, 28, 30, "white")
    p.cheek(11, 29); p.cheek(37, 29)
    return p.done()


def stompy_boot():                        # STOMPY BOOT: oxblood, yellow laces and a yellow stitch, ready to jump
    p = Pic()
    p.rect(16, 4, 38, 34, "ox"); p.rect(34, 6, 38, 34, "dox")                            # the shaft
    p.ball(15, 34, 13, 9, "ox", "dox"); p.rect(15, 28, 38, 41, "ox"); p.rect(34, 28, 38, 41, "dox")
    p.rect(15, 2, 39, 6, "coal")                                                         # the padded top
    p.rect(35, 1, 37, 5, "volt")                                                         # the pull loop
    p.rect(2, 40, 40, 41, "volt")                                                        # the stitch
    p.rect(2, 42, 40, 46, "coal")                                                        # the sole
    for x in (7, 13, 19, 25, 31):
        p.rect(x, 45, x + 1, 46, "lcoal")
    for y in (9, 13, 17):                                                                # the laces
        p.line([(17, y), (25, y + 3)], "volt", 1); p.line([(25, y), (17, y + 3)], "volt", 1)
    p.eye(20, 26, 4); p.eye(31, 26, 4)
    p.smile(25, 34, 3)
    p.cheek(14, 32); p.cheek(35, 32)
    return p.done()


def safety_pin():                         # SAFETY PIN: it holds the whole outfit together, and knows it
    p = Pic()
    p.line([(13, 12), (13, 38)], "stud", 3); p.line([(33, 14), (33, 38)], "stud", 3)      # the two arms
    p.pie(23, 37, 11, 0, 180, "stud"); p.pie(23, 37, 7, 0, 180, None)                     # round the bottom
    p.ell(23, 40, 4, 4, "grey"); p.ell(23, 40, 2, 2, None)                                # its little coil
    p.ball(23, 13, 17, 10, "hot", "dhot")                                                 # the clasp: its head
    p.poly([(8, 8), (13, 3), (18, 5)], "hot"); p.poly([(28, 5), (33, 3), (38, 8)], "hot")
    p.eye(16, 13, 4); p.eye(30, 13, 4)
    p.smile(23, 18, 3)
    p.cheek(11, 18); p.cheek(35, 18)
    return p.done()


PICTURES = {"punk rock": punk_rock, "skunk": skunk, "rooster": rooster, "hedgehog": hedgehog, "guitar": guitar,
            "loud amp": loud_amp, "stompy boot": stompy_boot, "safety pin": safety_pin}


# ------------------------------------------------------------------------------------------- the models ---
# By hand, as blender_crew.py's are (the screen's coordinates: x right, y up, the slices from 0.66 down to -0.78, z
# toward you). Called by make_pack.py inside Blender.
def _parts():
    import numpy as np
    from blender_friends import (BLACK, WHITE, INK, RED, YELLOW, GOLD, ORANGE, ROSE, BROWN, blob, box, eyes, glows,
                                 painted, ring, rod, sing_at, smile)
    from blender_crew import cheeks, grin, mouth, whites
    K = {k: C[k] for k in ("stone", "dstone", "lstone", "coal", "lcoal", "neon", "hot", "dhot", "stud", "ox", "dox",
                           "volt", "aqua", "grape", "tan", "brown", "dbrown", "dwhite", "grey")}

    def mohawk(spots, colour, r=0.10, lit=None):
        """a crest of cones along the top of a head: (base, tip) each; lit: their tips glow that colour (only the tips:
        what glows, blinks and sings must fit the screen's 2,048 points)"""
        out = [rod(a, b, r, colour, r2=0.012) for a, b in spots]
        if lit:
            for p, (a, b) in zip(out, spots):
                a, d = np.array(a, float), np.array(b, float) - np.array(a, float)
                glows(p, lambda x, y, z, a=a, d=d: lit if (np.array((x, y, z)) - a) @ d / (d @ d) > 0.72 else None)
        return out

    def punk_rock():
        """a boulder with a neon mohawk that lights up while it sings, tough eyebrows, a gold tooth"""
        rock = painted(K["stone"], (lambda x, y, z: y < -0.60, K["dstone"]),
                       (lambda x, y, z: math.sin(x * 9 + 2) * math.sin(y * 8) * math.sin(z * 9 + 1) > 0.42, K["dstone"]),
                       (lambda x, y, z: math.sin(x * 7) * math.sin(y * 9 + 1) * math.sin(z * 8) > 0.5, K["lstone"]))
        parts = [blob((0, -0.32, 0), (0.62, 0.46, 0.46), rock), blob((-0.24, -0.12, 0.04), (0.34, 0.32, 0.36), rock),
                 blob((0.28, -0.20, -0.06), (0.34, 0.32, 0.36), rock), blob((0.10, -0.56, 0.08), (0.52, 0.22, 0.40), rock)]
        parts += mohawk([((-0.40, 0.02, 0), (-0.62, 0.32, 0)), ((-0.24, 0.12, 0), (-0.34, 0.54, 0)),
                         ((-0.02, 0.10, 0), (0.0, 0.62, 0)), ((0.20, 0.06, 0), (0.32, 0.54, 0)),
                         ((0.40, -0.02, 0), (0.62, 0.30, 0))], K["neon"], 0.13, (236, 255, 170))
        parts += whites([(-0.20, -0.16, 0.38), (0.18, -0.16, 0.38)], 0.10, 0.06)
        for s in (1, -1):
            parts.append(rod((s * 0.07 - 0.01, -0.06, 0.47), (s * 0.31 - 0.01, 0.03, 0.36), 0.03, K["coal"]))
        parts += grin(0.02, -0.46, 0.46, 0.14)
        parts.append(blob((0.09, -0.45, 0.47), (0.035, 0.045, 0.03), GOLD))
        parts += cheeks((-0.36, 0.38), -0.34, 0.38)
        return parts

    def skunk():
        """a skunk, her stripe dyed hot pink and spiked up, the same down her big tail, a studded collar"""
        parts = [blob((0, -0.48, 0), (0.32, 0.28, 0.28), painted(K["coal"], (lambda x, y, z: z > 0.14 and abs(x) < 0.17, WHITE))),
                 blob((0, 0.04, 0.04), (0.38, 0.32, 0.32), painted(K["coal"], (lambda x, y, z: abs(x) < 0.07 and y > 0.14, K["hot"]))),
                 blob((0, -0.10, 0.30), (0.16, 0.11, 0.10), painted(WHITE, (smile(0, -0.13, 0.34, 0.08), INK))),
                 blob((0, -0.03, 0.40), (0.05, 0.035, 0.03), K["hot"])]
        tail = painted(K["coal"], (lambda x, y, z: z < -0.44 or (abs(x - 0.10) < 0.09 and z < -0.30), K["hot"]))
        for c, r in (((0.06, -0.52, -0.32), 0.16), ((0.10, -0.26, -0.44), 0.21), ((0.12, 0.02, -0.48), 0.23),
                     ((0.12, 0.28, -0.42), 0.20)):
            parts.append(blob(c, (r, r, r * 0.9), tail))
        parts += mohawk([((0, 0.26, 0.20), (0, 0.50, 0.32)), ((0, 0.32, 0.04), (0, 0.64, 0.06)),
                         ((0, 0.28, -0.12), (0, 0.54, -0.20))], K["hot"], 0.10)
        parts.append(ring((0, -0.24, 0.02), 0.24, 0.045, K["lcoal"]))
        for k in range(9):                                       # the studs
            a = 2 * math.pi * k / 9 + math.pi / 2
            parts.append(blob((0.28 * math.cos(a), -0.24, 0.02 + 0.28 * math.sin(a)), (0.035, 0.035, 0.035), K["stud"]))
        for s in (1, -1):
            parts.append(blob((s * 0.31, 0.26, 0), (0.10, 0.10, 0.07), K["coal"]))
            parts.append(blob((s * 0.18, -0.73, 0.14), (0.12, 0.06, 0.15), K["coal"]))
            parts.append(blob((s * 0.30, -0.42, 0.10), (0.08, 0.15, 0.09), K["coal"]))
        parts += whites([(-0.16, 0.08, 0.28), (0.16, 0.08, 0.28)], 0.09, 0.055)
        parts += cheeks((-0.27, 0.27), -0.08, 0.26)
        return parts

    def rooster():
        """a white rooster in a studded vest, his comb spiked up like the mohawk it always was"""
        vest = painted(WHITE, (lambda x, y, z: -0.62 < y < -0.18 and not (z > 0 and abs(x) < 0.12), K["coal"]),
                       (lambda x, y, z: y < -0.60, K["dwhite"]))
        parts = [blob((0, -0.38, 0), (0.36, 0.34, 0.34), vest), blob((0, 0.12, 0.04), (0.29, 0.30, 0.27), WHITE),
                 rod((0, 0.05, 0.28), (0, 0.01, 0.48), 0.08, GOLD, r2=0.01), blob((0, -0.10, 0.31), (0.05, 0.08, 0.04), RED)]
        parts += mohawk([((0, 0.30, 0.22), (0, 0.48, 0.38)), ((0, 0.38, 0.10), (0, 0.63, 0.18)),
                         ((0, 0.38, -0.04), (0, 0.64, -0.08)), ((0, 0.28, -0.16), (0, 0.48, -0.32))], RED, 0.10)
        for x, tip, c in ((0.0, (0.0, 0.10, -0.62), K["aqua"]), (0.14, (0.26, -0.04, -0.60), K["grape"]),
                          (-0.14, (-0.26, -0.04, -0.60), K["hot"])):           # the tail
            parts.append(rod((x, -0.36, -0.22), tip, 0.10, c, r2=0.05))
            parts.append(blob(tip, (0.08, 0.09, 0.07), c))
        for s in (1, -1):
            parts.append(blob((s * 0.36, -0.36, 0.0), (0.08, 0.22, 0.17), WHITE))                # wings, bare
            for y in (-0.30, -0.42):
                parts.append(blob((s * 0.19, y, 0.29), (0.032, 0.032, 0.03), K["stud"]))
            parts.append(rod((s * 0.13, -0.64, 0.02), (s * 0.13, -0.76, 0.02), 0.035, ORANGE))
            parts.append(blob((s * 0.13, -0.76, 0.09), (0.09, 0.03, 0.12), ORANGE))
        parts += eyes([(-0.13, 0.17, 0.25), (0.13, 0.17, 0.25)], 0.075)
        parts += cheeks((-0.21, 0.21), 0.04, 0.23, r=0.05)
        sing_at((0, 0.03, 0.33), 0.11, front=-0.08)
        return parts

    def hedgehog():
        """a hedgehog, his spikes dyed three colors at the tips"""
        fur = painted(K["brown"], (lambda x, y, z: z < -0.1, K["dbrown"]))
        parts = [blob((0, -0.24, -0.06), (0.46, 0.46, 0.40), fur), blob((0, -0.28, 0.16), (0.36, 0.34, 0.26), K["tan"])]
        dye = (K["grape"], K["aqua"], K["hot"])
        n = 46
        for k in range(n):                                       # the spikes, all over but the face and the feet
            y = 1 - 2 * (k + 0.5) / n
            a = k * 2.39996
            d = np.array([math.sqrt(1 - y * y) * math.cos(a), y, math.sqrt(1 - y * y) * math.sin(a)])
            if d[2] > 0.30 or d[1] < -0.62:
                continue
            c = np.array([0, -0.24, -0.06])
            parts.append(rod(tuple(c + d * np.array([0.40, 0.40, 0.34])), tuple(c + d * np.array([0.70, 0.74, 0.60])), 0.10,
                             dye[k % 3], r2=0.012))
        for s in (1, -1):
            parts.append(blob((s * 0.30, 0.04, 0.16), (0.09, 0.09, 0.06), K["tan"]))
            parts.append(blob((s * 0.18, -0.72, 0.12), (0.12, 0.06, 0.15), K["dbrown"]))
        parts += [blob((0, -0.32, 0.42), (0.10, 0.08, 0.08), K["tan"]), blob((0, -0.29, 0.50), (0.055, 0.045, 0.04), BLACK, rough=0.15),
                  ring((-0.34, -0.06, 0.18), 0.05, 0.018, GOLD, to=(1, 0, 0.4))]
        parts += whites([(-0.15, -0.16, 0.36), (0.15, -0.16, 0.36)], 0.09, 0.055)
        parts += grin(0, -0.46, 0.39, 0.08)
        parts += cheeks((-0.25, 0.25), -0.34, 0.33)
        return parts

    def guitar():
        """a hot pink star of an electric guitar, its face on the pickguard; the strings glow while it plays"""
        parts = []
        c = np.array([-0.10, -0.32, 0.0])
        for k in range(5):                                       # the star
            a = math.radians(90 + 72 * k - 8)
            d = np.array([math.cos(a), math.sin(a), 0.0])
            parts.append(rod(tuple(c + d * 0.08), tuple(c + d * 0.47), 0.21, K["hot"], r2=0.05))
        parts.append(blob(tuple(c), (0.30, 0.30, 0.17), K["hot"]))
        parts.append(blob(tuple(c + (0, 0, 0.12)), (0.23, 0.21, 0.09), painted(K["coal"], (smile(c[0], c[1] - 0.10, 0.1, 0.06), WHITE))))
        n0, n1 = c + (0.16, 0.20, 0.03), np.array([0.40, 0.46, 0.0])
        u = (n1 - n0) / np.linalg.norm(n1 - n0)
        v = np.array([-u[1], u[0], 0.0])
        parts.append(rod(tuple(n0), tuple(n1), 0.075, K["brown"]))
        parts.append(blob(tuple(n1 + u * 0.08), (0.10, 0.10, 0.06), K["coal"]))
        for t in (0.02, 0.13):                                   # the tuning pegs
            for s in (1, -1):
                parts.append(blob(tuple(n1 + u * t + v * s * 0.12), (0.045, 0.045, 0.04), K["stud"]))
        parts.append(glows(rod(tuple(n0 + (0, 0, 0.075)), tuple(n1 + (0, 0, 0.075)), 0.028, K["stud"]), (255, 250, 150)))
        parts.append(rod(tuple(c + (-0.10, -0.20, 0.17)), tuple(c + (0.10, -0.20, 0.17)), 0.025, K["stud"]))
        for x, y in ((-0.26, 0.06), (0.24, -0.14)):
            parts.append(blob(tuple(c + (x, y, 0.13)), (0.04, 0.04, 0.04), K["volt"]))
        parts += whites([tuple(c + (-0.10, 0.03, 0.17)), tuple(c + (0.10, 0.03, 0.17))], 0.075, 0.046)
        return parts

    def loud_amp():
        """an amp with everything on eleven: its speaker a shouting mouth, its light and its panel lit while it sings"""
        cloth = painted(K["coal"], (lambda x, y, z: z > 0.24 and abs(x) < 0.47 and -0.66 < y < 0.18,
                                    K["lcoal"]),
                        (lambda x, y, z: z < -0.26 and abs(x) < 0.40 and -0.62 < y < 0.10 and math.sin(y * 34) > 0.3, K["lcoal"]))
        parts = [box((0, -0.18, 0), (0.55, 0.56, 0.30), 0.05, cloth),
                 glows(box((0, 0.27, 0.29), (0.47, 0.06, 0.03), 0.01, GOLD), (255, 240, 150)),
                 rod((-0.20, 0.36, 0), (-0.20, 0.47, 0), 0.03, K["grey"]), rod((0.20, 0.36, 0), (0.20, 0.47, 0), 0.03, K["grey"]),
                 rod((-0.23, 0.48, 0), (0.23, 0.48, 0), 0.04, K["grey"]),
                 glows(blob((0.36, 0.27, 0.33), (0.045, 0.045, 0.035), RED), (255, 190, 180))]
        for x in (-0.36, -0.20, -0.04, 0.12):                    # its knobs
            parts.append(rod((x, 0.27, 0.31), (x, 0.27, 0.37), 0.045, BLACK))
        for sx in (1, -1):
            for y in (0.33, -0.69):
                for z in (0.25, -0.25):                          # the metal corners
                    parts.append(blob((sx * 0.51, y, z), (0.07, 0.07, 0.07), K["stud"]))
        parts += whites([(-0.20, 0.06, 0.28), (0.20, 0.06, 0.28)], 0.10, 0.06)
        parts += mouth((0, -0.32, 0.30), 0.27, 0.19, (170, 24, 48), tongue=ROSE, teeth=2)
        parts += cheeks((-0.36, 0.36), -0.12, 0.30)
        return parts

    def stompy_boot():
        """an oxblood boot with yellow laces, a yellow stitch and a thick sole"""
        parts = [rod((0.14, -0.50, 0), (0.14, 0.42, 0), 0.27, painted(K["ox"], (lambda x, y, z: x > 0.34, K["dox"])), r2=0.29),
                 blob((-0.22, -0.42, 0), (0.42, 0.24, 0.27), K["ox"]),
                 ring((0.14, 0.44, 0), 0.27, 0.07, K["coal"]), blob((0.14, 0.42, 0), (0.24, 0.03, 0.24), BLACK),
                 box((-0.12, -0.60, 0), (0.54, 0.035, 0.29), 0.03, K["volt"]),
                 box((-0.12, -0.70, 0), (0.56, 0.075, 0.31), 0.04, painted(K["coal"], (lambda x, y, z: y < -0.72 and math.sin(x * 26) > 0.4, K["lcoal"]))),
                 ring((0.42, 0.50, 0), 0.07, 0.025, K["volt"], to=(0, 0, 1))]
        for y in (0.30, 0.17, 0.04):                             # the laces, crossed down its front (its toe points left)
            parts.append(rod((-0.13, y, 0.14), (-0.15, y - 0.09, -0.14), 0.026, K["volt"]))
            parts.append(rod((-0.13, y, -0.14), (-0.15, y - 0.09, 0.14), 0.026, K["volt"]))
        parts += whites([(-0.02, -0.12, 0.24), (0.24, -0.12, 0.25)], 0.09, 0.055)
        parts += grin(0.10, -0.33, 0.27, 0.09)
        parts += cheeks((-0.10, 0.32), -0.26, 0.24, r=0.05)
        return parts

    def safety_pin():
        """a big safety pin, its hot pink clasp a head"""
        parts = [blob((0, 0.24, 0), (0.46, 0.30, 0.24), painted(K["hot"], (lambda x, y, z: y < 0.02, K["dhot"])))]
        for s in (1, -1):
            parts.append(rod((s * 0.26, 0.10, 0), (s * 0.26, -0.44, 0), 0.055, K["stud"]))
            parts.append(rod((s * 0.24, 0.40, 0), (s * 0.34, 0.60, 0), 0.10, K["hot"], r2=0.015))   # its spiky ears
        prev = (-0.26, -0.44, 0)
        for k in range(1, 11):                                   # round the bottom
            a = math.pi + math.pi * k / 10
            pt = (0.26 * math.cos(a), -0.44 + 0.26 * math.sin(a), 0)
            parts += [rod(prev, pt, 0.055, K["stud"]), blob(pt, (0.055, 0.055, 0.055), K["stud"])]
            prev = pt
        parts.append(ring((0, -0.58, 0.02), 0.09, 0.04, K["grey"], to=(0, 0, 1)))                   # its coil
        parts += whites([(-0.18, 0.28, 0.19), (0.18, 0.28, 0.19)], 0.10, 0.06)
        parts += grin(0, 0.10, 0.225, 0.09)
        parts += cheeks((-0.31, 0.31), 0.13, 0.17)
        return parts

    return {"punk rock": punk_rock, "skunk": skunk, "rooster": rooster, "hedgehog": hedgehog, "guitar": guitar,
            "loud amp": loud_amp, "stompy boot": stompy_boot, "safety pin": safety_pin}


class _Models(dict):                       # (built on first use, inside Blender: make_pack.py's MODELS.get)
    def get(self, k, d=None):
        if not dict.__len__(self):
            self.update(_parts())
        return dict.get(self, k, d)


MODELS = _Models()

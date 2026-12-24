# SPDX-License-Identifier: GPL-3.0-only
"""The Christmas pack's pictures (tools/make_pack.py): Rainbow mode's own Christmas pack's (its tools/packs/christmas.py,
from RAINBOW_DIR, as crew_art.py takes the built-in friends' pictures), and each friend's 3D model (MODELS)."""
import importlib.util
import os
from pathlib import Path

_src = Path(os.environ["RAINBOW_DIR"]).resolve() / "tools" / "packs" / "christmas.py"
_spec = importlib.util.spec_from_file_location("rainbow_christmas", _src)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
PICTURES = _mod.PICTURES


# ------------------------------------------------------------------------------------------- the models ---
# Each friend modelled by hand, as blender_crew.py's are (the screen's coordinates: x right, y up, the slices from
# 0.66 down to -0.78, z toward you). Called by make_pack.py inside Blender.
def _parts():
    import math
    import numpy as np
    from blender_friends import (BLACK, WHITE, INK, RED, GREEN, DGREEN, YELLOW, GOLD, PINK, ROSE, CREAM, BROWN, ORANGE,
                                 SILVER, SKY, BLUE, LIME, blob, rod, ring, box, eye, eye_white, eyes, painted, smile,
                                 sing_at, glows, unit)
    from blender_crew import whites, cheeks, grin, iris
    FUR, DFUR, MUZ, ANTLER = (160, 104, 60), (112, 68, 38), (236, 210, 170), (214, 170, 110)
    GINGER, DGINGER, ICING = (196, 118, 56), (140, 76, 34), (255, 250, 240)
    SNOW, DSNOW, PINE, DPINE, WOOD = (244, 248, 255), (196, 210, 232), (40, 150, 80), (24, 104, 56), (150, 90, 50)

    def reindeer():
        """a young reindeer sitting: antlers, a red nose that glows while it sings, a bell on its collar"""
        parts = [blob((0, -0.44, 0), (0.42, 0.32, 0.34), painted(FUR, (lambda x, y, z: z > 0.18 and abs(x) < 0.22, MUZ))),
                 blob((0, 0.10, 0.02), (0.36, 0.32, 0.30), FUR),
                 blob((0, -0.02, 0.26), (0.20, 0.15, 0.13), painted(MUZ, (smile(0, -0.09, 0.3, 0.06), INK))),
                 glows(blob((0, 0.05, 0.38), (0.08, 0.07, 0.06), RED, rough=0.15), (255, 120, 110)),
                 ring((0, -0.20, 0.02), 0.27, 0.04, RED), blob((0, -0.28, 0.30), (0.06, 0.06, 0.06), GOLD)]
        for s in (1, -1):
            parts.append(blob((s * 0.40, 0.20, 0), (0.13, 0.06, 0.06), FUR, axis=(0, 0, 1), ang=s * 0.4))   # ears
            base = np.array((s * 0.16, 0.36, 0.0))
            parts.append(rod(tuple(base), (s * 0.30, 0.62, 0), 0.035, ANTLER))                  # antlers
            parts.append(rod((s * 0.24, 0.50, 0), (s * 0.42, 0.58, 0), 0.03, ANTLER))
            parts.append(rod((s * 0.28, 0.58, 0), (s * 0.24, 0.70, 0), 0.028, ANTLER))
            parts.append(blob((s * 0.22, -0.72, 0.20), (0.10, 0.06, 0.12), DFUR))               # feet
        parts += whites([(-0.14, 0.16, 0.26), (0.14, 0.16, 0.26)], 0.08, 0.05)
        parts += cheeks((-0.26, 0.26), 0.02, 0.26)
        return parts

    def gingerbread():
        """a gingerbread friend: icing at its hands and feet, three gumdrop buttons"""
        zig = lambda x, y, z: abs(((y * 18) % 2) - 1) * 0.06 + 0.0
        dough = painted(GINGER, (lambda x, y, z: y < -0.68 or abs(x) > 0.58, ICING))
        parts = [blob((0, -0.28, 0), (0.34, 0.32, 0.16), dough), blob((0, 0.26, 0), (0.30, 0.28, 0.16), GINGER)]
        for s in (1, -1):
            parts.append(rod((s * 0.26, -0.18, 0), (s * 0.66, -0.34, 0), 0.10, dough))          # arms
            parts.append(rod((s * 0.14, -0.50, 0), (s * 0.30, -0.78, 0), 0.11, dough))          # legs
        for y, c in ((-0.14, RED), (-0.30, GREEN), (-0.46, RED)):
            parts.append(blob((0, y, 0.15), (0.05, 0.05, 0.04), c))
        parts += eyes([(-0.11, 0.30, 0.13), (0.11, 0.30, 0.13)], 0.06)
        parts.append(blob((0, 0.15, 0.13), (0.10, 0.02, 0.03), ICING))                         # an icing smile
        sing_at((0, 0.16, 0.14), 0.09)
        parts += cheeks((-0.19, 0.19), 0.20, 0.13, r=0.05)
        return parts

    def snowy_owl():
        """a round snowy owl in a red scarf"""
        body = painted(SNOW, (lambda x, y, z: z < 0.2 and math.sin(x * 14) * math.sin(y * 13) > 0.7, DSNOW))
        parts = [blob((0, -0.20, 0), (0.50, 0.56, 0.42), body),
                 ring((0, -0.02, 0.0), 0.36, 0.07, RED), blob((0.20, -0.22, 0.30), (0.07, 0.16, 0.04), RED),
                 rod((0, 0.10, 0.40), (0, 0.02, 0.47), 0.045, ORANGE, r2=0.005)]
        for s in (1, -1):
            parts.append(rod((s * 0.30, 0.28, 0), (s * 0.42, 0.52, 0), 0.11, SNOW, r2=0.01))   # ear tufts
            parts.append(blob((s * 0.46, -0.26, 0.05), (0.12, 0.34, 0.20), DSNOW))            # wings
            parts.append(blob((s * 0.16, -0.76, 0.18), (0.09, 0.04, 0.09), ORANGE))           # feet
            parts += iris((s * 0.18, 0.20, 0.30), 0.12, (s * 0.1, 0, 1), 0.08, BLACK, white=YELLOW)
        sing_at((0, 0.06, 0.40), 0.08, front=-0.10)
        return parts

    def candy_cane():
        """a candy cane standing up, red and white stripes, its face on the crook"""
        stripe = lambda x, y, z: RED if math.sin((x + y) * 22) > 0 else WHITE
        parts = [rod((0.18, -0.78, 0), (0.18, 0.20, 0), 0.11, stripe)]
        prev = (0.18, 0.20)
        for k in range(1, 9):                                   # the crook, round to the left
            a = math.pi * k / 8
            pt = (-0.10 + 0.28 * math.cos(a), 0.20 + 0.28 * math.sin(a))
            parts.append(rod((prev[0], prev[1], 0), (pt[0], pt[1], 0), 0.11, stripe))
            parts.append(blob((pt[0], pt[1], 0), (0.11, 0.11, 0.11), stripe))
            prev = pt
        parts.append(blob((-0.10, 0.36, 0.06), (0.17, 0.15, 0.10), painted(WHITE, (smile(-0.10, 0.30, 0.1, 0.05), INK))))
        parts += eyes([(-0.17, 0.40, 0.14), (-0.03, 0.40, 0.14)], 0.045)
        parts += cheeks((-0.22, 0.02), 0.33, 0.12, r=0.035)
        return parts

    def stocking():
        """a Christmas stocking with a fluffy cuff, a gold star on it and a toy peeking out"""
        sock = painted(RED, (lambda x, y, z: z > 0.15 and abs(x + 0.06) + abs(y + 0.18) * 0.8 < 0.09, GOLD))
        parts = [rod((0, -0.42, 0), (0, 0.24, 0), 0.30, sock), blob((0, -0.42, 0), (0.30, 0.22, 0.30), sock),
                 blob((-0.26, -0.56, 0), (0.34, 0.20, 0.28), sock)]
        for k in range(10):                                     # the cuff
            a = 2 * math.pi * k / 10
            parts.append(blob((0.32 * math.cos(a), 0.30, 0.32 * math.sin(a)), (0.12, 0.12, 0.12), WHITE))
        parts += [blob((0.10, 0.50, -0.08), (0.12, 0.12, 0.12), (196, 140, 90)),               # a teddy peeking out
                  blob((0.02, 0.60, -0.08), (0.05, 0.05, 0.05), (196, 140, 90)), blob((0.18, 0.60, -0.08), (0.05, 0.05, 0.05), (196, 140, 90))]
        parts += whites([(-0.11, 0.02, 0.28), (0.11, 0.02, 0.28)], 0.07, 0.045)
        parts += grin(0, -0.12, 0.30, 0.08)
        parts += cheeks((-0.20, 0.20), -0.06, 0.27, r=0.05)
        return parts

    def sleigh():
        """a red sleigh on curled gold runners, a sack of presents (no face: it sings with notes)"""
        parts = [box((0.05, -0.28, 0), (0.52, 0.18, 0.26), 0.08, painted(RED, (lambda x, y, z: abs(y + 0.30) < 0.03, GOLD))),
                 box((-0.44, -0.10, 0), (0.10, 0.30, 0.26), 0.06, RED),                          # its back
                 blob((0.20, 0.04, 0), (0.28, 0.24, 0.20), (150, 92, 46)),                        # the sack
                 box((-0.08, 0.04, 0.06), (0.12, 0.12, 0.12), 0.02, painted(BLUE, (lambda x, y, z: abs(x + 0.08) < 0.02, YELLOW))),
                 box((0.08, 0.20, -0.06), (0.10, 0.10, 0.10), 0.02, painted(GREEN, (lambda x, y, z: abs(x - 0.08) < 0.02, RED)))]
        for s in (1, -1):
            parts.append(rod((-0.46, -0.66, s * 0.22), (0.56, -0.66, s * 0.22), 0.04, GOLD))      # the runners
            parts.append(ring((0.62, -0.58, s * 0.22), 0.09, 0.035, GOLD, to=(0, 0, 1)))
            for x in (-0.30, 0.36):
                parts.append(rod((x, -0.64, s * 0.22), (x, -0.44, s * 0.22), 0.03, GOLD))
        return parts

    def christmas_tree():
        """a Christmas tree in a pot: a star on top and lights that glow while it sings, and a face"""
        lights = [(RED, (-0.22, -0.30)), (BLUE, (0.24, -0.42)), (YELLOW, (0.05, -0.10)), (PINK, (-0.14, 0.12)),
                  (BLUE, (0.12, 0.30)), (RED, (0.30, -0.06))]
        parts = [rod((0, -0.78, 0), (0, -0.60, 0), 0.20, (196, 80, 60), r2=0.24), rod((0, -0.62, 0), (0, -0.52, 0), 0.08, WOOD)]
        for y0, h, r in ((-0.56, 0.40, 0.50), (-0.26, 0.38, 0.40), (0.02, 0.34, 0.28)):
            parts.append(rod((0, y0, 0), (0, y0 + h, 0), r, painted(PINE, (lambda x, y, z: y < -0.5, DPINE)), r2=0.03))
        for c, (x, y) in lights:
            z = 0.42 * (0.55 - y) / 1.0 if y < 0 else 0.30 * (0.6 - y)
            ball = blob((x, y, max(0.12, z)), (0.05, 0.05, 0.05), c, rough=0.15)
            parts.append(ball if c == BLUE else glows(ball, tuple(min(255, v + 90) for v in c)))   # (the blue ones
                                                                 # stay as they are: all of them is too much to light)
        parts.append(glows(blob((0, 0.44, 0), (0.10, 0.10, 0.05), GOLD),
                           lambda x, y, z: (255, 250, 170) if y > 0.42 else None))               # the star
        parts += whites([(-0.10, -0.24, 0.30), (0.10, -0.24, 0.30)], 0.07, 0.045)
        parts += grin(0, -0.38, 0.30, 0.07)
        return parts

    return {"reindeer": reindeer, "gingerbread": gingerbread, "snowy owl": snowy_owl, "candy cane": candy_cane,
            "stocking": stocking, "sleigh": sleigh, "christmas tree": christmas_tree}


class _Models(dict):                       # (built on first use, inside Blender: make_pack.py's MODELS.get)
    def get(self, k, d=None):
        if not dict.__len__(self):
            self.update(_parts())
        return dict.get(self, k, d)


MODELS = _Models()

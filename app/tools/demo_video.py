#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: a short video of what it does, in two versions: YouTube's (1920 by 1080) and Reddit's (1080 by 1350).

First the opening (tools/intro_video.py, 31 s): Rainbow mode's friends find a portal of rainbow waves and come
through it into Rainbow Wave land in 3D. Then the tour (101 s), from the host build itself: the FM-1's screen and sound
as the simulator plays a demo (a tune, the friends, the wave names, the pedals, the engines, the buddy, the colors,
ALGORITHM, LOOP and two games), with a caption over each part and the control it shows, a title at its start and the
site at the end.

The tour is a timeline (DEMO below: when, and what the hands do). It is written out as a host script that takes the
screen every 40 ms (25 frames a second) and records the sound, each command costing the simulated time it takes, so
the frames and the sound stay together. The opening's sound is the host build too, a friend a part, mixed. Each frame
is laid out for each version (LAYOUTS) and ffmpeg makes the MP4s.

Needs the host build (python3 base/tools/build.py app --host), the friends' 3D pictures (python3
app/tools/intro_sprites.py, Blender), Pillow, numpy and ffmpeg. From the top:

    python3 app/tools/demo_video.py      (writes app/build/demo/rainbow-wave-youtube.mp4 and -reddit.mp4)
"""
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP / "tools"))
from site_page import RAINBOW, font  # noqa: E402

FPS, STEP = 25, 40                       # frames a second, ms a frame
W, H = 1080, 1350
BG, PANEL, INK, OUTLINE = (28, 18, 48), (58, 40, 86), (255, 244, 224), (42, 22, 56)
BOLD = "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf"
REG = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
SITE = "joshbartlettband-web.github.io/rainbow-wave"

# the demo: (seconds into the video, host command). Keys: 0 is F3, 7 C4, 14 G4, 19 C5
DEMO = []


def at(t, *cmds):
    for c in cmds:
        DEMO.append((t, c))


def note(t, k, dur=0.38):
    at(t, f"key {k} down")
    at(t + dur, f"key {k} up")


def tune(t, keys, beat=0.45, dur=0.38):
    for i, k in enumerate(keys):
        note(t + i * beat, k, dur)
    return t + len(keys) * beat


# the title: Ducky plays up the C chord, then holds it
for i, k in enumerate((7, 11, 14, 19)):
    note(0.3 + 0.4 * i, k, 0.35)
for k in (7, 11, 14):
    note(2.0, k, 1.3)
# 102 friends: Ducky plays Twinkle's first two lines
tune(3.8, (7, 7, 14, 14, 16, 16, 14, 12, 12, 11, 11, 9, 9, 7))
# the parade: PRESETS on, a friend at a time, two notes each
t = 11.0
for d, keys in ((1, (14, 19)), (10, (11, 16)), (2, (0, 7)), (11, (14, 19)), (16, (7, 11)), (8, (2, 7))):
    at(t, f"turn PRESET {d} 1")
    note(t + 0.35, keys[0], 0.45)
    note(t + 0.95, keys[1], 0.55)
    t += 1.7
at(21.4, "turn PRESET -48 1")            # back to Ducky
# KNOB 1: the waves by name, a note each step
at(22.0, "turn K1 -6 1")
for i in range(11):
    note(22.3 + 0.5 * i, 11, 0.4)
    if i:
        at(22.3 + 0.5 * i, "turn K1 1 1")
at(27.8, "turn K1 -4 1")
# the pedals: a riff, ECHO, CHORUS, then CRUSH on, then all off
for i in range(25):
    note(28.2 + 0.3 * i, (7, 11, 14, 11)[i % 4], 0.22)
at(29.0, "tap FX")
at(30.6, "tap SEL")
at(32.2, "tap GLO")
at(35.0, "tap FX", "tap FX", "tap SEL", "tap SEL", "tap GLO", "tap GLO")
# the engines: Butterfly's FM bell, Robot's CHIP chords, Owl's AIR
at(36.0, "turn PRESET 24 1")             # Butterfly
for t, k, d in ((36.4, 19, 0.6), (37.2, 14, 0.6), (38.0, 23, 0.9)):
    note(t, k, d)
at(39.3, "turn PRESET 2 1")              # Robot
for t, k in ((39.6, 7), (40.6, 12), (41.6, 14)):
    note(t, k, 0.9)
at(42.8, "turn PRESET 9 1")              # Owl
note(43.1, 14, 1.4)
note(44.7, 19, 1.5)
# the buddy: Boombox, its buddy down, then up
at(46.5, "turn PRESET -22 1")
for i in range(15):
    note(46.9 + 0.45 * i, (0, 3, 5, 7, 5)[i % 5], 0.35)
at(48.0, "press HOME", "turn K4 -12 50", "release HOME")
at(50.4, "press HOME", "turn K4 16 50", "release HOME")
# the colors: HOME and KNOB 1, a step a second (HOME let go at once, so the band names the color, not the numbers)
for i in range(5):
    at(53.9 + 0.9 * i, "press HOME", "turn K1 1 1", "release HOME")
at(58.5, "press HOME", "turn K1 -5 1", "release HOME")
for i in range(10):
    note(53.8 + 0.5 * i, (7, 14, 12, 11, 9)[i % 5], 0.4)
# ALGORITHM: Piano Pal, 3 FRIENDS' chords, then STRUM
at(59.5, "turn PRESET 66 1")
at(60.0, "turn ALGO 1 1")
for t, k in ((60.8, 7), (61.6, 12), (62.4, 14)):
    note(t, k, 0.7)
at(63.3, "turn ALGO 1 1")
for t, b in ((63.8, 1), (65.1, 3)):
    at(t, f"key {b} down", "strum 0 9 70")
    at(t + 1.1, f"key {b} up")
# LOOP: REC, four clicks, two bars of a tune on Piano Pal, round again; REC half way round: a sparkly layer on top
at(66.5, "turn ALGO 2 1")
at(67.0, "tap REC")                      # (clicks at 67.0, 67.6, 68.2, 68.8; it records from 69.4)
BEAT = 0.6
for b, k, d in ((0, 7, 0.4), (1, 11, 0.4), (2, 14, 0.4), (3, 19, 0.8), (4, 16, 0.4), (5, 14, 0.25), (5.5, 11, 0.25),
                (6, 9, 1.0)):
    note(69.42 + b * BEAT, k, d)
at(76.6, "tap REC")                      # (the loop came round at 74.2: half way, at beat 4)
for t, k in ((76.9, 23), (77.5, 26), (78.1, 31), (79.3, 23), (79.9, 26), (80.5, 28)):
    note(t, k, 0.25)
# the games: FOLLOW (Twinkle, its lit keys), then ECHO BEAT (ta ta ta, two clicks, tapped back)
at(84.0, "turn ALGO 2 1")
tune(85.0, (7, 7, 14, 14, 16, 16, 14))
at(88.6, "turn ALGO 3 1")
note(88.9, 3, 0.1)                       # (the card away, so the staff shows)
for t in (92.0, 92.5, 93.0):
    note(t, 3, 0.12)
# the end: back to 1 FRIEND and Ducky, a chord
at(94.5, "turn ALGO -9 1", "turn PRESET -79 1")
for k in (7, 11, 14, 19):
    note(95.1, k, 4.5)
END = 101.5

# what each part says, and the control it shows
CAPTIONS = [(3.5, 11.0, "102 friends from Rainbow mode. Each one is a sound that changes shape as it plays.", "THE KEYS"),
            (11.0, 21.4, "Turn PRESETS to meet them, each one built in 3D and turning in rainbow lines.", "PRESETS"),
            (21.4, 28.0, "KNOB 1 picks one of the friend's 16 waves. The screen names it and draws it.", "KNOB 1"),
            (28.0, 36.0, "The top row is a pedalboard: echo, chorus, crush and more. The picture changes too.",
             "FX SEL GLO"),
            (36.0, 46.5, "A few friends have engines of their own: Butterfly's FM bell, Robot's chip chords, "
             "Owl's breath.", "PRESETS"),
            (46.5, 53.5, "Every friend has a buddy, a second wave picked by hand. Hold HOME and turn KNOB 4.",
             "HOME + KNOB 4"),
            (53.5, 59.5, "Hold HOME and turn KNOB 1 for the colors.", "HOME + KNOB 1"),
            (59.5, 66.5, "ALGORITHM changes how the keys play: big chords, a strum, an accordion...", "ALGORITHM"),
            (66.5, 76.5, "...and LOOP. Four clicks, then two bars go round and round.", "REC"),
            (76.5, 84.0, "REC again while it plays adds a layer on top. SEQ takes one away.", "REC"),
            (84.0, 88.5, "Then six games. FOLLOW lights the next key of a song.", "ALGORITHM"),
            (88.5, 94.5, "In ECHO BEAT the friend plays a rhythm, written on a staff. Two clicks, then tap it back.",
             "ANY KEY")]
TITLE_END, OUTRO = 3.5, 95.5


def cost(cmd):
    """the simulated ms a host command takes (base/host/plat_host.c)"""
    w = cmd.split()
    if w[0] == "key" or w[0] in ("press", "release"):
        return 2
    if w[0] == "tap":
        return 80
    if w[0] == "turn":
        return abs(int(w[2])) * (int(w[3]) if len(w) > 3 else 80)
    if w[0] == "strum":
        return (abs(int(w[2]) - int(w[1])) + 1) * (int(w[3]) if len(w) > 3 else 25) + 2
    return 0


def script(path):
    """the host script: the boot, then a frame every STEP ms with the demo's commands between"""
    lines, now, events = ["wait 3000", "wav demo.wav"], 0, sorted(DEMO, key=lambda e: e[0])
    j = 0
    for f in range(int(END * FPS)):
        frame_ms = f * STEP
        while j < len(events) and events[j][0] * 1000 <= frame_ms:
            lines.append(events[j][1])
            now += cost(events[j][1])
            j += 1
        if frame_ms > now:
            lines.append(f"wait {frame_ms - now}")
            now = frame_ms
        lines.append(f"fbdump f{f:05d}.raw")
    lines.append("wavstop")
    path.write_text("\n".join(lines) + "\n")


# ------------------------------------------------------------------- the frames ---
F = font()
_FONTS = {}


def ttf(path, size):
    if (path, size) not in _FONTS:
        _FONTS[path, size] = ImageFont.truetype(path, size)
    return _FONTS[path, size]


def pixel_text(d, x, y, s, sc, cols=None, bob=None):
    """the band's letters, a dark edge under each, a color each (or white); bob(i): how far letter i rides up"""
    for pas in (0, 1):
        for i, ch in enumerate(s):
            if ch == " " or ch not in F:
                continue
            g, dy = F[ch], (bob(i) if bob else 0)
            for gy in range(7):
                for gx in range(5):
                    if g[gy] >> (4 - gx) & 1:
                        px, py = x + (i * 6 + gx) * sc, y + gy * sc + dy
                        if pas == 0:
                            d.rectangle((px - sc // 2, py - sc // 2, px + sc + sc // 2 - 1, py + sc + sc // 2 - 1),
                                        fill=OUTLINE)
                        else:
                            d.rectangle((px, py, px + sc - 1, py + sc - 1),
                                        fill=(cols[i % len(cols)] if cols else (255, 255, 255)))


def pixel_w(s, sc):
    return (len(s) * 6 - 1) * sc


def ducky_table():
    """Ducky's wavetable as the FM-1 builds it (crew.c's ducky, wt.c's build_into): each of 16 waves sampled 512
    times, its first 64 harmonics taken and put back together in 256 samples, each as loud at its peak as the next"""
    x = np.arange(512) / 512
    h = np.arange(1, 65)
    k = np.arange(256) / 256
    out = []
    for f in range(16):
        t = f / 15
        w = np.where(x < 0.5 + (0.1 - 0.5) * t, 1.0, -1.0) * 0.8 + np.where(x < 0.5, 4 * x - 1, 3 - 4 * x) * 0.2
        ph = 2 * np.pi * np.outer(h, x)
        s_, c_ = (w * np.sin(ph)).sum(1) * 2 / 512, (w * np.cos(ph)).sum(1) * 2 / 512
        v = (s_[:, None] * np.sin(2 * np.pi * np.outer(h, k)) + c_[:, None] * np.cos(2 * np.pi * np.outer(h, k))).sum(0)
        out.append(v / np.abs(v).max())
    return np.array(out)


TABLE = ducky_table()
FW_PAL = [(0xEC, 0x34, 0x40), (0xFF, 0x8C, 0x1E), (0xFF, 0xD8, 0x2E), (0x50, 0xC8, 0x5A), (0x38, 0x80, 0xF4),
          (0x96, 0x58, 0xE2)]
FW_DARK = (0x12, 0x0A, 0x24)
SOUND = {"level": None, "flow": None, "off": 0.0}   # the soundtrack's level and the lines' drift, a value a frame;
                                                    # off: where the tour starts in it (main)


def hear(path):
    """the soundtrack's level a frame at a time, as the FM-1 takes its own (wt.c): each 5.8 ms block's peak, smoothed
    by a fifth a block; and how far the lines have drifted by each frame (screen.c's flow: slow at rest, faster while
    something plays)"""
    import wave
    with wave.open(str(path)) as wf:
        a = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).reshape(-1, wf.getnchannels())
        rate = wf.getframerate()
    a = np.abs(a.astype(np.float32)).max(1) / 32768
    blk = int(rate * 256 / 44100)
    pk = a[:len(a) // blk * blk].reshape(-1, blk).max(1)
    sm, v = np.empty_like(pk), 0.0
    for i, p in enumerate(pk):
        v += (p - v) * 0.2
        sm[i] = v
    sm = np.clip(sm / max(1e-6, np.percentile(sm, 97)) * 0.9, 0, 1)
    per = rate / blk / FPS                     # (blocks a frame)
    n = int(len(sm) / per)
    level = np.array([sm[int(i * per):int((i + 1) * per)].mean() for i in range(n)])
    flow = np.cumsum(np.where(level > 0.15, 0.24, 0.09) / FPS)
    SOUND.update(level=level, flow=flow)


def sound_at(t, off=None):
    """the soundtrack's level at t in the tour (0..1) and how far the lines have drifted"""
    if SOUND["level"] is None:
        return 0.25, 0.12 * t
    i = min(len(SOUND["level"]) - 1, max(0, int((t + (SOUND["off"] if off is None else off)) * FPS)))
    return float(SOUND["level"][i]), float(SOUND["flow"][i])


def fw_lines(d, t, top, bottom, w, n=22, width=3):
    """the FM-1's lines (screen.c), across the bottom: each line a ripple of one of Ducky's waves (the back line the
    last, the front the first), fading to the sides, all rolling on together, a slow swell running back, swelling
    with the sound; the RAINBOW colors from the front's red to the back's violet, each line's fill hiding those
    behind it"""
    lv, flow = sound_at(t)
    xs = np.arange(-6, w + 12, 6, dtype=np.float64)
    u = np.clip(xs / w, 0, 1)
    taper = np.sqrt(np.sin(np.pi * u))
    cycles = max(1, round(w / 1080))
    swell = (t % 3.2) / 3.2
    sc = (bottom - top) / 110                  # (the screen's 240 rows to this strip's height)
    amp = (3.5 + 22 * lv) * sc * 1.15
    for dd in range(n):                        # back to front
        z = dd / (n - 1)
        g = 1 - z
        base = top + 12 * sc + (bottom - top - 4 * sc) * z ** 1.25 \
            + (2.5 + 4 * lv) * sc * 0.6 * math.sin(2 * math.pi * (swell - g * 1.5))
        fp = g * 15                            # (the back line the table's last wave, the front its first)
        f0 = min(14, int(fp))
        fr = fp - f0
        si = ((u * cycles + flow + g * 0.35 + 2.0) * 256) % 256
        j = si.astype(int)
        e = si - j
        wa = TABLE[f0][j] + (TABLE[f0][(j + 1) % 256] - TABLE[f0][j]) * e
        wb = TABLE[f0 + 1][j] + (TABLE[f0 + 1][(j + 1) % 256] - TABLE[f0 + 1][j]) * e
        wv = wa + (wb - wa) * fr
        ys = base - (wv * 0.8 + 0.25) * amp * (0.45 + 0.55 * z) * taper
        p = g * 5                              # the palette: 0 the front .. 5 the back
        i0 = min(4, int(p))
        col = tuple(int(a + (b - a) * (p - i0)) for a, b in zip(FW_PAL[i0], FW_PAL[i0 + 1]))
        fill = tuple(int(c + (k - c) * (0.6 + 0.25 * g)) for c, k in zip(col, FW_DARK))
        pts = list(zip(xs.tolist(), ys.tolist()))
        d.polygon(pts + [(w + 12, bottom + 40), (-6, bottom + 40)], fill=fill)
        d.line(pts, fill=col, width=width)


def wrap(d, text, fnt, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        nxt = (cur + " " + w).strip()
        if d.textlength(nxt, font=fnt) <= width:
            cur = nxt
        else:
            lines.append(cur)
            cur = w
    return lines + [cur]


def screen_img(raw):
    a = np.frombuffer(raw, ">u2").reshape(240, 240).astype(np.uint32)
    rgb = np.stack([(a >> 11 & 31) * 255 // 31, (a >> 5 & 63) * 255 // 63, (a & 31) * 255 // 31], -1).astype(np.uint8)
    return Image.fromarray(rgb)


# the two versions: where things go. Reddit's is four by five (the screen under its caption); YouTube's sixteen by nine
# (the screen on the left, the caption beside it)
LAYOUTS = {
    "reddit": dict(W=1080, H=1350, bezel=(90, 300, 990, 1200), scr=(120, 330, 840), cap=(60, 52, 960, 52, 64),
                   pill=(540, 1222), lines=1232, title=(260, 200, 700, 980, 22), outro=(150, 180, 520, 360, 910, 1090, 20)),
    "youtube": dict(W=1920, H=1080, bezel=(90, 90, 990, 990), scr=(120, 120, 840), cap=(1070, 300, 780, 58, 72),
                    pill=(1460, None), lines=996, title=(170, 200, 640, 860, 22), outro=(40, 170, 400, 300, 735, 860, 20)),
}


def frame(scr, t, L=LAYOUTS["reddit"]):
    W, H = L["W"], L["H"]
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    fw_lines(d, t, L["lines"], H, W, n=16, width=3)   # (under the rest: the pill sits on them)
    cap = next((c for c in CAPTIONS if c[0] <= t < c[1]), None)
    x0, y0, x1, y1 = L["bezel"]                 # the screen, in its bezel
    d.rounded_rectangle((x0, y0, x1, y1), 48, fill=PANEL, outline=(93, 70, 136), width=4)
    sx, sy, ss = L["scr"]
    im.paste(scr.resize((ss, ss), Image.NEAREST), (sx, sy))
    if cap:
        cx, cy, cw, size, lead = L["cap"]
        fnt = ttf(BOLD, size)
        a = min(1.0, (t - cap[0]) / 0.3)
        col = tuple(int(BG[k] + (INK[k] - BG[k]) * a) for k in range(3))
        lines = wrap(d, cap[2], fnt, cw)
        for n, line in enumerate(lines):
            d.text((cx, cy + n * lead), line, fill=col, font=fnt)
        sc = 7                           # the control, in the band's letters on a pill
        w = pixel_w(cap[3], sc)
        pcx, py = L["pill"]
        py = py if py is not None else cy + len(lines) * lead + 50
        d.rounded_rectangle((pcx - w // 2 - 34, py, pcx + w // 2 + 34, py + 7 * sc + 34), 40, fill=(255, 216, 46))
        pixel_text(d, pcx - w // 2, py + 17, cap[3], sc)
    if t < TITLE_END + 0.4 or t >= OUTRO:      # the title and the end, over it all
        a = 1.0 if t < TITLE_END else max(0.0, 1 - (t - TITLE_END) / 0.4) if t < OUTRO else min(1.0, (t - OUTRO) / 0.5)
        card = Image.new("RGB", (W, H), BG)
        c = ImageDraw.Draw(card)
        if t < OUTRO:
            ty, gap, sub, wy, sc = L["title"]
            fw_lines(c, t, wy, H, W, n=30, width=4)
            for k, word in enumerate(("RAINBOW", "WAVE")):
                pixel_text(c, (W - pixel_w(word, sc)) // 2, ty + k * gap, word, sc, RAINBOW[k * 7:] + RAINBOW,
                           lambda i, k=k: int(10 * math.sin(t * 4 + (i + 7 * k) * 0.7)))
            f2 = ttf(REG, 46)
            for n, line in enumerate(("A wavetable synth for kids,", "on the M-VAVE FM-1")):
                c.text(((W - c.textlength(line, font=f2)) // 2, sub + n * 62), line, fill=INK, font=f2)
        else:
            ty, gap, sy2, ssz, ty2, wy, sc = L["outro"]
            fw_lines(c, t, wy, H, W, n=30, width=4)
            for k, word in enumerate(("TRY IT", "FREE")):
                pixel_text(c, (W - pixel_w(word, sc)) // 2, ty + k * gap, word, sc, RAINBOW[k * 3:] + RAINBOW,
                           lambda i, k=k: int(9 * math.sin(t * 4 + (i + 6 * k) * 0.7)))
            card.paste(scr.resize((ssz, ssz), Image.NEAREST), ((W - ssz) // 2, sy2))
            f2, f3 = ttf(BOLD, 38), ttf(REG, 34)
            for y, line, fn in ((ty2, "in your browser, or on an FM-1:", f3), (ty2 + 55, SITE, f2)):
                c.text(((W - c.textlength(line, font=fn)) // 2, y), line, fill=INK, font=fn)
        im = Image.blend(im, card, a)
    return im


def run_host(script_lines, where):
    where.mkdir(parents=True, exist_ok=True)
    (where / "s.txt").write_text("\n".join(script_lines) + "\n")
    subprocess.run([str(APP / "build" / "host" / "wave_host"), str(where / "s.txt"), str(where)], check=True,
                   capture_output=True)


def part_script(preset, pedals, events, length):
    """a host script that plays a part of the opening's sound, recorded from its start"""
    lines, now = ["wait 3000"] + ([f"turn PRESET {preset} 1"] if preset else []) + \
        [x for p in pedals for x in (p, "wait 80")] + ["wait 600", "wav part.wav"], 0
    for t, cmd in sorted(events, key=lambda e: e[0]):
        ms = int(round(t * 1000))
        if ms > now:
            lines.append(f"wait {ms - now}")
            now = ms
        lines.append(cmd)
        now += cost(cmd)
    lines += [f"wait {max(1, int(length * 1000) - now)}", "wavstop"]
    return lines


def main():
    import intro_video as IV
    out = APP / "build" / "demo"
    for sub in ("tour", "audio"):
        if (out / sub).exists():
            shutil.rmtree(out / sub)
    # the tour: the screen every 40 ms and its sound
    (out / "tour").mkdir(parents=True)
    script(out / "tour" / "demo.txt")
    subprocess.run([str(APP / "build" / "host" / "wave_host"), str(out / "tour" / "demo.txt"), str(out / "tour")],
                   check=True, capture_output=True)
    # the opening's sound: each part a friend in the host build, then all of it together with the tour's after it
    parts = IV.audio_parts()
    for name, preset, pedals, events in parts:
        run_host(part_script(preset, pedals, events, IV.LENGTH), out / "audio" / name)
    weights = {"a": 1.0, "b": 1.0, "pops": 0.6, "bass": 0.9, "drums": 0.8, "chords": 0.6}
    ins = sum((["-i", str(out / "audio" / n / "part.wav")] for n, *_ in parts), []) + ["-i", str(out / "tour" / "demo.wav")]
    k = len(parts)
    mix = (f"{''.join(f'[{i}]' for i in range(k))}amix=inputs={k}:normalize=0:weights="
           f"{' '.join(str(0.55 * weights[n]) for n, *_ in parts)},atrim=0:{IV.LENGTH},asetpts=N/SR/TB[i];"
           f"[i][{k}]concat=n=2:v=0:a=1,loudnorm=I=-16:TP=-1.5[o]")
    sound = out / "audio" / "all.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + ins + ["-filter_complex", mix, "-map", "[o]", "-ar", "48000",
                                                                    str(sound)], check=True)
    hear(sound)                          # the lines answer the soundtrack: the tour's and the opening's land
    SOUND["off"] = IV.LENGTH
    IV.level = lambda t: sound_at(t, 0.0)[0]
    # the pictures, both versions at once
    looks = {v: (L, IV.Look(L["W"], L["H"])) for v, L in LAYOUTS.items()}
    first = screen_img((out / "tour" / "f00000.raw").read_bytes())
    tour0 = {v: frame(first, 0.0, L) for v, (L, _) in looks.items()}
    ffs = {}
    for v, (L, _) in looks.items():
        ffs[v] = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                                   f"{L['W']}x{L['H']}", "-r", str(FPS), "-i", "-", "-i", str(sound), "-c:v", "libx264",
                                   "-preset", "veryslow", "-crf", "30", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a",
                                   "160k", "-shortest", "-movflags", "+faststart", str(out / f"rainbow-wave-{v}.mp4")],
                                  stdin=subprocess.PIPE)
    n0, n1 = int(IV.LENGTH * FPS), int(END * FPS)
    for f in range(n0):
        for v, (L, look) in looks.items():
            ffs[v].stdin.write(IV.frame(f / FPS, look, tour0[v]).tobytes())
    for f in range(n1):
        raw = out / "tour" / f"f{f:05d}.raw"
        scr = screen_img(raw.read_bytes())
        for v, (L, _) in looks.items():
            im = frame(scr, f / FPS, L)
            ffs[v].stdin.write(im.tobytes())
            if f == int(5 * FPS):
                im.save(out / f"poster-{v}.png")
        raw.unlink()
    for v, ff in ffs.items():
        ff.stdin.close()
        if ff.wait():
            raise SystemExit("ffmpeg failed")
        mp4 = out / f"rainbow-wave-{v}.mp4"
        print(f"{mp4}: {(n0 + n1) / FPS:.0f} s, {mp4.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()

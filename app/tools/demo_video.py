#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: a short video of what it does, in two versions: YouTube's (1920 by 1080) and Reddit's (1080 by 1350).

First the opening (tools/intro_video.py, 24 s): Rainbow mode's friends find a portal of rainbow waves and come
through it into Rainbow Wave land in 3D. Then the tour (73 s), from the host build itself: the FM-1's screen and sound
as the simulator plays a demo (a tune, the friends, the wave names, the pedals, the buddy, the colors, ALGORITHM and
two games), with a caption over each part and the control it shows, a title at its start and the site at the end.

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
# the buddy: Boombox, its buddy down, then up
at(36.0, "turn PRESET 13 1")
for i in range(15):
    note(36.4 + 0.45 * i, (0, 3, 5, 7, 5)[i % 5], 0.35)
at(37.5, "press HOME", "turn K4 -12 50", "release HOME")
at(39.9, "press HOME", "turn K4 16 50", "release HOME")
# the colors: HOME and KNOB 1, a step a second (HOME let go at once, so the band names the color, not the numbers)
for i in range(5):
    at(43.4 + 0.9 * i, "press HOME", "turn K1 1 1", "release HOME")
at(48.0, "press HOME", "turn K1 -5 1", "release HOME")
for i in range(10):
    note(43.3 + 0.5 * i, (7, 14, 12, 11, 9)[i % 5], 0.4)
# ALGORITHM: Piano Pal, 3 FRIENDS' chords, then STRUM
at(49.0, "turn PRESET 66 1")
at(49.5, "turn ALGO 1 1")
for t, k in ((50.3, 7), (51.1, 12), (51.9, 14)):
    note(t, k, 0.7)
at(52.8, "turn ALGO 1 1")
for t, b in ((53.3, 1), (54.6, 3)):
    at(t, f"key {b} down", "strum 0 9 70")
    at(t + 1.1, f"key {b} up")
# the games: FOLLOW (Twinkle, its lit keys), then ECHO BEAT (ta ta ta, tapped back)
at(56.0, "turn ALGO 3 1")
tune(57.0, (7, 7, 14, 14, 16, 16, 14))
at(60.6, "turn ALGO 3 1")
note(60.9, 3, 0.1)                       # (the card away, so the staff shows)
for t in (63.3, 63.8, 64.3):
    note(t, 3, 0.12)
# the end: back to 1 FRIEND and Ducky, a chord
at(66.0, "turn ALGO -8 1", "turn PRESET -79 1")
for k in (7, 11, 14, 19):
    note(66.6, k, 4.5)
END = 73.0

# what each part says, and the control it shows
CAPTIONS = [(3.5, 11.0, "102 friends from Rainbow mode. Each one is a sound that changes shape as it plays.", "THE KEYS"),
            (11.0, 21.4, "Turn PRESETS to meet them, each one built in 3D and turning in rainbow lines.", "PRESETS"),
            (21.4, 28.0, "KNOB 1 picks one of the friend's 16 waves, and the screen names it.", "KNOB 1"),
            (28.0, 36.0, "The top row is a pedalboard: echo, chorus, crush and more. The picture changes too.",
             "FX SEL GLO"),
            (36.0, 43.0, "Every friend has a buddy, a second wave picked by hand. Hold HOME and turn KNOB 4.",
             "HOME + KNOB 4"),
            (43.0, 49.0, "Hold HOME and turn KNOB 1 for the colors.", "HOME + KNOB 1"),
            (49.0, 56.0, "ALGORITHM changes how the keys play: big chords, a strum, an accordion...", "ALGORITHM"),
            (56.0, 60.5, "...and six games. FOLLOW lights the next key of a song.", "ALGORITHM"),
            (60.5, 66.5, "In ECHO BEAT the friend plays a rhythm, written on a staff. Tap it back.", "ANY KEY")]
TITLE_END, OUTRO = 3.5, 67.0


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


def waves(d, t, y0, rows=7, amp=10, gap=14, width=7, w=None):
    cols = ["#ec3440", "#ff8c1e", "#ffd82e", "#50c85a", "#24c4be", "#3880f4", "#9658e2", "#ff6fb5"]
    for r in range(rows):
        per, sp = 180 + 40 * (r % 3), (60 + 25 * r) * (1 if r % 2 else -1)
        pts = [(x, y0 + r * gap + amp * math.sin((x + sp * t) / per * 2 * math.pi)) for x in range(-10, (w or W) + 12, 12)]
        d.line(pts, fill=cols[r % len(cols)], width=width, joint="curve")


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
                   pill=(540, 1222), wave=1306, title=(260, 200, 700, 980, 22), outro=(150, 180, 520, 360, 910, 1090, 20)),
    "youtube": dict(W=1920, H=1080, bezel=(90, 90, 990, 990), scr=(120, 120, 840), cap=(1070, 300, 780, 58, 72),
                    pill=(1460, None), wave=1030, title=(170, 200, 640, 860, 22), outro=(40, 170, 400, 300, 735, 860, 20)),
}


def frame(scr, t, L=LAYOUTS["reddit"]):
    W, H = L["W"], L["H"]
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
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
    waves(d, t, L["wave"], rows=3, amp=8, gap=13, width=6, w=W)
    if t < TITLE_END + 0.4 or t >= OUTRO:      # the title and the end, over it all
        a = 1.0 if t < TITLE_END else max(0.0, 1 - (t - TITLE_END) / 0.4) if t < OUTRO else min(1.0, (t - OUTRO) / 0.5)
        card = Image.new("RGB", (W, H), BG)
        c = ImageDraw.Draw(card)
        if t < OUTRO:
            ty, gap, sub, wy, sc = L["title"]
            waves(c, t, wy, rows=8, amp=16, gap=30, width=9, w=W)
            for k, word in enumerate(("RAINBOW", "WAVE")):
                pixel_text(c, (W - pixel_w(word, sc)) // 2, ty + k * gap, word, sc, RAINBOW[k * 7:] + RAINBOW,
                           lambda i, k=k: int(10 * math.sin(t * 4 + (i + 7 * k) * 0.7)))
            f2 = ttf(REG, 46)
            for n, line in enumerate(("A wavetable synth for kids,", "on the M-VAVE FM-1")):
                c.text(((W - c.textlength(line, font=f2)) // 2, sub + n * 62), line, fill=INK, font=f2)
        else:
            ty, gap, sy2, ssz, ty2, wy, sc = L["outro"]
            waves(c, t, wy, rows=8, amp=16, gap=30, width=9, w=W)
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

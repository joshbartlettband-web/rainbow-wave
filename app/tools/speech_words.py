#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Rainbow Wave: words for ten friends to say, as wavetables (app/dsp/speech_words.h).

The words are LPC10 speech from Texas Instruments' talking toys, as Mutable Instruments Plaits keeps them
(plaits/dsp/speech/lpc_speech_synth_words.cc, Emilie Gillet, MIT licence: the notice is below). Plaits speaks them in
time, frame by frame; here each word is laid along a friend's table instead, so it plays like any other friend: its 16
waves are 16 moments of the word, from its first sound to its last, and a note runs through them (wt.c's WE_SAY) at the
word's own pace, in whatever pitch is played. Each moment's wave is the word's vocal tract there (its LPC filter's
response) heard at the harmonics of a G3: the first 20 (to 4 kHz, all LPC10 has). Run it after changing the words:

    python3 app/tools/speech_words.py

Copyright 2016 Emilie Gillet (the word data and the decoding, after plaits/dsp/speech/lpc_speech_synth_controller.cc).

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""
import math
from pathlib import Path

import numpy as np

APP = Path(__file__).resolve().parents[1]
FS, FPS, F0, HARM = 8000.0, 40.0, 196.0, 64

# the words, LPC10 bit streams (Plaits' banks: the colours, the numbers, the letters)
WORDS = {
    "red": ("304a57d8232cc9a962a188b236a7ca95c3c3669fb264094f9b7d8a522435b3ecc96b92b2e8b027cf412a63cc9e223b8d"
            "f20e7bca1c34cadaec29b3b7286bb3a7cec1bcb2ad9e2e05cd8c967afae4cd3bd3cce98b76aba8d267ac5edc63e29ca9"
            "4571d38e72a6ee44436a2ac098070bb5b0386dae5a387d8a0000fc"),
    "orange": ("a30da39a39239fccd70d578b7392502e8dadc9894399748cba23f6c3d3c81b8dc44fb7649d3c9230924b69f2c8c25469"
            "9139ab08c3a98ceb8e3a4eaac22cd3da38b092b3e8e863a30a8d30a34f85da3d83ac21676ab30ab38692b0dc33cc18b3"
            "a38cd6c06b2c01d33a2d8d294b4a5db55c66cb6dd92c49998db4d1343669e1c62ad291a4951bcfce82dbd62839bcc5b1"
            "0302e548c00c420e18a74b0173a70100fc"),
    "yellow": ("a9da94dc32e4b6aa03f2e8b23b8a01b8b2c7eaca3336ef0e31272f923d3ba59cac78caaeb07cb21a3923d3cac94a9628"
            "6b2b27cb5933acc29c3c572bb3b672f2d42cdd2accca634e378d28ad083e9aa4238f3ad40ae6aedc6a5fcb593aca6843"
            "1955a9b2a30b3dd53ca3ae2e9451f38ab2fa58d3dc2aece9538a92682b67482953bdc29c21874ad31873c61cb25c7dcc"
            "19b3af7293316bcc3eda55a6ac29bb2a33ae3ca6e42b4da5729b63ee14b1ca618db59d582a9b29840a64aea2a6e8dad0"
            "c90a00c0ff"),
    "green": ("801af0d788258d6840379f4a4ba5ce37ddd562afb2947417b63d6a1fdcc2234e2b4de5cc0827a5b005abcd63b7c2478a"
            "712fb20aefd4b638f42a9221dfb4c0a7c89a6c5b439f226bb2190b7deaaa487bdcf4e9aa22eb362b67688634dbac9ca1"
            "1b926c8b73866198b33dce19ba258d8c2867ea9e2c3ce38ca97a92d42c33a6e2d05c3bea986b40571b3b6bae914cb493"
            "b629190a8f5692caa0c5ad3c76f09b5647b7350000ff"),
    "blue": ("a28139d22ca3a812142ff5b4a24ad2393dcd71cbbb4e17b5262b8b2ad3c2cbac3ae84d53abda2aafded1a372299dfc20"
            "f73aa570624b5de3945c9b0953af3372a73ac4a3ce288cdb70c9d2a350613a392aaf5afbaed22a7c5ae7c223bbd2e992"
            "7277cf45a7cfca4dc3579e3e490b0f5b7886a42ddcecf61aa2f670b5db6d083e5dd96eb731a45456af1346efd24cb5b6"
            "99a20b55e570668ec98249a3b249074d61b70b00f0"),
    "indigo": ("aea886bc33949e6204438bae7b8aa64863dacac9477462ef2627ef8ad5bb2d8f2c4972efb23d922039b3d2764b9c92f2"
            "4d86255156c6576ca58c261f2b72143212a2d39dceca874d156daba7a886cd6a6c9f2a1bb6aeb672aa62d8b2dbce69ab"
            "65a99c28adcf9a22bd95a89129ebc9904c006ca9039003f9ca8b13ceec2a67284aad3d8b9c215bb7f0ae7286e82c2326"
            "ca19832f0fefd2678c213dbcaa9c31a4548faa72c61046dd73d219835f35cfca674c318aa55a9d29c62cd66c39a69833"
            "496be59842aa448d56630ab902355b8ec5d574d66ea496e4c3cd3c0900fc"),
    "violet": ("a91136b35c23a62e4873554b5a9aa45d4dd9c968aa3277272babae32221c1d9f32d98814a973ca18cb436deaa9e2280d"
            "cd2aa78a3bb822439f3cf6d2d21c7df2d8d24baaf4c9531ea9b44a274f2d74d2239f3cd5d0f10c73ca9c2cca26cca94a"
            "742b9b2aa7c9d13c7dad9c2e9bd2b42a7dfa2447c3a3cae9331f57b5396b88badcb8ea9c21e954d7ae7286a45343bbca"
            "198ad228e92a672cd6cc6daa9e396bd7b01a72d664dcc26b6c1aa257b598a2a651cdc335ac0820114d06342ec6802cdc"
            "0890943900c0ff"),
    "b": ("a62aaa055cd68cb8c716705933a2950bc1fdcd8c6638e391ad9800558b67d1dbded5a9ce752eeb2c4d60be26eff18827"
            "fc"),
    "eight": ("6d18de582317af61e820eb5cbcba6103ad73f66a664ad0ccd9ab1b45c1a366af6936038b5a9cd65104a266967bba47ec"
            "ed8a089aa254856a008002867463c0e66af0"),
    "five": ("08684e9d021c60c08c6912b0c088aa8c9cc02d3b3a413115a3b6e44637dac9ce56de545b85bed9d56c47df6db1a5bf99"
            "7d1b5b3009af2f6dea31c45cbed6292dad8887e2d2b2f6e0162ab2e36a57b9f215fe"),
}
SAYS = ["red", "orange", "yellow", "green", "blue", "indigo", "violet", "b", "eight", "five"]   # (the order in crew.c)

ENERGY = [0x00, 0x02, 0x03, 0x04, 0x05, 0x07, 0x0a, 0x0f, 0x14, 0x20, 0x29, 0x39, 0x51, 0x72, 0xa1, 0xff]
PERIOD = [0, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41,
          42, 43, 45, 47, 49, 51, 53, 54, 57, 59, 61, 63, 66, 69, 71, 73, 77, 79, 81, 85, 87, 92, 95, 99, 102, 106, 110,
          115, 119, 123, 128, 133, 138, 143, 149, 154, 160]
K0 = [-32064, -31872, -31808, -31680, -31552, -31424, -31232, -30848, -30592, -30336, -30016, -29696, -29376, -28928,
      -28480, -27968, -26368, -24256, -21632, -18368, -14528, -10048, -5184, 0, 5184, 10048, 14528, 18368, 21632, 24256,
      26368, 27968]
K1 = [-20992, -19328, -17536, -15552, -13440, -11200, -8768, -6272, -3712, -1088, 1536, 4160, 6720, 9216, 11584, 13824,
      15936, 17856, 19648, 21248, 22656, 24000, 25152, 26176, 27072, 27840, 28544, 29120, 29632, 30080, 30464, 32384]
K2 = [-110, -97, -83, -70, -56, -43, -29, -16, -2, 11, 25, 38, 52, 65, 79, 92]
K3 = [-82, -68, -54, -40, -26, -12, 1, 15, 29, 43, 57, 71, 85, 99, 113, 126]
K4 = [-82, -70, -59, -47, -35, -24, -12, -1, 11, 23, 34, 46, 57, 69, 81, 92]
K5 = [-64, -53, -42, -31, -20, -9, 3, 14, 25, 36, 47, 58, 69, 80, 91, 102]
K6 = [-77, -65, -53, -41, -29, -17, -5, 7, 19, 31, 43, 55, 67, 79, 90, 102]
K7 = [-64, -40, -16, 7, 31, 55, 79, 102]
K8 = [-64, -44, -24, -4, 16, 37, 57, 77]
K9 = [-51, -33, -15, 4, 22, 32, 59, 77]


def frames(data):
    """the word's frames: (energy, period, ten reflection coefficients), as Plaits' LoadNextWord reads them"""
    bits = "".join(f"{b:08b}"[::-1] for b in data)   # (each byte's bits, lowest first)
    pos = 0

    def get(n):
        nonlocal pos
        v = int(bits[pos:pos + n], 2)
        pos += n
        return v
    out, k = [], [0] * 10
    while True:
        e = get(4)
        if e == 0:
            out.append((0, 0, list(k)))
            continue
        if e == 0xF:
            break
        repeat = get(1)
        period = PERIOD[get(6)]
        if not repeat:
            k = [K0[get(5)] / 32768, K1[get(5)] / 32768, K2[get(4)] / 128, K3[get(4)] / 128] + [0.0] * 6
            if period:
                k[4:] = [K4[get(4)] / 128, K5[get(4)] / 128, K6[get(4)] / 128, K7[get(3)] / 128, K8[get(3)] / 128,
                         K9[get(3)] / 128]
        out.append((ENERGY[e] / 256, period, list(k)))
    return out


def response(k, n=1024):
    """the lattice's answer to a click (Plaits' LPCSpeechSynth::Render), and so its spectrum"""
    s = [0.0] * 11
    h = np.zeros(n)
    for i in range(n):
        e = [0.0] * 11
        e[10] = 1.0 if i == 0 else 0.0
        for j in range(9, -1, -1):
            e[j] = e[j + 1] - k[j] * s[j]
        e[0] = max(-50.0, min(50.0, e[0]))
        for j in range(9, 0, -1):
            s[j] = s[j - 1] + k[j - 1] * e[j - 1]
        s[0] = e[0]
        h[i] = e[0]
    return np.abs(np.fft.rfft(h, 4096))


def tables():
    out = []
    for w in SAYS:
        fr = [f for f in frames(bytes.fromhex(WORDS[w]))]
        loud = [i for i, f in enumerate(fr) if f[0] > 0.01]
        a, b = loud[0], loud[-1]
        rows = []
        for f in range(16):              # 16 moments, evenly from its first sound to its last
            e, period, k = fr[a + round(f * (b - a) / 15)]
            spec = response(k)
            amp = []
            for h in range(1, HARM + 1):
                hz = h * F0
                amp.append(0.0 if hz >= FS / 2 else spec[int(hz / FS * 4096)] * (1.0 if period else 0.35))
            m = max(amp) or 1.0
            rows.append([int(round(255 * math.sqrt(v / m))) for v in amp])   # (square-root coded: quiet ones kept)
        out.append((w, (b - a + 1) / FPS, rows))
    return out


def main():
    t = tables()
    h = ["/* Made by tools/speech_words.py: do not edit. Ten words, each along a table: 16 moments of 64 harmonics",
         " * (the square root of each one's amplitude, 255 the loudest), and how long the word takes. The words are",
         " * Texas Instruments' LPC10 speech as Mutable Instruments Plaits keeps it (Emilie Gillet, MIT licence; the",
         " * notice is in the tool) */",
         f"#define SAY_N {len(t)}u",
         "static const float SAY_SECONDS[SAY_N] = {" + ", ".join(f"{d:.3f}f" for _, d, _ in t) + "};",
         "static const uint8_t SAY_HARM[SAY_N][16][64] = {"]
    for w, d, rows in t:
        h.append(f"    {{   /* {w} */")
        for r in rows:
            h.append("        {" + ",".join(str(v) for v in r) + "},")
        h.append("    },")
    h.append("};")
    (APP / "dsp" / "speech_words.h").write_text("\n".join(h) + "\n", encoding="utf-8")
    print("dsp/speech_words.h:", ", ".join(f"{w} {d:.2f} s" for w, d, _ in t))


if __name__ == "__main__":
    main()

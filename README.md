# Rainbow Wave

A firmware for the M-VAVE FM-1 that turns it into a wavetable synth for kids, with 107 friends: 102 from
[Rainbow mode](https://github.com/joshbartlettband-web/felucca-rainbow) and five of its own. Each friend is a wave that changes shape as
the note plays. The screen shows the friend's whole wave as a rainbow landscape, back to front, and the wave that's
playing lights up white.

![Ducky on the FM-1's screen: its name at the top, and a landscape of rainbow lines below](app/docs/img/screen.png)

It's at an early stage, version 0.1, and it runs on real FM-1s: it has been installed and updated on two. The site,
with the installer, a version you can play in the browser and a video, is at
<https://joshbartlettband-web.github.io/rainbow-wave/>. Rainbow Wave keeps its settings in its own part of the FM-1's
memory and doesn't read other firmwares' projects or samples.

## The crew

All 102 of Rainbow mode's friends, starting with Ducky, Kitty, Pom-Pom, Wobble, Stretch, the Queen Butterfly,
Peacock, Axolotl, Cool Ducky, Unicorn, April, Flytrap, Night Light and Boombox, then Rainbow Wave's own: Office Dad,
Bagpipe, Skateboard, Silly Goose and Cool Sun. Their pictures come from Rainbow mode's art (the last five drawn here,
in `app/tools/own_friends.py`), and their sounds are recipes in `app/dsp/crew.c`. Every sound is made in code; there are no recordings.

More friends come in expansion packs, added from the installer page and taken off again (`app/pack.c`). The first is
Christmas: a reindeer, a gingerbread friend, a snowy owl, a candy cane, a stocking, a sleigh and a Christmas tree.
The second is Punk: a rock with a mohawk, a skunk, a rooster, a hedgehog, a guitar, an amp, a stompy boot and a safety
pin.

## Playing it

| Control | What it does |
| --- | --- |
| Keys | Play the friend. Up to eight notes at once. |
| PRESETS | The next friend, or the one before. |
| SELECT | The friend's buddy: the second sound under its own, any of the 107. It goes round the friend on the screen. HOME + KNOB 4 sets how much. |
| KNOB 1 · SHAPE | Where in the table a note starts. |
| KNOB 2 · SWOOSH | How far a note travels through the table as it plays. |
| KNOB 3 · WIGGLE | A slow wobble through the table. PLAY's green light blinks along with it. |
| KNOB 4 · RING | How long a note rings after it's let go. |
| OCT- and OCT+ | Two octaves down or up. The button stays lit while you're away from the middle. |
| SAVE | Keeps the friend, the knobs and the octave. Lit when there's something to keep. |
| HOME + PRESETS | A beat to play over: 24 four-bar beats, from BOOM BAP, TRAP and HOUSE to AMAPIANO, PHONK and BIG BEAT, or none. |
| HOME + SELECT | The friends' sequences, on or off. Sixteen friends play a riff while a key is held, in time with the beat or the loop; a tap is still one note. |
| HOME (held) | For grown-ups: the version, the frame rate and whether both cores are running. |
| HOME (held a second) + OCT- / OCT+ | For grown-ups: VOLUME, how loud MASTER can go, 1 to 8 (6 to start); kept at once. |

The pedals, ALGORITHM's ways to play and games, and the colors are on the site's
[every control](https://joshbartlettband-web.github.io/rainbow-wave/controls/) page.

At power-on a light rolls along the keys and back, and around the buttons. Held keys light up, and notes still
ringing stay half lit. Leave it alone for half a minute and a slow wave of light rolls across the keys now and then.

## Building it

After `git clone --recursive` (or `git submodule update --init --recursive`), from the top:

    python3 base/tools/build.py app --host                 # the host simulator, then:
    app/build/host/wave_host app/tests/basic.txt app/build/host
    app/build/host/wave_host app/tests/friends.txt app/build/host   # every friend (tools/friends_test.py writes it)
    app/build/host/wave_host app/tests/seq.txt app/build/host       # the sequences
    app/build/host/wave_host app/tests/pack.txt app/build/host      # an expansion pack
    python3 base/tools/build.py app --web                  # the browser version: app/build/emu/
    python3 base/tools/build.py app --release 0.1          # app/build/wave-0.1.fwsc (JieLi toolchain, AC79 SDK)

The FM-1 build needs JieLi's toolchain (`sh base/tools/get_toolchain.sh`) and the AC79 SDK's `cpu/wl82/tools`, with
`AC79_SDK` and `JIELI_TOOLCHAIN` set; `.github/workflows/build.yml` has every step. That workflow also runs the
simulator's checks, makes the site with fm1-base's `tools/make_site.py` and publishes it to GitHub Pages. A tag like
`v0.1` makes a GitHub release with the package. The version is `WAVE_VERSION` in `app/app.c`.

## How it's built

- [fm1-base](https://github.com/charlesvestal/fm1-base) by Charles Vestal (MPL-2.0) is the platform: the screen, keys,
  lights, sound, MIDI, saving, the installer, the host simulator, the browser version and the site. It's the submodule
  `base`, and its own submodule is [felucca-bsp](https://github.com/hugelton/felucca-bsp) by Leo Kuroshita and
  Hügelton Instruments (MPL-2.0).
- The second core plays four of the eight voices, the way Album 01 does it. If it ever fails, the FM-1 carries on
  with one core until it's switched off.
- The wavetable engine is `app/dsp/wt.c`. Each table is 16 waves, built at five widths (64 harmonics down to 4),
  so high notes don't alias.
- The drums (`app/dsp/drums.c`) are ported from Mutable Instruments [Plaits](https://github.com/pichenettes/eurorack)
  by Emilie Gillet, under its MIT licence (the notice is in the file).
- Rainbow Wave is GPL-3.0. No code is taken from Felucca. The band's letters are Rainbow mode's own (`app/kidfont.h`);
  the small print is fm1-base's Barlow.

`NOTES.md` has the inside story and what's next.

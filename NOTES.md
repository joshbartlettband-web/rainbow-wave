# Rainbow Wave: notes for working on it

Rainbow Wave started on December 2, 2026 inside Rainbow mode's repository (felucca-rainbow, `waves/`) and moved here
on December 3. Read `README.md` first, and `WRITING.md` before writing anything.

## Where it stands

Version 0.1. It passes the host simulator's checks, builds for the FM-1 and runs in the browser, but nobody has played
it on a real FM-1 yet. The release package is 156,892 B of the 581,564 B app slot; RAM .data+.bss 47,164 B of
98,304; pool 56,248 B of 344,064. The crew's pictures are about 64 KB of that.

The package identity is `FM-1_2710` (`app/fm1.toml`). Keep it: it's how the installer and the FM-1 know it, and a new
one would install beside the old one instead of updating it.

## The tie to Rainbow mode

The fourteen friends' pictures come from Rainbow mode's `tools/gen_kid_art.py`. `app/tools/crew_art.py` turns them
into `app/crew_art.h`, which is committed, so the build doesn't need Rainbow mode. When a friend is redrawn there, or a
new one joins the crew, run it again with a felucca-rainbow checkout:

    RAINBOW_DIR=../felucca-rainbow python3 app/tools/crew_art.py

Add a friend in three places in the same order: `CREW` in `crew_art.py`, `CREW` in `app/dsp/crew.c` (with `CREW_N` in
`crew.h`), and the name in `app/words.tsv` for the screen reader. Josh left out the friends based on TV and film
characters on purpose; keep it that way.

## Things to know

- The screen has no frame buffer. It's drawn in strips of 56 rows (`APP_CANVAS_PX`), and the canvas stores RGB565 with
  its two bytes swapped: anything written straight into it goes through `swap16`.
- Notes reach the engine through two queues: the main loop's (`wt_note_on`/`off`, from the keys) and the audio
  callback's (`wt_midi_on`/`off`, from MIDI).
- If the second core fails, `cpu2_fallback` keeps the FM-1 going on one core until it's switched off.
- High notes alias 30 to 55 dB down, measured. Worth listening to on the real thing.
- The host simulator's scripts (`app/tests/*.txt`) can wait, press keys, turn knobs, tap buttons, check values, take
  screenshots, record a WAV, read the lights and the MIDI, and reboot. `app/docs/img/screen.png` (the picture firmware
  catalogs show) and the site's pictures in `app/site/img/` come from its screenshots.
- The site's front page is `app/site/landing.md`. fm1-base fills in the version and the package's name.
- `app/web/words/` holds the screen reader's words files. The build writes a new one whenever `app/words.tsv`
  changes. Commit every one and never delete one: an FM-1 out there points at its own.

## Next

- Try it on a real FM-1. Listen for clicks when notes are stolen, the second core starting, and how loud each friend
  is next to the others.
- The friend in 3D: a sprite-stacked figure that turns, on the band or in front of the landscape.
- The copy game: a friend plays a shape and a sound, and the child matches it.
- A release list like Rainbow mode's, and its first release.
- More engines beside the wavetable.

## Working with Josh

Write in Josh's voice (`WRITING.md`: plain, American spelling, few em dashes). Credit r/MVaveFM1 people by username.
Original drawings only. Talk with Josh before starting anything open-ended; small, clear fixes can just be made and
then reported.

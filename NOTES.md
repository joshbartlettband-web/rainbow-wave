# Rainbow Wave: notes for working on it

Rainbow Wave started on December 2, 2026 inside Rainbow mode's repository (felucca-rainbow, `waves/`) and moved here
on December 3. Read `README.md` first, and `WRITING.md` before writing anything.

## Where it stands

Version 0.1. It passes the host simulator's checks, builds for the FM-1 and runs in the browser, and Josh has installed
and updated it on two FM-1s. The image is 727,684 B of the 823,228 B app slot (the 3D friends 380 KB of it and their faces 26 KB,
their pictures about 64 KB); RAM .data+.bss 89,900 B of 98,304 (LOOP's notes 2.7 KB of it), the two wavetables 32 KB of it; pool 335,100 B of
344,064. RAM is tight:
a big new buffer that is only read from the main loop belongs in the pool (`PLAT_POOL`).

The package identity is `FM-1_2710` (`app/fm1.toml`). Keep it: it's how the installer and the FM-1 know it, and a new
one would install beside the old one instead of updating it.

## The tie to Rainbow mode

The crew is all of Rainbow mode's friends, 102 of them: Rainbow Wave's first fourteen in their places, then Rainbow
mode's own order. Then Rainbow Wave's own, 107 in all: Office Dad, Bagpipe, Skateboard, Silly Goose and Cool Sun
(`app/tools/own_friends.py` draws them; new ones go at the end so saved friends keep their places). Josh's note: Rainbow
mode's friends are a starting point, not a rule. Rainbow Wave should look and sound like itself. The ones Rainbow mode draws after TV and film characters are left out on purpose and replaced by
Rainbow mode's own original stand-ins (its STAND_INS: Fox for Red Pup, Spider for Web Hero and so on); keep it that way.

`app/tools/crew_art.py` makes the pictures (`app/crew_art.h`, sixteen colours each, two pixels a byte), the crew list
(`app/dsp/crew_list.h`: name, band colour, sound) and adds new names to `app/words.tsv`, all from Rainbow mode's
`tools/gen_kid_art.py`. Each friend's sound is a recipe in `app/dsp/crew.c` (S_*), chosen in crew_art.py's SOUND after
the friend's sound in Rainbow mode. Run it again with a felucca-rainbow checkout when the art changes:

    RAINBOW_DIR=../felucca-rainbow python3 app/tools/crew_art.py

Then the 3D models: `app/tools/blender_friends.py` (Blender as a Python module: `pip install bpy==5.3.0`) has the
tools and the first fourteen, and `app/tools/blender_crew.py` the other 88, every one modelled by hand from its icon
(its colors, its eyes as the icon draws them). A friend with no model yet would come out as plush, puffed up from its
icon. It slices them and packs them into `app/sculpt_art.h` (the FM-1 unpacks one when it is picked); a full run takes
a while. It reads the pictures from crew_art.h, so it needs no Rainbow mode checkout. Name friends after it to just
render their turntables (`app/build/blender_turntable_*.png`). The turntables paint a part a face at a time, so a
pattern on a big flat face (Fire Truck's stripe, the bus's) can look wrong there and still slice right.

## Things to know

- The screen has no frame buffer. It's drawn in strips of 56 rows (`APP_CANVAS_PX`), and the canvas stores RGB565 with
  its two bytes swapped: anything written straight into it goes through `swap16`.
- Notes reach the engine through two queues: the main loop's (`wt_note_on`/`off`, from the keys) and the audio
  callback's (`wt_midi_on`/`off`, from MIDI).
- If the second core fails, `cpu2_fallback` keeps the FM-1 going on one core until it's switched off.
- High notes alias 30 to 55 dB down, measured. Worth listening to on the real thing.
- The engine (`app/dsp/wt.c`): 16 waves a table, each at five widths so high notes stay clean. Velocity and the key
  move a note along the table. The voice pedals (bottom row: WARP, UNISON, GLIDE, FILTER) and the sub (HOME + ALGORITHM)
  live there; the pedalboard (top row) is `app/dsp/fx.c`. Every pedal also changes the picture, in `terrain_geom`.
- Each slice keeps 80 points round each piece, crowded toward the front (`SCULPT_WARP`) where the faces are. An
  eye set in a face is painted on it, not stuck out of it: on the screen each line's height is how far forward the
  friend comes, so a ball standing out of a face drags every line across it into a peak. Keep faces' features on
  fairly flat, forward-facing surfaces for the same reason (Donut's face sits below its hole, not beside it).
- What a slice can hold: up to six pieces (`LOOPS` in sculpt_art.py; three dropped a fourth leg or wheel), pieces of
  three cells or fewer left out (`CRUMB`), and each piece drawn as an outline round its own middle. So a part thinner
  than about 0.04 is lost; a part full of holes (a ladder of rails and rungs) can't be followed and is lost too; and a
  thin part joined to a body (a wing, an ear) keeps its shape better a hair apart from it. The slices run from 0.66
  down to -0.78 and from -1 to 1 across: a model bigger than that is made smaller to fit, standing where its feet
  were (`fit`). More pieces take more of the pool (`SCULPT_UNPACKED`, the largest friend's): a friend over `BUDGET` (49,000 B) leaves
  out its smallest pieces until it fits (Jellyfish and Crab do, under 1% of each), since fm1-base's build wants 8 KB of
  the pool free.
  `app/tools/model_check.py` measures what the slices lose of each friend (pieces dropped, parts lost, anything cut
  off, the outlines' misses) and draws each one's outline: run it after changing a model.
- The faces: blinking eyes and a singing mouth are patches of color written beside each friend's slices
  (`SCULPT_FX` in sculpt_art.h: eyes shut, mouth a little open, mouth wide), worked out in blender_friends.py
  (`face_fx`). Eyes are parts made by `eye()` and its kin; a mouth is wherever `smile()`, `mouth()`, `grin()` or
  `sing_at()` put one. `app.c` lays a patch over the unpacked friend and keeps what it covered (`sc_keep`, 2,048
  bytes in the pool) to put back. A new friend's mouth needs a `sing_at()` if nothing else records one.
- Some friends glow while they sing: a fourth patch (`SCULPT_FX` 3) with the lit colors of any part made with
  `glows()`, put on while a note sounds and dropped for a moment now and then, like a candle. Pumpkin's face, Firefly's
  tail, Rocket's flame, Night Light's egg and Scientist's flask. Firefly's is the biggest (1,439 points); a friend's
  blink, mouth and glow together must fit in `sc_keep`.
- On the screen a friend is drawn on the wave lines, and the dark between its lines is its own color half sunk into
  the line's dark (`screen_strip`), so it reads as itself with the waves running over it.
- A friend with no mouth sings with notes instead (issue #1, as Rainbow mode does): `sing_notes_tick`/`_draw` in
  app.c, from the head that `screen_head` finds each frame, when `screen_has_mouth` says its mouth patches are empty.
  Eleven are left like that: Flytrap, Scissors, Butterfly, Pumpkin (its grin is carved), Ladybug (a black face: an
  open mouth wouldn't show), Race Car, Firefly, Train, Fire Truck, School Bus, Helicopter. Fox, Robot, Elephant (its
  trunk's end), Flute Bird, Sax Cat and Rocket's little pilot got mouths. A `sing_at()` must sit on the surface the
  slices sample, or its patches come out empty: check `SCULPT_FX_AT` after a run.
- The boot screen is the video's title: RAINBOW over WAVE in the band's letters (`title_strip` in app.c).
  `app_splash` draws it still the moment the FM-1 starts. Then (`INTRO_MS`, 1.65 s, while the lights roll) the
  friend's picture pops in under it and spins faster and faster, its rows turning to rainbow lines, growing as the
  title goes up and away; the land comes in with the 3D friend still whirling (`intro_spin`, `spin` in screen_in_t),
  slowing to its own turn in 0.9 s.
- ALGORITHM picks how the keys play, as Rainbow mode's does (its kid.c and seq.c): 1 FRIEND, 3 FRIENDS, STRUM,
  ACCORDION, with Rainbow mode's own chords (`key_notes` in app.c). Each key keeps the notes it started; a note two
  keys hold starts once and ends with the last of them (`play_on`, `play_off`). MIDI in plays notes as they come.
- LOOP (mode 4, `app/loop.c`, #included after games.c) records what the keys play: REC counts in four clicks (`LOOP_COUNT`), records
  two bars at 100 BPM (`LOOP_BPM`, `LOOP_BEATS`) with a soft click a beat, then loops; REC while it plays records a
  layer once round (six at most); SEQ takes the newest away; PLAY stops and starts. Time is kept in the render
  (`loop_render`, called in app_render before `wt_begin`), which plays the due notes through the MIDI queue
  (`wt_midi_on`); the main loop is the only writer of the notes (`loop_key_on`/`off`), each a 32-bit word (time in
  eighths of a sample, note, velocity, layer), 384 of them. Note ons land on the nearest sixteenth. The screen is
  `loop_overlay` over each strip: the landscape inside the ring dimmed in place in the canvas (`lp_dim`), the ring a
  colour a beat, each note a bubble at its time (clockwise from the top) and pitch (further out higher), a trail as
  long as it was held (`lp.dur`, for the screen only), the hand. Its expects: `loop`, `loopn`, `layers`. Adding LOOP
  moved the games one place on: a saved game mode from before comes back as the one after it.
- ALGORITHM's next four are Rainbow mode's games (`app/games.c`, #included from app.c): GUESS, FOLLOW (its first
  34 songs, each with a friend's picture), CHORDS (its five lessons) and COPY ME, with its cards and mode pictures
  (`MODE_PIX`, `tools/crew_art.py` from Rainbow mode's `gen_kid_art.py`; `RAINBOW_DIR` points at a checkout). In a
  game the keys stay at OCT 0, SEQ and PLAY are the game's instead of UNISON and GLIDE, and the band stays up. The
  LOFI beat is made in the sound (`beat_block` in wt.c, after the pedals) so it keeps time whatever the screen does.
  No stars or secrets yet. Then two of Rainbow Wave's own: ECHO BEAT (a rhythm tapped back on any key, judged by its
  spacing only, at the child's own speed: `echo_match`) and HIGH OR LOW (OCT+ or OCT- for the second note; the leap
  shrinks from an octave to a half step). Their pictures are drawn in `tools/crew_art.py` (`EXTRA_ICONS`; LOOP's is
  `icon_loop`, put in after ACCORDION's). Before the child's turn in COPY ME and ECHO BEAT, two clicks count in
  (`count_start`, `count_tick`, `MS_COUNT`; a key during the count starts the turn at once).
- The drums (`app/dsp/drums.c`, MIT, at -O2): Plaits' 808 bass drum, snare and hi-hat (Emilie Gillet), ported to C a
  sample at a time, with stmlib's state variable filter; the sustain modes left out. CHORDS' beat plays them
  (`beat_block`), and a short high snare is the count-in's click (`wt_click` from the main loop, `wt_drum` from the
  render). Each drum is worked only while it still sounds (`*_live`).
- The grown-ups' VOLUME, as in Rainbow mode (its kid.c `KID_VOL_CAP`): MASTER at most `VOL_CAP[set.volume - 1]`,
  1 to 8, about 3 dB a step, 6 (half) to start, applied in `app_render`. HOME held `VOL_HOLD_MS` (a second), then OCT-
  / OCT+; the band shows a bar of eight and OCT- and OCT+ light. It's saved at once (not waiting for SAVE).
  `set.volume` sits in settings_t's old padding, so settings saved before it load as they were (its 0 reads as the
  default); the `_Static_assert` on the size keeps it so.
- Beats to play over (HOME + PRESET, `groove_step` in app.c; not saved: none at power-on): 24, four bars each, written
  by `app/tools/grooves.py` into `app/dsp/grooves.h` (run it after changing one). Each lane is bars 1 to 3 then bar 4,
  the fill (the beat's own, or a snare turn on its last four steps); the bass is one bar's rhythm in A minor moved
  along the white keys by a four-chord progression (Am F C G and the like), so every note is a white key. LOFI first
  is CHORDS' own. Then BOOM BAP, TRAP, HOUSE, BREAKS, SLIDE (Josh's name for it, not DRILL), DEMBOW, DRUM AND BASS,
  AFROBEATS, JERSEY CLUB, GARAGE, AMAPIANO, BAILE FUNK, DANCEHALL, NEW JACK, and a second set: PHONK, CHILLHOP,
  FOOTWORK, TECHNO, MOOMBAHTON, GO GO, BOUNCE, ELECTRO, BIG BEAT, LATIN TRAP (Josh asked for them more today's than
  Rainbow mode's, with dance, rap, hip hop and breaks). `is808`: a sine dropping into its note, ringing, driven. Under
  LOOP the beat runs at LOOP_BPM and `wt_beat_top` puts it at bar 1 or 3, whichever is nearer, at the loop's top (the
  loop is two bars). A game turns it off; CHORDS sets LOFI back (`beat_set`).
- The view (`VIEW` in screen.c): until December 24 the friends were always drawn from 38 degrees below. Josh tried a
  knob of nine views and picked the sixth, a little from above, with a slow bob (`VIEW_BOB`) and the notes nodding it
  (`VIEW_NOTE`: high ones from further above). A point nearer you by z is drawn `vw * z` higher, so under 0 is from
  above. The landscape is drawn first, then the friend over it: from its foot up when seen from below, from its top down
  when from above, each line filled to the last. Where a part ends, `CAP` keeps how far its far side is, for its
  underside or its top.
- The buddy goes round the friend (`buddy_geom`, `buddy_draw` in screen.c): in front low and big, behind high and small,
  a turn in two bars of the beat or nine seconds; bigger the louder, gone at 0; not in LOOP or the games. There's no
  room to unpack a second sculpt (49 KB), so its slices are read from the packed bytes into a 56 x 48 picture every
  third frame; it moves every frame. Most of the screen's time is the ripples: with no pedal that bends them they take
  a path of their own in screen_geom, and a strip skips the lines that can't reach it (`row_top`, `row_low`).
- SELECT picks the friend's buddy (`buddy_step` in app.c), at 20 of 32 at least so it's heard. The old one fades out,
  the new table is built in the quiet, and it fades in (`wt_buddy_hush`), so it's smooth under a held note.
- Sequences (`app/sequences.txt`, `tools/sequences.py` into `sequences.h`; the player is `seq_tick` in wt.c): a riff
  while a key is held, in 1 FRIEND and LOOP only. All in the render: LOOP's time if it runs (`wt_seq_sync`), else the
  beat's own sixteenths, swing too, else the riff's BPM. Measured in the simulator: within 3 ms of the drums' grid. The
  key pressed always sounds at once and stands for the nearest step; the rest is on the grid, its place in the bar's.
  Beats of 150 BPM and up are at half time. LOOP keeps the key, not the riff's notes, so another friend plays it its
  own way. A pack's friend names one (`"sequence"` in its json); the pack keeps the number, so only add at the end.
- Engines beside the wavetable (`WE_*` in wt.h; `SNDX` in crew.c gives a sound its engine and two numbers): FM, a sine
  phase-modulated by another at a ratio (e1), its index (e2; negative: hardest at the table's start) following the
  place in the table, so the envelope, SHAPE and WIGGLE move it as they move a wave; CHIP, the table read at the
  steps of a chord (`ARP`, e2 picks it) e1 times a second; AIR, noise through a band pass at the note (zero-delay
  SVF in the voice), as tight as e2 at the table's start and wide at its end, e1 of it over the table. The table is
  still built for every friend: the screen draws it and a buddy borrows it. An engine plays only on the friend's own
  table (`wt_engine`); on VOWELS or PICTURE the table plays. FM: Butterfly, Star (its own S_CHIME), Ladybug, Fish,
  Seahorse, Firefly. CHIP: Robot, Rocket. AIR: Owl, Morning Glory, Helicopter. A voice's FM phases, CHIP count and
  AIR filter are in `voice_t` (`mph`, `arp`, `as1`, `as2`, `arng`).
- Speaking friends (WE_SAY): `app/tools/speech_words.py` decodes ten of Plaits' LPC10 words (MIT; TI's) and writes
  `app/dsp/speech_words.h`: each word as 16 moments, each the LPC filter's response at the harmonics of a G3. crew.c's
  `g_say` builds the table from it; a note runs through it once at the word's pace (`wt_say_seconds`, SWOOSH scales
  it; `v->arp` counts the samples). The formants move with the pitch played (a table can't hold them still), so the
  words are clearest round the middle of the keys. Their buddies start at 0.
- Chord friends (`g_chord` in crew.c, after Plaits' chord engine): a table three octaves under the key, the chord's
  notes its harmonics 8 to 24, in just intonation; KNOB 1 from ROOT to BIG CHORD. No minor chords: a minor third isn't
  a harmonic of the root. Green Granny and Lion Cub.
- A knob turned draws what it does in the band's corner (`knob_pic` in app.c), for as long as its word is up: KNOB 1
  the wave a note starts on (`wt_frame`), KNOB 2 that wave faint and the one it swooshes to, KNOB 3 the wobble, KNOB 4
  the note's loudness with RING's tail.
- `app/tests/friends.txt` (made by `app/tools/friends_test.py` from the crew list) plays a chord on every friend and
  checks it's heard (over -40 dBFS) and not far louder than the rest (under -12); the Build workflow runs it after
  basic.txt. Run the tool again when friends come or go. (After JamesOS's tests; JamesOS by Aaron Grando is a
  groovebox firmware for the FM-1, and the count-in, the drums and the knob pictures follow it too.)
- Each friend has a buddy, a second table under its own (another friend's), hand-picked in `app/buddies.txt`
  (`app/tools/buddies.py` checks it and writes `buddies.h`): whose table, octave, level, how it moves (with the
  friend, its own pace, opposite, still), detune, pace, place. One copy of it plays, no UNISON, so the CPU stays
  reasonable; HOME shows the sound's load. Each friend's buddy is kept in the settings (`set.buddy`); HOME + KNOB 4
  sets its level, the companion page the rest (`app_param*` in app.c, ids kept from one version to the next). Room
  for its table came from keeping each band-limited width only as long as it needs (wt.c, `MIP_LEN`).
- Each friend's 16 waves have names written by hand (`app/wave_names.txt`: Ducky's BATH TIME to MEGA QUACK), for
  KNOB 1 to show. `app/tools/wave_names.py` checks them against what the band can draw and writes `wave_names.h`
  and the screen reader's words; run it after any change to the file. A new friend needs a line there too.
- Anything a voice works out once a block (its place in the table, the buddy's, the warp, the filter's cutoff) glides
  from the last block's value to its own (`fpl`, `bfpl`, `wal`, `fcl` in wt.c's `voice_t`): a short attack moves the
  envelope from nothing to full inside a block, and a jump there was a pop at every note's start. Anything new of
  that kind wants the same. The attack itself is an S-curve (`ramp`).
- The screen (`app/screen.c`) is built apart from app.c, at -O2 like the sound: drawing was nine-tenths of the main
  loop. A profile with the host build (`CC` set to a wrapper adding `-fno-inline -g`, then valgrind's callgrind)
  shows where a frame's time goes.
- MIDI in (USB and TRS, any channel): notes, pitch bend, sustain (CC 64), program change for the friend, CC 70-73
  for the knobs, the mod wheel on WIGGLE, CC 74 on SHAPE, all notes off. The keys send notes out over USB.
- On the VOWELS and PICTURE tables a wave's name is a word for how it sounds instead, worked out from its harmonics as the table is built
  (`wave_name` in `wt.c`): PURE, then by brightness DARK to SHARP, unless odd harmonics only (WOODY, HOLLOW, REEDY),
  a few strong ones far apart (BELL, GLASSY), a strong middle over weak lows (NASAL) or mostly high ones (FIZZY);
  the VOWELS table's are its vowels. KNOB 1 shows the name of the wave a note starts on. New words go in
  `app/words.tsv` for the screen reader.
- HOME held turns K1, K2 and K3 into the colors (8 palettes, `PALETTE`), the fill (5) and the table (OWN, VOWELS,
  PICTURE). A change to `settings_t` needs a new `SET_MAGIC`, or old saved settings load wrong.
- The host simulator's scripts (`app/tests/*.txt`) can wait, press keys, turn knobs, tap buttons, check values, take
  screenshots, record a WAV, read the lights and the MIDI, and reboot. `app/docs/img/screen.png` (the picture firmware
  catalogs show) and the site's pictures in `app/site/img/` come from its screenshots.
- `app/tools/demo_video.py` makes the video, in two versions (YouTube's 16:9, Reddit's 4:5, in `app/build/demo/`):
  first a 31-second opening (`app/tools/intro_video.py`: Rainbow mode's friends in 2D find a portal of rainbow waves;
  Ducky goes through, comes back for them in 3D, and they all come through into Rainbow Wave land; both worlds drawn
  in layers that drift at their own speeds), then a 101-second tour from the host build (the screen taken
  every 40 ms and the sound recorded, a caption over each part and the control it shows). The 3D friends are
  pictures rendered once in Blender from 24 sides (`app/tools/intro_sprites.py`, about 15 minutes; there's no GPU
  here, so whole 3D scenes would take hours). From the 8 sides that show a face there are also mouth-a-little-open,
  mouth-wide and eyes-shut pictures (`intro_sprites.py FACES`, about 50 minutes), so they sing and blink as on the
  FM-1. Everything else is drawn in Pillow; Rainbow Wave land's lines move the way screen.c draws them. All the sound is the host build
  playing the friends. The tour is a timeline at the top of demo_video.py; change it when the controls change. It
  needs ffmpeg.
- The site's front page has the video ("See it play"): `app/site/img/rainbow-wave.mp4`, the YouTube version made
  smaller (1280 by 720, `ffmpeg ... -vf scale=1280:720 -crf 31`, about 16 MB) and loaded only when it's played, with a
  poster frame. Make both again after changing the video.
- The site's front page is `app/site/index.html`, written by hand: the FM-1's colors, its band letters and friends'
  pictures, and rainbow waves that slide (each wave one curve as a mask, moved sideways, so the browser doesn't draw
  it again; they stop off the screen and for reduced motion). fm1-base's `make_site.py` makes the site from
  `app/site/landing.md`; then `app/tools/site_page.py` (the Build workflow runs it) moves that page to `controls/`
  ("Every control", restyled to match) and puts index.html in front, filling in the version, the package, the title
  and the friends. `app/tools/site_art.py` makes the friends' and modes' pictures, the screenshots (from
  `app/site/shots.txt`) and the share picture: run it after the friends or the screen change.
- `app/web/words/` holds the screen reader's words files. The build writes a new one whenever `app/words.tsv`
  changes. Commit every one and never delete one: an FM-1 out there points at its own.

- Expansion packs (Josh's idea, copied from Rainbow mode's): `app/pack.c`. A pack is one file, "pack", that the
  installer sends over USB with fm1-base's companion file service (`base/docs/COMPANION.md`). It sits in 64 KB of
  XDATA1 at 0xEC000, read in place, so the FM-1 can hold one pack at a time. Its friends come after the built-in ones
  in PRESET, with their picture, sound (a recipe of crew.c's shapes and spectra by number: `CREW_SHAPES`,
  `CREW_SPECS`; add new ones only at the end), sculpt, waves' names and buddy. A write erases the old head first and
  writes the new head last, so a pulled cable leaves no pack, never half of one. Everything else reads a friend
  through `crew_at`, `crew_pix`, `crew_pal`, `crew_wave_name` and `crew_buddy_pick`, never `CREW[]` directly.
- Making a pack: `app/packs/NAME.json` (names, sounds, buddies, waves) and `NAME.py` (pictures, models), then
  `RAINBOW_DIR=../felucca-rainbow python3 app/tools/make_pack.py NAME` (Blender, about a minute a pack). It writes
  `app/packs/NAME.rwpk` and `NAME.png`, committed so the site's build needs no Blender. `tools/site_page.py` puts them
  at the site's `packs/` and the shop's card (`app/site/packs.html`) in the installer. Try opens the browser version
  and adds the pack there: the emulator's port part answers like an FM-1, and its data part (`emu = ["data"]`) keeps
  the pack in the browser. `app/tests/pack.txt` checks both packs. What a pack friend
  blinks, sings and glows must fit 2,048 points (`SC_KEEP`); make_pack.py says when it doesn't. Its buddy plays from the
  friend's own octave, so a chord friend (octave -3) wants its buddy at +2.

## Next

Josh has played it on an FM-1 and it works well. The list, roughly in order:

- Check the frame rate on the FM-1 (HOME) after the faster screen; the aim is 30. If it falls short, sending the
  screen is next: each strip waits for the one before it to finish going out.
- PUMP: sidechain-style ducking in time, as a pedal. Needs a tempo (a setting, or MIDI clock).
- Try the games on an FM-1: the beat's level against the friends, the card's words, whether COPY ME's pace suits
  small hands, whether ECHO BEAT is too strict or too loose. Two more pitched on December 6: WHO SAID THAT? (which
  friend sang) and FREEZE (musical statues for a room full of kids).
- TALK: the VOWELS table swept in rhythm, a robot voice like Daft Punk's.
- A simple sequencer on the bottom row (SEQ, PLAY, REC are named for it): move the voice pedals off it first
  (the best idea so far: all four on ARP, a tap for the next). An arpeggiator with it.
- MIDI: sync to MIDI clock (with the sequencer); a channel to listen on. Maybe: USB host (a keyboard straight into
  the FM-1) and USB audio (the sound to a computer over the same cable), each if the RAM allows. Bluetooth MIDI needs
  16 to 24 KB of RAM.
- The Firmware Hub (thefirmwarehub.com, where Rainbow Mode and Double Rainbow are). `fmhub.json` at the top is the
  card: the Hub reads it from `main` every three hours, and only these fields: what (300 characters at most, no
  links), author, kinds, play, devices, editor, video, cheat, image (square, 240 to 1024 px, 300 KB at most), sounds,
  color, verify. Still to do: `sounds` (Josh's to write, never guessed), `main` brought up to date, a release (a
  `v0.1` tag makes one with the package), the Hub's test (installed from M-VAVE's V15 and from another firmware, and
  another firmware installed over it), then the form at thefirmwarehub.com/submit and the `verify` code it gives.
  The rules, written for an assistant: thefirmwarehub.com/fmhub.md.
- A release list like Rainbow mode's.
- More engines beside the wavetable: FM, CHIP and AIR are in; a plucked string needs a delay line a voice, more RAM
  than is free. Try the engines' CPU on the FM-1 (HOME's PCT) with UNISON on HUGE and all eight voices.
- LOOP: a tempo setting (it's 100), a beat under it (the drums are there), and MIDI clock.

## Working with Josh

Write in Josh's voice (`WRITING.md`: plain, American spelling, few em dashes). Credit r/MVaveFM1 people by username.
Original drawings only. Talk with Josh before starting anything open-ended; small, clear fixes can just be made and
then reported.

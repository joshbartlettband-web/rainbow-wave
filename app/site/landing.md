# Rainbow Wave

Rainbow Wave turns the M-VAVE FM-1 into a wavetable synth for kids, with fourteen friends from
[Rainbow mode](https://joshbartlettband-web.github.io/felucca-rainbow/). Each friend is a wave that changes shape as
the note plays: Ducky's quack narrows, Kitty goes "mee-ow", Boombox opens from a round bass into a buzz. The screen
shows the friend's whole wave as a rainbow landscape, and the part that's playing lights up white.

![Ducky on the FM-1's screen: its name at the top, and below it a landscape of rainbow lines, one of them white](img/ducky.png "Ducky")

This is version {{VERSION}}, an early one: it hasn't been tried on many FM-1s yet. You install it at your own risk, and
the installer can put M-VAVE's own firmware back.

This build is a try. All fourteen friends are modelled in 3D and spin all the way round, standing in the rainbow
lines: their own colors where the light falls, the rainbow in their shadows. The lines fill the screen and answer
the notes: they swell with the sound, jump with every new note and run faster for higher ones. HOME held with EDIT
switches between 80 and 120 lines, and holding HOME shows how fast it draws.

The top row of buttons is a pedalboard. Each button is a pedal with two flavors: a tap turns on the first (the
button lit), the next tap the second (the button blinking), the next turns it off, and all six can be on at once.
FX: ECHO, a dark tape echo, or PING PONG. SEL: CHORUS or JET, a slow flanger. ENV: DRIVE, a valve amp turned up, or
FUZZ. LFO: TREMOLO or VIBRATO. EDIT: REVERSE, a reverb played backwards, or HALL. GLO: CRUSH, a toy computer, or
RADIO. Hold a pedal's button and KNOB 1 to 4 turn its settings, from ECHO's TIME, REPEATS, TONE and MIX to CRUSH's
RATE, BITS, NOISE and MIX.

- [Try it in the browser](emu/). It runs the same code as the FM-1, so you don't need one.
- [Install](install/) it from Chrome or Edge, with the FM-1 connected by USB.
- [Download {{PKG}}](firmware/{{PKG}}) to use the command-line installer instead.
- The [source](https://github.com/joshbartlettband-web/rainbow-wave) is under GPL-3.0.

## Playing it

The keys play the friend, up to eight notes at once. PRESETS or SELECT picks the next friend. KNOB 1 picks where in
the wave a note starts, KNOB 2 how far it travels as it plays, KNOB 3 adds a slow wobble and KNOB 4 how long a note
rings after it's let go. OCT- and OCT+ go two octaves down or up, and SAVE keeps it all for next time.

At power-on a light rolls along the keys and back. Leave it alone for half a minute and a slow wave of light rolls
across the keys now and then.

![Unicorn on the screen, with V0.1, 62 FPS and TWO CORES at the top](img/unicorn.png "Holding HOME")

For grown-ups: hold HOME to see the version, the frame rate and whether both of the FM-1's cores are running. Rainbow
Wave plays four of its eight voices on the second core.

## Who made it

Josh Bartlett, who also makes Rainbow mode. It's built on [fm1-base](https://github.com/charlesvestal/fm1-base) by
Charles Vestal and [felucca-bsp](https://github.com/hugelton/felucca-bsp) by Leo Kuroshita and Hügelton Instruments,
from their Felucca firmware.

M-VAVE and FM-1 are trademarks of their owners. Rainbow Wave is not affiliated with M-VAVE.

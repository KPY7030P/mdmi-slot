# MDMI Slot: user manual

**English** · [Русский](manual.ru.md) · [README](../README.md)

This manual explains what each part of the window does, where sounds, files and audio go, and what the console can
and cannot do. Every section opens on a click. The pictures are recorded from the real plugin window (version
1.0.0). The developer's guide is [GUIDE.md](GUIDE.md).

<img src="img/tour.gif" width="720" alt="A tour of the pages: EDITOR for FM, PSG and DAC, then BANK, ROM and ALL">

## Contents

- [The window at a glance](#the-window-at-a-glance)
- Pages: [ALL](#all-every-channel), [EDITOR: FM](#editor-fm-channels-1-6), [Channel 3 and CSM](#channel-3-by-operators-and-csm),
  [EDITOR: PSG](#editor-psg-channels-7-10), [Arpeggio rows](#arpeggio-rows), [EDITOR: DAC](#editor-dac-samples-on-channel-6),
  [BANK](#bank-and-libraries), [ROM](#rom-the-consoles-screen)
- [The bottom strip: global knobs](#the-bottom-strip-global-knobs)
- [Inputs, outputs and the MIDI channel map](#inputs-outputs-and-the-midi-channel-map)
- [MIDI CC and automation](#midi-cc-and-automation)
- [Files: formats, LOAD, SAVE, drag and drop](#files-formats-load-save-drag-and-drop)
- [STORE and UNDO](#store-and-undo)
- [TV looks](#tv-looks)
- [EXPORT: a ROM for the EverDrive](#export-a-rom-for-the-everdrive)
- [Known limits](#known-limits)

## The window at a glance

<details>
<summary><b>Header, rail, page, strip and footer</b></summary>

<br>

The window is 720 × 528 pixels and has five parts, the same on every page:

| Part | Where | What it holds |
|---|---|---|
| **Header** | top | `MDMI`, the pages **ALL**, **EDITOR**, **BANK**, **ROM**, the engine's state, and the page's actions (STORE, ADD, EXPORT, LOAD, SAVE, UNDO) |
| **Rail** | left | one row per channel 1-10: number, sound name, a level bar, the note |
| **Page** | middle and right | what the chosen page shows |
| **Strip** | bottom | the global knobs: LFO, FILTER, CH3, DAC, RETRIGGER, MASTER (not on ROM) |
| **Footer** | last line | hints for what is under the mouse, what just happened, the engine's numbers |

**Engine state** in the header: `LOADING` while the console boots (about half a second), `RUNNING` in green once it
plays, red text if the emulator failed (the plugin then stays silent; remove it and add it again).

**The rail.** A click on a row picks the channel that EDITOR and BANK show. A row shows:

- the sound's name, with `*` when it was tweaked against its bank place or dropped file;
- a bar of 16 segments: the channel's volume, green while a note is held (volume × velocity);
- the note at the right; under it `x3` (a chord of three), `1 CUT` (notes with no free voice) or `CH1` (this
  channel's voice plays channel 1's chord);
- green arrows on the left join a chord's channel to the channels whose voices it borrows.

**The mouse:**

- drag a value up or down, or turn the wheel over it (one step a notch);
- a **double click** puts a default back: a knob to its preset's value, an envelope column to 0 dB, an arpeggio step
  to 0. On a channel playing a dropped file it gives the file's value (`TL 49. DOUBLE CLICK: 39 FROM FILE`);
- an **amber label** on a cell means the value differs from the base sound; a small mark shows the base value;
- a **red dot** at a cell's corner means the host's automation moved it; touching the cell takes the dot away;
- the **footer** always says what the thing under the mouse does. Read it when unsure.

**Colours:** FM is blue, PSG cyan, the DAC orange, channel 3 in Ch3 Special pink, a playing note green.

</details>

## Pages

### ALL: every channel

<details>
<summary><b>ALL: one row per channel, with its live output</b></summary>

<br>

<img src="img/all.gif" width="720" alt="The ALL page while a groove plays">

| Column | FM rows 1-6 | PSG rows 7-10 |
|---|---|---|
| name | the channel's sound | the channel's envelope |
| picture | the algorithm (a click shows the four envelopes instead) | the envelope, with a green line where the note is |
| VOL | volume | volume |
| PAN | L, C, R | (none: the PSG is mono) |
| OUT | two periods of the lowest note, live from the emulator | the same; the noise shows its last 5 ms |
| SOURCE | `ROM 12` (bank place), `FILE` (a dropped file) | the same |

- `ROM N` is grey while the place holds the factory sound, white once you replaced it.
- The OUT boxes are scaled per chip, so a channel at full volume fills its box. A borrowed voice's note shows in
  green on the row that lends it.
- **The DAC row (6, while DAC is on)**: four squares for the four DAC voices (lit with the key while a voice sounds,
  orange once the sample played out, `---` when free), VOL, PAN and the last sample's name. A click on the OUT box
  switches between the live wave and a picture of the last sample with its loop and a line where each voice is.
- When the host stops processing, the boxes go flat and the squares go out within 100 ms.
- A click on a row picks the channel; EDITOR then opens it. Drops and row copies work here as on the rail.

</details>

### EDITOR: FM, channels 1-6

<details>
<summary><b>The FM page: operators, envelopes, algorithm</b></summary>

<br>

<img src="img/fm.gif" width="720" alt="Editing an FM voice while a chord plays">

**The channel row** (top, on every EDITOR page): number and name, `ROM N` or `FILE`, then the cells:

| Cell | What it does |
|---|---|
| VOL | channel volume (CC 7) |
| L C R | pan (FM only) |
| TUNE | fine tune |
| BEND | pitch bend range in semitones |
| MONO, PORTA | a pair: MONO restarts the attack on legato notes on one voice; PORTA glides. One click picks one; PORTA wins if a lane turns both on |
| TIME | portamento time |

**The graph** (left): the four operators' envelopes for a note C4, on a square-root time axis up to 2 s, Note Off at
1 s. The bright curve is the operator under the mouse (or the last edited). While a note sounds, a line runs along it.

**Right of the graph:** AMS and FMS (how much the LFO moves level and pitch), ARP (the arpeggio row, see below), FB
(operator 1's feedback, a bar of 8), the algorithm's diagram and the digits **0-7** to choose it. Carriers (the
operators you hear) are filled; modulators are outlined.

**The four operator columns:**

| Row | Range | Meaning |
|---|---|---|
| TL | 0-127 | total level: 0 is loudest; on a modulator it sets the brightness |
| MUL | 0-15 | frequency multiple (0 is ½) |
| AR, DR, SL, SR, RR | 31, 31, 15, 31, 15 | attack, first decay, sustain level, second decay, release |
| DT | -3…+3 | detune |
| RS | 0-3 | rate scaling: higher notes run the envelope faster |
| AM | on, off | the LFO's tremolo on this operator |
| SSG | button in the header | SSG-EG shapes: a click opens OFF and 8 shapes |

The header of a column says `OP1 MOD` or `OP2 CARRIER`; a white frame marks the operator the graph shows.

</details>

### Channel 3 by operators and CSM

<details>
<summary><b>CH3 SPECIAL: OPS, 1 NOTE and CSM vowels</b></summary>

<br>

Turn **CH3 SPECIAL** on in the bottom strip. Channel 3 turns pink, and **CH3 NOTES** picks how it plays:

| CH3 NOTES | How channel 3 plays |
|---|---|
| **OPS** (default) | each operator has its own note: MIDI 11, 12, 13 play operators 1-3, MIDI 3 plays operator 4; a released operator dies away while the others sound |
| **1 NOTE** | a note on MIDI 3 plays all four operators |
| **CSM** | the chip's timer keys all four operators over and over, as many times a second as the note's frequency: buzzes, noise and vowels |

Each operator has its own pitch: **SEMI** (-48…+48 semitones), **FINE** (-63…+63 cents) and **FIX** (a fixed pitch:
C4 moved by SEMI and FINE, whatever the key). On channel 3's FM page each operator's header has a tag of its pitch;
a click opens SEMI, FINE and FIX.

**CSM** sets AR 31 on the four operators while it is on (the voice gets its own AR back when you leave it). The rate
is exact to a few cents up to note 71 (B4); above it the timer's steps get coarse. Notes below 32 play as 32.

**Vowels.** Five snapshots in `presets/vowels` beside the plugin make channel 3 sing А, О, У, И, Э in CSM. A snapshot
replaces the whole state, so open one in an empty instance, then play MIDI 3. Details, in Russian:
[csm-vowels.md](csm-vowels.md).

Switching CH3 SPECIAL, CH3 NOTES or the DAC releases channel 3's notes. These settings belong to the project, not to
a sound, a bank or a file.

</details>

### EDITOR: PSG, channels 7-10

<details>
<summary><b>The PSG page: draw the envelope</b></summary>

<br>

<img src="img/psg.gif" width="720" alt="Drawing a PSG envelope and an arpeggio row while channel 8 plays">

The SN76489 has no envelope of its own: the ROM plays one, a frame (1/60 s) at a time. The page draws it:

- **Level bars** on top, from 0 dB down to off. Draw with the mouse, also while the channel plays: the next note uses
  the new envelope.
- **PITCH** under the levels: a shift of -5…+5 semitones per step.
- **The loop strip** over the bars, with two tabs. A click on its body turns the loop off (a shadow stays where it
  was; a click on the shadow brings it back). Drag the tabs to move it.
- **RELEASE or STOP** (a click on the loop's end tab or the strip after it): with RELEASE, Note Off lets the loop finish
  its pass and plays the steps after it; with STOP, Note Off silences at once and the steps after the loop stay dim.
- **The length** (the number at the axis' right): drag it up or down, 124 steps at most.
- **SPD** in the channel row (where FM has PAN): the envelope's speed, `x1.00` in the middle, faster to the right,
  slower to the left (CC 9). The axis and the footer show milliseconds at this speed. The arpeggio row keeps its own
  speed.
- `*` on the name: the envelope was drawn or loaded and differs from its bank place. **STORE** puts it in the bank.

**Channel 10, noise:** the strip shows **NOISE TYPE** (periodic or white) and **NOISE RATE**: L, M, H (the chip's
three clocks), **Tone 3** (the noise follows the note; periodic noise then plays bass) or **Kit**: a drum kit over
every octave (C kick, C# rim, D snare, D# clap, E snare, F low tom, F# closed hat, G tom, G# pedal hat, A tom,
A# open hat, B tom), made for C1-B1, higher octaves play the same kit higher. Tone 3 and Kit use channel 9's tone,
so channel 9 is silent then.

</details>

### Arpeggio rows

<details>
<summary><b>ARP: a row of note shifts the ROM plays</b></summary>

<br>

A sound can carry a row of up to 32 steps, one per frame (60 Hz), each a shift of -24…+24 semitones, with a loop.
The ROM plays it, so it works on a real console too.

- **PSG:** the row is under the envelope. **FM:** press **ARP** right of FMS; the row takes the graph's place.
- Draw steps with the mouse; a double click sets a step to 0. The number at the right is the length; the strip on
  top is the loop.
- **ARP ON / ARP OFF** switches the row off without erasing it: off, it plays as no row, its steps stay dim.
- **STORE** puts the sound with its row into the bank place. Rows live in the project, bank files and snapshots,
  not in TFI, VGI, TYI or EEF files (a dropped file comes without a row).
- The row does nothing on the DAC, on channel 3 in OPS or CSM, or on the noise unless its rate is Tone 3.

</details>

### EDITOR: DAC, samples on channel 6

<details>
<summary><b>The DAC page: drums and samples</b></summary>

<br>

<img src="img/dac.gif" width="720" alt="The DAC page while drums play">

Turn **DAC** on in the bottom strip. Channel 6 then plays samples instead of FM (FM channel 6 is silent), and its
EDITOR page becomes **DAC Samples**. Switching the DAC takes about 0.3 s.

- **The grid**: the 128 MIDI notes, 12 per row. A cell lights while its note sounds. The ROM's own kit sits on notes
  26-86 (one note below General MIDI). A click picks a note for the panel below.
- **Drop WAV files** from Explorer on a cell or on the open note's wave. Several files go to that note and the next
  ones. The sample is kept in the project.
- **The wave** with its tabs: START and END trim the sample; the **LOOP** row over the wave turns the loop on and off.
  The part before the loop plays once, the part after it plays when the key is let go. A click on the loop's end tab
  picks RELEASE or STOP, as on the PSG page. Drag the loop's body to move it whole.
- **The panel:** PITCH and CT (resample by semitones and cents), GAIN, NORMALIZE, FADE (the last 4 ms), ONE-SHOT
  (Note Off doesn't cut it). LOOP and ONE-SHOT exclude each other.
- **REPLACE** opens a file for this note; **CLEAR** gives the note the ROM's sample back (or removes it).
- **Drag a cell** to another note to swap them; with Ctrl it copies.
- **FREE** (top right) is the room left in the ROM for samples, about 2 MB in all. **AUDIO IN** lights while the
  track input reaches the DAC (see [Inputs](#inputs-outputs-and-the-midi-channel-map)).
- **TUNE** (the page's one knob) bends all samples; off centre, a note plays its neighbour's sample.

**How it sounds:** up to four samples at once (SGDK's PCM4 driver): a hat doesn't cut the kick; a fifth note takes
the oldest voice. Velocity sets a sample's volume in 16 steps (the lowest is about -24 dB). All four play at one
rate, 15.2 kHz in the emulator (about 16 kHz on a console), 8 bits; loud samples together clip. Channel 6's PAN puts
all four left, centre or right. A note starts 16-32 ms after its Note On.

</details>

### BANK and libraries

<details>
<summary><b>BANK: 128 FM voices, 128 PSG envelopes, libraries</b></summary>

<br>

<img src="img/bank.gif" width="720" alt="Trying bank places on channel 1, then NEW makes a library and two places go into it">

**The ROM bank** (left list) is what plays. It has 128 FM voices with their arpeggio rows, and 128 PSG envelopes; the
list shows FM while an FM channel is selected, PSG envelopes for channels 7-10, DAC samples for channel 6 with the
DAC on. At first it holds the ROM's General MIDI sounds. It is saved with the project.

- **Click a place** to give it to the selected channel. The channel's Preset knob, a clip's Pgm, a Program Change
  and CC 3 choose places too. The wheel on a channel's name, or Up and Down, steps through the bank.
- **STORE** (on EDITOR) writes the channel's current sound into its place.
- **ADD** and **LOAD** take several instrument files at once; they go to the places one after another.
- The scroll track marks every channel's place.

**Libraries** (right list): any `.mdbank` file in the folder **MDMI Banks** next to the plugin file, for example
`C:\Program Files\Common Files\VST3\MDMI Banks`. The list's bar chooses the library.

- **Click** a library's sound to hear it on the selected channel (the Preset stays, as with a dropped file).
- **Drag** a sound to the other list to copy it: onto a ROM bank place it replaces it; into a library it goes to the
  first free place.
- **CLEAR** on the row under the mouse empties a library's place. **NEW** makes an empty library, named in the save
  dialog (and the folder, if it isn't there).
- Changes are written to the file at once; UNDO writes them back. There is no SAVE for libraries.
- Every instance and every project sees the same libraries. A project never depends on them: what you copied is in
  the project. Rename or delete libraries in Explorer.
- In `C:\Program Files` Windows doesn't let the plugin write: libraries there can be read, not changed. Put the plugin
  in a folder of your own to edit them.

</details>

### ROM: the console's screen

<details>
<summary><b>ROM: the status screen a real console shows</b></summary>

<br>

<img src="img/rom.gif" width="720" alt="The ROM's status screen, then the TV and AV looks">

This is the ROM's own screen, drawn by the emulated Mega Drive, the same picture a console shows on a TV:

- **Left:** channel number, the MIDI channel that holds it, and a stripe joining the rows of one chord.
- **Name and ribbon:** the sound's name, and under it a ribbon of hits scrolling left over about two seconds, in the
  colour of the MIDI channel playing it.
- **Level:** FM rows show a level bar (from velocity, CC 7 and the carrier's envelope). PSG 1-3 show the square wave
  the chip plays; the noise a texture.
- **The note:** white on the hit, then the chip's colour, dim after the release.
- **Right:** FM rows show the carrier's envelope with a dot running along it; PSG rows the envelope as 12 bars. With
  the DAC, channel 6 lists its four voices.
- **Bottom:** the journal's last warning, the bank signature (`BANK C466`), the link load and CPU, the ROM's version.

The **OFF / TV / AV** switch over the picture: see [TV looks](#tv-looks). **EXPORT** in the header: see
[EXPORT](#export-a-rom-for-the-everdrive).

</details>

## The bottom strip: global knobs

<details>
<summary><b>LFO, FILTER, CH3, DAC, RETRIGGER, MASTER</b></summary>

<br>

| Cell | What it does | Console? |
|---|---|---|
| **LFO** | the chip's one LFO on or off | yes |
| **LFO RATE** | 3.98-72.2 Hz, for every channel | yes |
| **LFO RESET** | Off, or MIDI 1-6: every new note of that channel restarts the LFO, so vibrato starts the same way each time | yes, our ROM |
| **FILTER** | low-pass on the output. 3392 Hz is the original console's; fully up is off | the console has its own |
| **CH3 SPECIAL**, **CH3 NOTES** | channel 3 by operators: OPS, 1 NOTE, CSM | yes |
| **DAC** | channel 6 plays samples | yes |
| **RETRIGGER** | how an FM note right after another starts: `Chip` (as the chip does), `Free` (on a free silent voice), `Cut` (from silence) | plugin only |
| **MASTER** | output level, silence to +12 dB, on Main and every channel output. No limiter | plugin only |

A double click on a global cell puts its default back. The footer says when the console ignores a knob.

</details>

## Inputs, outputs and the MIDI channel map

<details>
<summary><b>MIDI channels: what plays where</b></summary>

<br>

One MDMI Slot holds the whole console. A MIDI channel is an instrument of its own:

| MIDI channel | Plays | Output |
|---|---|---|
| 1-5 | FM channels 1-5 (YM2612) | `Ch 1 FM1` … `Ch 5 FM5` |
| 6 | FM channel 6, or DAC samples while DAC is on | `Ch 6 FM6/DAC` |
| 7-9 | PSG square channels 1-3 (SN76489) | `Ch 7 PSG1` … `Ch 9 PSG3` |
| 10 | PSG noise | `Ch 10 Noise` |
| 11-13 | channel 3's operators 1-3 (CH3 SPECIAL, OPS) | `Ch 3 FM3` |

**Chords on FM.** A chord on one FM channel plays on the voices of silent FM channels (with nothing to set up). Its
notes stay on the chord's own output. A channel with PORTA or MONO, channel 3 in Ch3 Special and channel 6 with the
DAC play only on their own voice. Notes beyond the free voices are cut (`CUT` in the rail).

**In Live**, to play several channels from one instrument: put MDMI Slot on a MIDI track. On each other MIDI track set
**MIDI To** to that track, then to **MDMI Slot** and the channel (1-10).

**In Bitwig**: on the other track a **Channel Map** sends its notes to channel N, and on the MDMI track a **Note
Receiver** takes them from that track.

</details>

<details>
<summary><b>Outputs: a track per channel</b></summary>

<br>

<img src="img/routing.svg" width="720" alt="Routing: MIDI tracks into MDMI Slot, its outputs to audio tracks, an audio track into DAC In Ch 6">

The plugin has 11 stereo outputs: **Main** with everything, and one per channel, named by what it plays:
`Ch 1 FM1`, `Ch 2 FM2`, `Ch 3 FM3`, `Ch 4 FM4`, `Ch 5 FM5`, `Ch 6 FM6/DAC`, `Ch 7 PSG1`, `Ch 8 PSG2`, `Ch 9 PSG3`,
`Ch 10 Noise`.

**In Live:**

1. Make an audio track per channel you want apart.
2. Set its **Audio From** to the MDMI Slot track, then to the output (`Ch 1 FM1` … `Ch 10 Noise`).
3. Set **Monitor** to **In**.
4. `Main` keeps playing everything: mute or route away the MDMI track itself, or you hear the channels twice.

**In Bitwig** (CLAP), the separate outputs show up only as chains of the device:

1. On the MDMI Slot device press the **⇄** button, then **Add Missing Chains**. Each output becomes a chain.
2. The track plays the sum of all chains, Main included: mute the channel chains you take apart, or you hear them
   twice.
3. To give a channel its own track, set an audio track's input to that chain of MDMI Slot (`Ch 1 FM1` …).

A channel's output carries all its notes, also its chord's notes on borrowed voices. Channel 3 in Ch3 Special
includes MIDI 11-13. The output ids never change, so Live sets made with older versions keep their routing.

Separate outputs exist only in the emulator: a real console has one mixed output.

</details>

<details>
<summary><b>Input: DAC In Ch 6, a track through the 8-bit DAC</b></summary>

<br>

The plugin has one stereo input, **DAC In Ch 6** (Live shows it as **Sidechain**). Audio sent there plays through the
emulated DAC together with the samples: 8 bits, 15.2 kHz, nothing above 7.6 kHz filtered (it folds back, as the
console's DAC would make it). Only in the emulator, only while DAC is on.

**In Live:**

1. On the MDMI track turn **DAC** on.
2. On the source track set **Audio To** to the MDMI Slot track, then **DAC In Ch 6**.
3. Leave **Mix** in the Sidechain section at 100%.
4. Play. On the DAC page the **AUDIO IN** lamp lights while the input reaches the DAC.
5. Listen on Main or on `Ch 6 FM6/DAC`.

There are no knobs: the source's level sets it; full scale fills the DAC, and the input with loud samples clips. The
FILTER cell at its default (3392 Hz) softens the 8-bit grit; turn it fully up to hear it raw. Step by step, in
Russian: [dac-input-live.md](dac-input-live.md).

</details>

## MIDI CC and automation

<details>
<summary><b>Automating knobs in Live</b></summary>

<br>

- Every channel has its own knobs, so automation lanes for several channels run at once: **387** automatable knobs.
- Too many for Live to list by itself: press **Configure** on the device and touch a cell in the window. The knob then
  shows in the device's panel and can be automated or mapped to a rack **macro**.
- Choosing a channel in the window only changes the view, never a knob or a lane.
- A red dot on a cell: a lane moved it. When a Preset step (from the window, a clip or a lane) changes knobs, Live's
  lanes take over again at their next point: put that point just after the step.

</details>

<details>
<summary><b>MIDI CC from a channel's own track</b></summary>

<br>

A MIDI track sending to a channel moves that channel's knobs with controllers, from clip envelopes or Live's CC
Control. Values are 0-127, scaled to the knob's range; the window shows the new value.

| CC | Knob | Channels |
|---|---|---|
| Program Change | Preset: loads the place, wipes tweaks | 1-10 |
| 3 | Preset, but the same place again keeps tweaks | 1-10 |
| 7 | Volume | 1-10 |
| 10, 77 | Pan | 1-6 |
| 85 | Fine Tune | 1-10 |
| RPN 0,0 (101, 100, then 6) | Bend Range | 1-10 |
| 65, 5 | Porta On, Porta Time | 1-10 |
| 105 | MONO | 1-6 |
| 9 | envelope speed (SPD) | 7-10 |
| 14, 15, 76, 75 | Algorithm, Feedback, AMS, FMS | 1-6 |
| 16-19 | TL of operators 1-4 | 1-6 |
| 20-23, 24-27 | MUL, DT | 1-6 |
| 39-42, 43-46, 47-50 | RS, AR, DR | 1-6 |
| 51-54, 55-58, 59-62 | SR, SL, RR (SR 0-15 by CC) | 1-6 |
| 70-73, 90-93 | AM, SSG | 1-6 |
| 74, 1, 80, 78 | LFO On, LFO Rate, Ch3 Special, DAC | any |
| 81, 82 | Ch3 Notes (Ops, One Note, CSM), LFO Reset (Off, MIDI 1-6) | any |
| 102, 103, 104 | Semi, Fine, Fixed of channel 3's operators (MIDI 3 for op 4, 11-13 for ops 1-3) | 3, 11-13 |
| 12, 13 | Noise Type, Noise Rate | 10 |

Notes, pitch bend and other controllers go to the ROM. The full list with values: [GUIDE.md](GUIDE.md#from-a-midi-track).

</details>

## Files: formats, LOAD, SAVE, drag and drop

<details>
<summary><b>Formats</b></summary>

<br>

| Format | What | Where it goes |
|---|---|---|
| **TFI, VGI, TYI** | one FM voice | a channel 1-6 or a bank place |
| **EEF** | one PSG envelope | a channel 7-10 or a bank place |
| **WAV** | a sample | a DAC note |
| **`.mdbank`** | the bank: 128 FM voices and 128 envelopes, with arpeggio rows | the ROM bank or a library |
| **`.mdsnap`** | a snapshot: everything (channels, bank, samples, globals) | the whole instance |
| **`.bin`** | a ROM for the EverDrive | written by EXPORT |

FM and PSG files come from games and from VGM Music Maker. Arpeggio rows live only in `.mdbank`, `.mdsnap` and the
project, not in TFI, VGI, TYI or EEF.

</details>

<details>
<summary><b>Drag and drop from Explorer</b></summary>

<br>

<img src="img/drop.gif" width="720" alt="A TFI dropped on channel 2, a WAV on a DAC note, an EEF on channel 8">

While a file hovers over the window, the footer says in yellow where it will go, for example
`Turtles Brass 02 > CH3, replaces Grand Piano`. Let go to load it; the footer says `Loaded … to CH2`.

- **On a channel's row** (rail or ALL): the channel takes the voice or envelope and its name. The Preset stays; the
  next preset step wipes the file. SOURCE says `FILE`.
- **On a bank place**: the file replaces that place.
- **A WAV on a DAC note** (grid or wave): the sample goes to that note.
- **Several files at once** go to places one after another.
- **Drag a channel's row onto another** to copy its sound: `COPY CH1 TO CH2, REPLACES …`. Let go on the same row to
  cancel.

</details>

<details>
<summary><b>LOAD and SAVE</b></summary>

<br>

- **LOAD** opens a file by its type: an instrument for the selected channel, a `.mdbank` for the bank, a `.mdsnap` for
  everything. On BANK, LOAD and ADD take several files at once.
- **SAVE** asks for a name and a type: the channel as VGI (FM) or EEF (PSG), the bank (`.mdbank`) or a snapshot
  (`.mdsnap`). A VGI or EEF holds no arpeggio row; the footer says so.
- After LOAD, SAVE or EXPORT the footer says what happened until the mouse moves.
- **The Live set** keeps everything: knobs, the bank, dropped files and samples. Nothing outside it is needed to open
  the project again.
- Names in Cyrillic show transliterated in the window and on the ROM screen (`Bolshaya bochka`); files and the project
  keep them as they are.

</details>

## STORE and UNDO

<details>
<summary><b>STORE, UNDO and Shift+UNDO</b></summary>

<br>

<img src="img/undo.gif" width="720" alt="A tweak stored into the bank, undone and redone">

- **STORE** (EDITOR) writes the channel's sound, with its arpeggio row, into its bank place: `CH1 stored in bank 89`.
  The `*` on the name goes, and `ROM 89` turns white (a replaced place).
- **UNDO** takes back the last step: `Undone: slot 89 back to New Age Pad`. **Shift+click** on UNDO redoes it.
- The history keeps **32 steps**: files, bank places, STORE, drawings, samples, libraries, and Preset steps made in
  the window (the wheel on a name, a click on a place, Up and Down). A run of preset steps on one channel is one step.
- Knob edits and automation stay with the host's own undo (Ctrl+Z in Live).

</details>

## TV looks

<details>
<summary><b>OFF, TV and AV: how the screen reads on a television</b></summary>

<br>

The switch **OFF | TV | AV** over the ROM picture's right edge draws the console's screen as different TVs show it:

| Look | What it shows |
|---|---|
| **OFF** | the ROM's pixels as they are: the brightest and sharpest, the working view |
| **TV** | a CRT fed clean RGB (SCART): soft beam, scanlines, the glass's glow and shadow mask |
| **AV** | a cheap composite TV: blur, colour bleeding and rainbow on thin lines and text |

<img src="img/rom-tv.png" width="49%" alt="The ROM screen in the TV look"> <img src="img/rom-av.png" width="49%" alt="The ROM screen in the AV look">

Only the picture in the window changes: the ROM, the sound and the console stay the same. The project keeps the
choice; projects made with the earlier RGB and COMP open as TV and AV.

</details>

## EXPORT: a ROM for the EverDrive

<details>
<summary><b>EXPORT: your bank and samples on a real console</b></summary>

<br>

<img src="img/export.gif" width="720" alt="EXPORT writes the ROM; the footer names channels not in the bank">

**EXPORT** on the ROM page writes a `.bin` for an EverDrive's SD card. It holds:

- the ROM bank: 128 FM voices with their arpeggio rows, 128 PSG envelopes with theirs;
- the project's DAC samples;
- the names of the places, which the console's screen shows.

On the console, a Program Change plays a bank place, as in the plugin.

**What isn't in the file:**

- what a channel plays that isn't a bank place as it is (a dropped file, tweaks). The footer names those channels:
  `CH2 CH8 not in ROM. 2.0 MB: MDMI Slot.bin`. Put them in the bank with **STORE** first;
- knobs that aren't a sound: LFO, Ch3 Special and its notes, noise, DAC on, pan, volume. The console starts as MDMI
  does, every channel on program 1;
- Master Volume, Retrigger, the TV look, the separate outputs and the DAC input: they are the plugin's own.

The **signature** in the screen's top line (`BANK C466`) is the same in the plugin and on the console when the card
holds this bank and these samples. The ROM is for an NTSC console (60 Hz); on PAL, envelopes and rows run 1.2 times
slower. The ROM file is at most 4 MB.

Not checked on a real console yet.

</details>

## Known limits

<details>
<summary><b>What the plugin can't do, or hasn't been checked</b></summary>

<br>

**Hardware:**

- The sound is BlastEm's emulation; a real console may sound different in places. The PSG plays 3 dB louder than in
  BlastEm, so it can be heard next to FM.
- Not checked on a real console yet: the export, the noise modes, DAC loops, channel 3 by operators, CSM, LFO RESET.
- CSM's rate gets coarse above note 71 (B4). On a console, CSM operators with a high TL may die away faster.
- LFO RESET may still wander by up to 1/128 of the LFO's cycle on a console, and channels with AM jump in level at
  each restart.
- DAC: four voices at one rate, 8 bits, notes start 16-32 ms after Note On, switching the DAC takes about 0.3 s.

**Host and system:**

- Windows 64-bit only. The VST3 is tested in Ableton Live; the CLAP only in a test host (Live loads VST3).
- Each instance unpacks the emulator, an unsigned DLL, to `%TEMP%\MDMI-Slot`; some antivirus programs scan it, and
  the first load can take several seconds.
- Closing or removing the plugin while it is still loading can, rarely, crash or hang the host.
- Arrow keys work only in the VST3, not in CLAP hosts.
- Audio dropouts with ASIO, long sessions, many instances, freezing and export are not fully checked in Live.
- File names not in Latin letters: Cyrillic is transliterated in the window, other letters show as `?`.

</details>

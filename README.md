<div align="center">

# MDMI Slot

**A Sega Mega Drive as an instrument in your DAW.**<br>
YM2612 FM, SN76489 PSG and the DAC, played from MIDI clips by the console's own sound ROM.

VST®3 and CLAP · Windows x64 · GPL-3.0

**English** · [Русский](README.ru.md) · [User manual](docs/manual.md) · [Руководство](docs/manual.ru.md)

<img src="docs/img/all.gif" width="720" alt="The ALL page: the channels playing, each with its live output">

</div>

MDMI Slot runs the [Mega Drive MIDI Interface](https://github.com/rhargreaves/mega-drive-midi-interface) (MDMI)
ROM inside the [BlastEm](https://www.retrodev.com/blastem/) emulator, in the plugin itself. What you hear is
the console's YM2612 FM chip and SN76489 PSG, as the ROM drives them. The same ROM, with your bank and your
samples in it, can be exported for an EverDrive and played on a real console.

This is an **unofficial** project. It is not made or endorsed by the authors of MDMI or BlastEm, nor by Sega.

**Status: 1.0.0.** Tested on one computer, in Ableton Live (VST3) and Bitwig Studio 6.1 (CLAP and VST3). See
[Known issues](#known-issues).

## At a glance

| | |
|---|---|
| **Channels** | 6 FM (MIDI 1-6), 3 PSG square (7-9), PSG noise (10), DAC samples on channel 6 |
| **Window** | ALL, EDITOR (FM, PSG, DAC), BANK and ROM pages, editing with the mouse, 32 steps of UNDO |
| **Automation** | 387 automatable knobs, every channel its own; MIDI CC from each channel's track |
| **Files** | TFI, VGI, TYI (FM), EEF (PSG), WAV (DAC), `.mdbank` (bank), `.mdsnap` (snapshot) |
| **Outputs** | `Main` plus one stereo output per channel, `Ch 1 FM1` … `Ch 10 Noise`; input `DAC In Ch 6` |
| **Hardware** | EXPORT writes the ROM with your bank and samples for an EverDrive on a real console |

## Install

1. Download the newest `MDMI-Slot-<version>-win64.zip` from the
   [Releases page](https://github.com/KPY7030P/mdmi-slot/releases) and unpack it.
2. Close your host. Copy `MDMI Slot.vst3` to `C:\Program Files\Common Files\VST3`.
   For a CLAP host, copy `MDMI Slot.clap` to `C:\Program Files\Common Files\CLAP`.
3. In Live: Settings (Preferences in older versions), Plug-Ins, turn on "Use VST3 Plug-In System Folders" and
   press Rescan. The instrument appears under Plug-Ins as **MDMI Slot**.

To update, replace the files while the host is closed: Live locks the VST3 while it runs. Bank libraries live
in the folder `MDMI Banks` next to the plugin file; updating leaves it as it is.

**Requirements:** Windows, 64-bit (tested on Windows 11), and a VST3 or CLAP host. Tested in Ableton Live
(VST3) and Bitwig Studio 6.1 (CLAP and VST3).

## Quick start in Ableton Live

1. Put MDMI Slot on a MIDI track and open its window. The header says `RUNNING` once the console has booted.
2. Play: MIDI channel 1 plays the first FM channel.
3. To play several channels from one instrument, make more MIDI tracks and set their **MIDI To** to the
   instrument's track, then to the plugin and a channel 1-10. Each channel is an instrument of its own.
4. In the window, pick a channel on the left. **EDITOR** shows its sound, **BANK** the bank, **ALL** every
   channel, **ROM** the console's own screen. Drag a value up or down, or turn the mouse wheel over it.
5. Preset, a clip's Pgm or a Program Change choose a sound from the bank.
6. To automate a knob, press **Configure** on the device and touch the cell in the window.
7. Save the Live set: the project keeps everything, knobs, the bank, dropped files and samples.

<img src="docs/img/tour.gif" width="720" alt="A tour of the pages: EDITOR for FM, PSG and DAC, then BANK, ROM and ALL">

## Quick start in Bitwig Studio

1. Put MDMI Slot (CLAP or VST3) on an instrument track. MIDI channel 1 plays the first FM channel.
2. To play channel N from another track: on that track a **Channel Map** sends its notes to channel N, and on
   the MDMI track a **Note Receiver** takes them from that track.
3. For separate outputs press **⇄** on the device, then **Add Missing Chains**: each output becomes a chain.
   The track plays all chains, Main included, so mute the chains you take apart; an audio track takes a
   channel by setting its input to that chain.
4. The project keeps everything, as in Live.

## Features

Click a section to open it. Everything in more detail: the [user manual](docs/manual.md).

<details>
<summary><b>ALL: every channel on one page</b></summary>

<br>

<img src="docs/img/all.png" width="720" alt="The ALL page">

- One row per channel: number, sound name, a picture of the voice (FM algorithm or PSG envelope), VOL, PAN
  (L C R) and where the sound comes from (`ROM 12`, `FILE`).
- The **OUT** box shows the channel's live output from the emulator: two periods of its lowest sounding note
  (the noise channel the last 5 ms), empty without a note. The boxes are scaled per chip, so a channel at full
  volume fills its box.
- Chords on FM channels play on the voices of silent channels. Green arrows on the left join a chord's
  channel to the rows it borrows; those rows show the borrowed note in green.
- The DAC's row has four squares for the four DAC voices (lit with the key while a voice sounds, orange once it
  played out), VOL and PAN. A click on its OUT box switches between the live wave and a picture of the last
  sample with its loop.
- Notes beyond the free voices are marked `CUT`; the footer over such a row says why (for example
  `1 CUT: PORTA 1 4, SP 3, DAC 6`).
- When the host stops processing, the OUT boxes go flat within 100 ms: the page shows what sounds now.

</details>

<details>
<summary><b>EDITOR, FM: the YM2612 voice</b></summary>

<br>

<img src="docs/img/fm.gif" width="720" alt="Editing an FM voice: release and level of the operators while a chord plays">

- Four operator columns with TL, MUL, DT, RS, AR, DR, SR, SL, RR, AM and SSG-EG. The operators' envelopes
  are drawn as a graph that follows the edits, with a cursor running along it while a note sounds.
- Algorithm (the digits 0-7 under its picture), Feedback, AMS, FMS, Pan, Volume, Fine Tune, Bend Range, Porta and Porta Time.
- **MONO / PORTA**: a pair in the channel's row. With MONO a new note over a held one sounds on the same voice
  with its own attack, without glide; letting go strikes the one below again.
- **Arpeggio row (ARP)**: up to 32 steps, one per frame (60 Hz), -24 to +24 semitones, with a loop. The ROM
  plays it, so it works on a console too.
- **Channel 3 by operators**: with CH3 SPECIAL on, CH3 NOTES picks OPS (each operator its own note, on MIDI 11,
  12, 13 and 3), 1 NOTE, or **CSM**. Each operator has SEMI, FINE and FIX.
- **CSM**: the chip's timer keys channel 3 over and over at the note's frequency, the operators act as
  formants. Five vowel snapshots (А, О, У, И, Э) come in `presets/vowels`;
  how to play them: [docs/csm-vowels.md](docs/csm-vowels.md) (Russian).
- **LFO** and **LFO RESET**: every new note of one chosen channel restarts the chip's LFO, so vibrato and
  tremolo start the same way on each note.
- A double click sets a default: a knob to its preset's value, or, for a channel playing a dropped file, back
  to the file's value (`TL 49. DOUBLE CLICK: 39 FROM FILE`).

</details>

<details>
<summary><b>EDITOR, PSG: envelopes you draw</b></summary>

<br>

<img src="docs/img/psg.gif" width="720" alt="Drawing a PSG envelope and an arpeggio row while channel 8 plays">

- Draw the volume envelope with the mouse, column by column, while the channel plays: the next note uses it.
- A pitch row under the levels, a loop with its own tabs, and a choice of how Note Off ends the note:
  **RELEASE** (the loop finishes its pass, then the steps after it play) or **STOP** (silence at once).
- SPD sets the envelope's speed; the length cell sets how many steps it has.
- The arpeggio row under the envelope works as on FM; ARP ON / ARP OFF keeps it without erasing it.
- **Noise on channel 10**: Noise Type (periodic or white) and Noise Rate: L, M, H, Tone 3 (the noise follows
  the note, periodic noise plays bass) or **Kit**, a drum kit over every octave (C kick, D snare, F# hat…).
- PSG envelopes load from and save to EEF files.

</details>

<details>
<summary><b>EDITOR, DAC: samples on channel 6</b></summary>

<br>

<img src="docs/img/dac.gif" width="720" alt="The DAC page while drums play: the grid lights the keys that sound">

- Turn **DAC** on in the bottom strip; channel 6 then plays samples instead of FM.
- Drop WAV files from Explorer on a key of the grid or on the open note's wave. Trim, tune (PITCH, CT), set
  GAIN and NORMALIZE. A kit built into the ROM is there from the start.
- **Four samples at once** (SGDK's PCM4 driver): a hat doesn't cut the kick. Velocity sets a sample's volume
  in 16 steps. All four play at one rate, 15.2 kHz in the emulator (about 16 kHz on a console).
- **LOOP**: a click on the loop's row over the wave turns it on. The part before the loop plays once, the
  part after it plays when the key is let go. A click on the end tab picks RELEASE or STOP.
- **Track audio through the DAC**: send another track's audio to the plugin's input `DAC In Ch 6` and it plays
  through the emulated 8-bit DAC; the AUDIO IN lamp lights while it does. Routing in Live:
  [docs/dac-input-live.md](docs/dac-input-live.md) (Russian).
- FREE shows how much room is left in the ROM for samples.

</details>

<details>
<summary><b>BANK: 128 FM voices and 128 PSG envelopes</b></summary>

<br>

<img src="docs/img/bank.gif" width="720" alt="Trying bank places on channel 1, then NEW makes a library and two places go into it">

- The ROM bank is what plays: Preset, a clip's Pgm, a Program Change or CC 3 choose a place. At first it holds
  the ROM's General MIDI sounds.
- Click a place to give it to the selected channel; turn the wheel on a channel's name or press Up and Down to
  step through the bank. **STORE** puts the channel's sound, with its arpeggio row, into its place.
- **Libraries**: any `.mdbank` file in the folder `MDMI Banks` next to the plugin file shows as a second list.
  Click a library's sound to hear it, drag it to the other list to copy it, CLEAR empties a place, NEW makes an
  empty library. Libraries are written at once and shared by every instance and every project.
- LOAD or ADD several instrument files at once: they go to the places one after another.

</details>

<details>
<summary><b>ROM: the console's own screen, and EXPORT</b></summary>

<br>

<img src="docs/img/rom.gif" width="720" alt="The ROM's status screen, then the TV and AV looks">

- The ROM's status screen, the same one a real console shows: per channel its sound's name, a ribbon of hits
  scrolling left in the colour of the MIDI channel playing it, a level bar, the note, and the carrier's
  envelope with a dot running along it. PSG rows show their square wave and their envelope as 12 bars.
- **OFF | TV | AV** draws the screen as a CRT shows it over SCART (soft beam, scanlines, shadow mask) or on a
  cheap composite TV (blur, colour bleed, rainbow). Only the picture changes, not the sound.
- **EXPORT** writes a ROM for the SD card with your ROM bank (the 128 FM voices with their rows, the 128 PSG
  envelopes with theirs), the project's DAC samples and the places' names, for an EverDrive on a real console.
  There a Program Change plays a bank place, as in the plugin.

  <img src="docs/img/export.gif" width="720" alt="EXPORT writes the ROM; the footer names channels not in the bank">
- The footer names channels whose sound isn't a bank place (a dropped file, tweaks): put them in the bank with
  STORE first. The signature in the screen's top line is the same in the plugin and on the console when the
  card holds this bank and these samples.
- The ROM is for an NTSC console (60 Hz). Export has not been checked on a real console yet.

</details>

<details>
<summary><b>Outputs and input: a track per channel</b></summary>

<br>

<img src="docs/img/routing.svg" width="720" alt="Routing: MIDI tracks into MDMI Slot, its outputs to audio tracks, an audio track into DAC In Ch 6">

The plugin has a `Main` stereo output with everything, plus one per channel, named by what the channel plays:

| Output | Plays |
|---|---|
| `Main` | every channel |
| `Ch 1 FM1` … `Ch 5 FM5` | FM channels 1-5 |
| `Ch 6 FM6/DAC` | FM channel 6, or the DAC samples while the DAC is on |
| `Ch 7 PSG1` … `Ch 9 PSG3` | PSG square channels |
| `Ch 10 Noise` | PSG noise |

A channel's output carries all its notes, also a chord's notes on borrowed voices. Channel 3 in Ch3 Special
includes MIDI 11-13.

In Live: make an audio track per channel, set **Audio From** to the plugin's track and then **Ch 1 FM1** …
**Ch 10 Noise**, and Monitor to **In**. `Main` keeps playing everything, so mute or route away the plugin's
own track, or you hear the channels twice. In Bitwig, the outputs are chains of the device (**⇄**, **Add
Missing Chains**). Separate outputs exist only in the emulator: a real console has one mixed output.

The input `DAC In Ch 6` (Live shows it as Sidechain) plays another track's audio through the DAC; see the DAC
section.

</details>

<details>
<summary><b>Files, projects and UNDO</b></summary>

<br>

| Format | What | How |
|---|---|---|
| TFI, VGI, TYI | FM voice | drop on a channel's row or a bank place, LOAD; SAVE writes VGI |
| EEF | PSG envelope | drop, LOAD, SAVE |
| WAV | DAC sample | drop on a key of the DAC grid or on its wave |
| `.mdbank` | the whole bank, with arpeggio rows | LOAD, SAVE, libraries in `MDMI Banks` |
| `.mdsnap` | snapshot of everything | LOAD, SAVE |
| `.bin` | ROM for the EverDrive | EXPORT on the ROM page |

<img src="docs/img/drop.gif" width="720" alt="A TFI dropped on channel 2, a WAV on a DAC note, an EEF on channel 8">

- Drop files from Explorer. While a file hovers over the window, the footer says in yellow where it will go
  (`... > CH1, replaces ...`).
- Drag a channel's row onto another to copy its sound (`COPY CH1 TO CH2, REPLACES ...`).
- **STORE** writes the channel's sound into its bank place. **UNDO** keeps 32 steps of files, bank places, STORE
  and preset steps; Shift+click redoes. Knob edits and automation stay with the host's undo.

<img src="docs/img/undo.gif" width="720" alt="A tweak stored into the bank, undone and redone">

- The host's project saves everything; nothing outside it is needed to open the project again.
- Names in Cyrillic show transliterated in the window and on the ROM's screen; files keep them as they are.

</details>

<details>
<summary><b>Automation, MIDI CC and macros</b></summary>

<br>

- Every channel has its own knobs, so automation lanes for several channels run at once: 387 automatable
  knobs in all. Press Configure in Live and touch a cell to add it to the device's panel, then map it to a
  rack macro like any other parameter.
- A MIDI track sending to a channel moves that channel's knobs with controllers, from clip envelopes or
  Live's CC Control: CC 7 volume, CC 10 pan, CC 16-19 TL of the operators, CC 43-46 AR, CC 105 MONO, and many
  more. The full table: [docs/GUIDE.md, From a MIDI track](docs/GUIDE.md#from-a-midi-track).
- **Global strip** at the bottom: LFO on and rate, LFO RESET, FILTER (3392 Hz is the console's own),
  CH3 SPECIAL and CH3 NOTES, DAC, RETRIGGER and MASTER.
- **RETRIGGER** decides how a note right after another starts: `Chip` (as the chip does), `Free` (on a free
  voice) or `Cut` (from silence).
- **MASTER** sets the output from silence to +12 dB, on Main and every channel output. No limiter: above
  0 dB the plugin can clip.

</details>

<details>
<summary><b>On a real console</b></summary>

<br>

- EXPORT on the ROM page writes the `.bin` for an EverDrive: the bank, the arpeggio rows, the samples and the
  names. On the console, a Program Change plays a bank place, as in the plugin.
- What isn't a sound isn't in the file: LFO, Ch3 Special and its notes, noise, DAC on, pan and volume. The
  console starts as MDMI does, every channel on program 1. Master Volume and Retrigger are the plugin's own.
- The plan is to play the emulator and a Genesis MK-1631 side by side from the same MIDI, so a show can go on
  if the console fails ([docs/VISION.md](docs/VISION.md), Russian).
- Not checked on a real console yet: the export, the noise modes, the DAC loops, channel 3 by operators, CSM
  and LFO RESET. They are written the same way for both.

</details>

## Known issues

- **Closing or removing the plugin while it is still loading** can, in rare cases, leave a thread running and
  crash or hang the host. A crash inside the emulator can also hang the host instead of only silencing the
  plugin. A failed engine leaves its DLL in `%TEMP%`.
- **Unsigned DLL in `%TEMP%`.** Each instance unpacks the emulator, an unsigned DLL, to `%TEMP%\MDMI-Slot`.
  Some antivirus programs scan or block it; the first load can then take several seconds.
- **Audio dropouts with ASIO drivers** have not been checked yet. Long sessions, many instances, freezing and
  export are not fully checked in Live either.
- **Arrow keys** in the window work only in the VST3 version, not in CLAP hosts.
- **File names that are not in Latin letters**: Cyrillic shows transliterated (Bas for Бас) in the window and
  on the ROM's screen, other letters as `?`. The name itself stays as it is in files and the project.
- **Libraries in `C:\Program Files`** can be read and copied from but not changed: Windows doesn't let the
  plugin write there. Put the plugin in a folder of your own to change them.
- **Windows only.** There are no Mac or Linux builds.
- The sound is BlastEm's emulation. A real console may sound different in places. The PSG plays 3 dB louder
  than in BlastEm, so it can be heard next to FM.

## Documentation

- **[User manual](docs/manual.md)** ([Русский](docs/manual.ru.md)): every page and control, inputs and outputs,
  MIDI CC, files, DAC samples, EXPORT, TV looks, UNDO and STORE, known limits.
- [docs/GUIDE.md](docs/GUIDE.md): the pages, knobs, MIDI controllers and how the code works (English).
- [docs/csm-vowels.md](docs/csm-vowels.md), [docs/dac-input-live.md](docs/dac-input-live.md),
  [docs/VISION.md](docs/VISION.md): CSM vowels, the DAC input in Live, the project's goals (Russian).

## Building from source

Needs Docker and Git Bash on Windows; nothing else is installed on the system. Python with numpy runs the tests.

```bash
sh tools/build_plugin.sh
sh tools/test/run_tests.sh
```

The plugins land in `build/cmake/out`. `tools/install.sh <folder>` copies them to a folder and checks them.
The source zip of a release holds every dependency, so it builds without network apart from the Docker
images. The pictures on this page are recorded from the real window by `gui_test` with `MDMI_README_FRAMES`
and joined by [tools/readme_gifs.py](tools/readme_gifs.py).

## Licence

The plugin's own code is licensed under the GNU General Public License, version 3 or later ([LICENSE](LICENSE)).
The plugin as distributed contains BlastEm (GPL-3.0-or-later) and the MDMI ROM (GPL-3.0), so the binaries are
under GPL-3.0. BlastEm, MDMI v1.34 and clap-wrapper are modified; the changes are in `patches/`, see
[NOTICE](NOTICE).
The licences and copyright notices of all included components are in
[THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).

## Thanks

- Robert Hargreaves (rhargreaves) for the [Mega Drive MIDI Interface](https://github.com/rhargreaves/mega-drive-midi-interface),
  its PCM samples and its tests.
- Michael Pavone for [BlastEm](https://www.retrodev.com/blastem/), and ulalume for the fork the plugin builds on.
- Stephane Dallongeville for [SGDK](https://github.com/Stephane-D/SGDK).
- kuma4649 for the MDPlayer font and colours in the ROM, and Vitaliy Novichkov (Wohlstand) for the XG FM bank
  from libOPNMIDI and the OPN2 file format notes.
- Frank Wen for the Fluid R3 SoundFont the samples come from.
- The CLAP and clap-wrapper developers, and Steinberg for the VST3 SDK.

## Trademarks

Sega and Mega Drive are trademarks of Sega Corporation. VST is a registered trademark of Steinberg Media
Technologies GmbH. This project is not affiliated with either.

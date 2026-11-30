# Mega Drive MIDI Interface: what MDMI Slot changed, for its author

Hello Robert. MDMI Slot ([github.com/KPY7030P/mdmi-slot](https://github.com/KPY7030P/mdmi-slot)) is a free,
unofficial CLAP/VST3 instrument for Windows. It runs your MDMI ROM in an embedded BlastEm, so a DAW
track plays the YM2612, the PSG and the DAC, and the plugin can write the same ROM, with the user's
bank inside, to an SD card for a console. To get there we changed MDMI. This page lists every change,
so you can see what we did to your code and take what you want.

**What we offer you**, in order of how useful we think it is:

1. [Two build-environment breakages](#0-the-build-environment-two-breakages) in MDMI's own Dockerfile
   and `make test`. A few lines.
2. [M1](#m1-the-note-stack-loses-a-held-key): a bug fix in the note stack, with five unit tests. A ready
   patch.
3. [M2](#m2-psg-notes-break-when-the-dac-is-switched): PSG notes break when the DAC is switched. A
   ready patch for the PSG part.
4. [M3](#m3-pitch-bend-wraps-at-the-bottom-of-the-keyboard): a bug report: pitch bend wraps around at
   the bottom of the keyboard.
5. [M4](#m4-small-fixes): small fixes. A ready patch for the log part.
6. [M5](#m5-psg-envelopes-per-program-sysex-0a-01-issue-52): PSG envelopes per program (`0A 01`), which
   is your issue #52.

The rest (M6–M16) is for information: features we added for the plugin, which you may like as ideas,
and parts that only make sense inside it. [All changes to the MIDI interface](#every-change-to-the-midi-interface)
are in one table below.

**Nothing here has run on a console yet.** Every timing and hardware statement below comes from
BlastEm, from the SGDK and MDMI sources or from documentation, and each section says which. You have
tested v1.34 on hardware; we have not tested any of our changes there.

## Where the code is

- **Ready patches** for M1, M2 (PSG part) and M4 (log part) are in [patches/](patches/). They are
  `git format-patch` files against tag `v1.34` (`6cfe921`). Each says in its message what it does, how to
  see the bug and what was tested. They apply on their own, or together in the order 1, 3, 2.
- **Everything else** is in one large patch against `v1.34`:
  [`patches/0003-mdmi-psg-envelopes.patch`](https://github.com/KPY7030P/mdmi-slot/blob/v1.0.0/patches/0003-mdmi-psg-envelopes.patch)
  in the plugin repository (69 files, about 10,100 lines added and 700 removed; about half of it is tests
  and the status screen). Its name is historical: it began with PSG envelopes. Each section below names
  the files and functions where its part lives; use those as the map. Many changed places carry a
  comment starting `MDMI plugin fork`, but not all. Tags such as `stage 20` or `(D61)` in the comments
  refer to our own plan and can be ignored.
- The plugin builds the ROM in your SGDK image, `ghcr.io/rhargreaves/docker-sgdk:v2.00-mw-bs`, with
  `make release`. With the whole patch, `make test` is green (unit and system tests).

## 0. The build environment: two breakages

These are about MDMI's own repository as it is today. They are not about our changes.

1. **`apt-get update` fails in MDMI's Dockerfile.** Debian 11 (bullseye), the base of
   `docker-sgdk:v2.00`, has left `deb.debian.org`. Its packages are still on `archive.debian.org`.
   We put this before `apt-get update`:

   ```dockerfile
   RUN printf '%s\n' \
       'deb http://archive.debian.org/debian bullseye main' \
       'deb http://archive.debian.org/debian-security bullseye-security main' \
       'deb http://archive.debian.org/debian bullseye-updates main' \
       > /etc/apt/sources.list
   ```

2. **`make test` hangs on current Docker kernels.** The ASan runtime of the image's gcc 10 loops
   forever at start-up on recent kernels unless address randomisation is off. We run the tests as
   `docker run --privileged ... sh -c 'setarch x86_64 -R make test'` (`setarch` needs `--privileged`).

With both, unmodified `v1.34` built in that image is byte-identical to your released ROM (SHA-256
`cd4dc4f009b5bda80167e92d4def35b5dbae152684e4ec78c71fd644bb97cfce`), and `make test` passes.

---

# Offered

## M1. The note stack loses a held key

**The bug.** On a channel that plays one voice at a time (an FM channel in static mode with one voice,
or a PSG channel), v1.34 removes the released key from the stack and then *pops* the next one. When
the released key was not the sounding one, that pop throws away a key that is still held. Without
portamento:

1. Hold C, then D. The stack is `C D`, and D sounds.
2. Release C. C is removed, then D is popped: the stack is empty, while D still sounds and is held.
3. Press E, then release it. The stack is empty, so the channel goes silent although D is still held.

With portamento the same loss shows in a legato chain. Press each note before releasing the previous
one, five times: from the third note on, each note strikes instead of gliding. Also, after All Notes
Off the old keys stayed in the stack, and a later Note Off could start one of them again.

**The fix** (`src/midi.c`, `src/note_priority.c`):

```diff
-    u8 nextMostRecentPitch = note_priority_pop(&midiChannel->notePriority);
+    u8 nextMostRecentPitch = note_priority_peek(&midiChannel->notePriority);
@@
                 if (midiChannel->portamento) {
-                    note_priority_push(&midiChannel->notePriority, nextMostRecentPitch);
                     devChan->glideTargetPitch = nextMostRecentPitch;
@@ static void all_notes_off(u8 ch)
+    note_priority_init(&midiChannels[ch].notePriority);
```

`note_priority_peek` is new. Peeking leaves the stack equal to the keys that are held; the push for
portamento existed only to undo the pop. The patch also clears `glideTargetPitch` in
`dev_chan_note_off` and `all_notes_off` (M12): a voice released in mid-glide kept its target, and when
it later took a note for another MIDI channel (remap, or dynamic mode) that note glided to the old
target without a key-on.

**Compatibility.** No change to any message. Behaviour changes only in the cases above, where v1.34
went silent or struck. It is 68000 logic with no timing in it.

**Patch:** [`mdmi-1-note-stack-keeps-held-keys.patch`](patches/mdmi-1-note-stack-keeps-held-keys.patch),
with five unit tests in `tests/unit/test_midi_portamento.c`.

## M2. PSG notes break when the DAC is switched

**The bug.** CC 78 (DAC enable) loads another Z80 driver. SGDK's `Z80_loadDriver` resets the PSG
(`PSG_reset`: tone 0, silence on every channel) and the YM2612. MDMI's shadows still hold the old values,
and MDMI writes a register only when its value changes. To hear it on v1.34:

1. Hold a note on MIDI channel 7 (PSG 1), say C5, with the default envelope.
2. While it sounds, send CC 78 = 127 on MIDI channel 6.
3. The note drops to tone 0, a very low buzz, or goes silent, and stays that way until its envelope
   changes level.

Held FM notes go silent too, until the next note, and register `0x27` reads 0, so channel 3 leaves
special mode while MDMI still thinks it is in it.

**The fix, PSG part (the patch).** `midi_psg_chip_reset()` in `src/midi_psg.c` sets the PSG shadow to
what the chip now holds and writes every sounding note's tone and level again. `enable_dac` calls it
after `synth_enable_dac`:

```c
void midi_psg_chip_reset(void)
{
    for (u8 chan = 0; chan < MAX_PSG_CHANS; chan++) {
        MidiPsgChannel* psgChan = psg_channel(chan);
        psgChan->freq = 0;
        psgChan->attenuation = PSG_ATTENUATION_SILENCE;
        if (psgChan->noteOn) {
            apply_tone(psgChan, envelope_tone(psgChan));
            apply_attenuation(psgChan, effective_attenuation(psgChan));
        }
    }
}
```

**The FM part (in the large patch, not in the ready one).** `synth_restore_chip()` in `src/synth.c`
writes the whole FM shadow back (every register of channels 1–6, and the LFO). It takes the Z80 bus once
for the ~190 writes, about 5 ms in BlastEm, instead of once per write, about 10–14 ms. `enable_dac` then
keys again the FM channels that hold a note. Every write of `0x27` goes through one shadow
(`write_ch3_mode_reg`), which is written again after each driver load. `synth_direct_write_ym2612`
(SysEx `08`/`09`) also stores D2R (`0x70`–`0x7E`) in the shadow, so the restore does not put an old
value back. In our tree this is tangled with channel 3's per-operator keys (M7) and CSM (M8). A v1.34
version would be `synth_restore_chip` plus the re-keying, without those.

**Compatibility.** No new messages. A re-keyed FM note starts its attack again, since the chip was
reset. **Hardware:** the reset is SGDK's own code, so a console should behave as BlastEm does. The 5 ms
bus hold is a BlastEm number only.

**Patch:** [`mdmi-2-psg-survives-driver-switch.patch`](patches/mdmi-2-psg-survives-driver-switch.patch),
PSG part only, with one unit test in `tests/unit/test_midi_psg.c`.

## M3. Pitch bend wraps at the bottom of the keyboard

**The bug** (a report; we have no small patch for v1.34). `pc_shift` in `src/pitchcents.c` adds cents
in a `u16`:

```c
u16 totalCents = ((pc.pitch * 100) + pc.cents) + centsAdd;
```

A sum below zero wraps: the formula gives, for key 45 bent down by 48 semitones, `4500 - 4800`, which
becomes 65,236 cents, pitch 652, and 140 as the `u8` of `PitchCents`. Note On refuses keys below the
voice's range (PSG 45, FM 11), so the wrap is reached only when the bend range is larger than the key.
To hear it on v1.34: on MIDI channel 7 (PSG 1), set the bend range to 48 semitones (RPN 0), send Note On
key 45, then bend fully down. Instead of going down, the PSG jumps up to a high tone. FM key 11 with a
bend range of 12 bent fully down does the same. A related edge: a note bent outside the voice's range
while it sounds is played there, though Note On would have refused that key.

**What we did** (the large patch, `effectivePitchCents` in `src/midi.c`): bend, fine tune (and our
arpeggio step, M9) are added as `s32` cents, then the sum is clamped once to the keys the voice can play:
FM 11–106, PSG tone 45–127. The key the player pressed decides whether the voice sounds at all. This
sits on top of our other pitch code, so it is not a small patch for v1.34. For v1.34, doing the sum in
`pc_shift` as signed and holding the result within 0–127 would remove the wrap.

## M4. Small fixes

- **Program numbers in logs are 1-based**, as on the screen and in every DAW: "Prg %d: FM preset stored
  / cleared / dumped" now prints `program + 1`. The unit tests match the format string, not the value.
  **Patch:** [`mdmi-3-log-program-numbers.patch`](patches/mdmi-3-log-program-numbers.patch).
- **Store Program (`0A`) checks its length per type** (large patch, `store_program` in `src/midi.c`).
  v1.34's SysEx table fixes `0A`'s length at `6 + 4 × 11`, which only fits FM. We made the table
  entry variable and check the length in `store_program` for each type, with `Invalid length` in the
  log otherwise. M5 and M9 need this.
- **"No SRAM" is info, not a warning** (`src/sram/midi_fm_sram.c`). On an EverDrive X3, and in an emulator with
  no SRAM, this is the normal case, and the warning filled the on-screen log.

## M5. PSG envelopes per program, SysEx `0A 01` (issue #52)

`midi.h` already reserves type `01` of Store Program for the PSG, but v1.34 does not implement it. We did:

```
F0 00 22 77 0A 01 <program> <hi lo> <hi lo> ... F7
```

Each EEF byte goes as two nibbles, up to 124 steps (`MAX_STORED_ENVELOPE_STEPS`). The envelope is stored
in one of 128 program slots in RAM. Program Change on a PSG channel then selects it from the next note,
the same way Program Change picks an FM user preset.

**Why.** In v1.34, Program Change on a PSG channel picks from the fixed `ENVELOPES` table in the ROM,
and SysEx `06` loads one user envelope for all four PSG channels at once. A song usually wants different sounds on its PSG lead and on the noise, and we wanted
each PSG channel to work like an FM channel with presets.

**How** (`midi_psg_store_envelope` in `src/midi_psg.c`). The slot's tail is filled with `EEF_END`, so a
shorter envelope stored over a longer one ends inside its slot. An empty slot falls back to `ENVELOPES`,
so the built-in envelopes keep their program numbers. A reset (`midi_psg_reset`) empties every slot. **A sounding note plays a
copy:** at Note On the slot is copied into a buffer per PSG channel (4 × 125 bytes). Without the copy,
storing another envelope under the same program changed or cut a note in mid-sound. Envelopes from
`ENVELOPES` and from `06` are not copied, as in v1.34.

**Cost.** About 16.6 KB of RAM for the 128 slots, which leaves about 14 KB of heap. You may want fewer
slots, or slots allocated on demand.

**Compatibility.** `06` works as before. A ROM that never receives `0A 01` behaves as v1.34. A note
takes, in this order: the `06` envelope if one is loaded, else its program's stored slot, else
`ENVELOPES` (`init_envelope`). It is RAM and SysEx parsing only, no timing.

**Tests:** `tests/unit/test_midi_sysex.c` (store, invalid lengths), `tests/unit/test_midi_psg.c`.

---

# Every change to the MIDI interface

Compared with v1.34. "Any" means any MIDI channel. MIDI channels are numbered 1–16.

| Message | Channel | v1.34 | Our fork | Section |
|---|---|---|---|---|
| SysEx `0A 01` Store Program, PSG | – | reserved, not implemented | stores a PSG envelope in program slot 0–127 | M5 |
| SysEx `0A 02` / `0A 03` | – | – | arpeggio row of an FM / PSG program | M9 |
| SysEx `0A` length | – | fixed, FM only | checked per type | M4 |
| SysEx `08`/`09` to `0x70`–`0x7E` (D2R) | – | written to the chip | also kept in the shadow | M2 |
| SysEx `08` to `0x27` | – | written to the chip | bits 1–3 kept in the `0x27` shadow | M8 |
| Program Change | PSG 7–10 | picks an envelope from the fixed `ENVELOPES` table | picks the program's stored slot, or `ENVELOPES` when it is empty (a loaded `06` still wins) | M5 |
| CC 7 Volume | 6 with DAC on | no effect | scales the velocity of new DAC voices | M13 |
| CC 9 | any channel playing a PSG voice (7–10 by default) | – | envelope speed: 64 = ×1, 0 = ×1/16, 127 = ×4 | M11 |
| CC 10 Pan | 6 with DAC on | no effect (`midi_dac_pan` is empty) | pans the DAC | M13 |
| CC 12 | 10 | – | noise type: 0–63 periodic, 64–127 white | M6 |
| CC 13 | 10 | – | noise rate: N/512, N/1024, N/2048, from tone 3, KIT | M6 |
| CC 78 DAC Enable | FM 1–6 | `drv_pcm`, one sample | PCM4, four voices; PSG and FM state kept | M2, M13 |
| CC 81 Ch3 Notes | any | – | channel 3: 0 OPS, 1 ONE NOTE, 2 CSM (`value × 3 / 128`) | M7, M8 |
| CC 82 LFO Reset | any | – | off, or the MIDI channel 1–6 whose attacks restart the LFO | M7 |
| CC 102 / 103 / 104 | 3, 11–13 | – | channel 3 operator: semitones, cents, fixed at C4 | M7 |
| CC 105 MONO | FM 1–6 | – | ≥ 64: overlapping notes strike again instead of legato | M10 |
| Note On / Off | 3, 11–13 in OPS | MIDI 3 keys all four operators | MIDI 11–13 play operators 1–3, MIDI 3 operator 4 | M7 |
| Note On | 6 with DAC on | one sample at a time | voice of four, velocity is volume | M13 |
| Note On / Off | 10 at KIT rate | – | a GM drum per key | M6 |
| Note Off | PSG | cuts a note in the envelope's intro | a loop with a tail releases through it | M11 |
| Pitch bend | all | `u16` sum, wraps below key 0 | `s32` sum, clamped once to the voice's keys | M3 |
| All Notes Off, All Sound Off, GM reset | – | PSG release tails play on | PSG and DAC stop at once; note stacks emptied | M1, M11 |

No message of v1.34 was removed or given another meaning, except where the table says so for
channel 3 in OPS (M7) and the envelope release (M11).

---

# For information

Features we added for the plugin. They are in the large patch, they work in BlastEm, and none has been
checked on a console. We list them in case you want an idea, not as patches.

## M6. PSG noise type and rate by CC

**What** (`src/midi_psg.c`). On MIDI channel 10 only: CC 12 sets the noise type, CC 13 the rate. The mode
is written as one byte, `E0 | mode`, never followed by a data byte. It is written at each Note On on
channel 10 (a write resets the noise generator, so hits sound even), at a mode change, and after a driver
load.

- **From tone 3:** note `k` writes the tone of key `k + 48` into PSG channel 3. Periodic noise loops over
  16 bits on Sega's PSG, so it sounds four octaves (48 keys) below that tone, which puts it on key `k`.
  While this runs, channel 3's own notes write nothing.
- **KIT:** a General MIDI drum layout in each octave (C kick, D snare, F# closed hat, A# open hat and so
  on). Each drum is a type and a tone-3 value made for keys 36–47; an octave up halves the value.

**Why one byte.** BlastEm and SMS Power's PSG documentation disagree about a data byte that follows a noise
latch byte, but agree on a lone latch byte. **Compatibility.** CC 12 and 13 are unused by MDMI. **For you:**
noise type and rate by CC fill a real gap; the CC numbers and KIT are our choices.

## M7. Channel 3 by operators, and LFO reset

**What** (`src/midi.c`, `src/synth.c`, new `tests/unit/test_midi_ch3.c`):

- **CC 81 Ch3 Notes**, any channel: 0 OPS, 1 ONE NOTE, 2 CSM (M8).
- In **OPS**, each operator of channel 3 has its own Note On and Off: MIDI 11–13 play operators 1–3, MIDI 3
  plays operator 4. `synth.c` keeps a shadow of channel 3's key bits and writes `0x28` as `mask << 4 | 2`.
- **CC 102 / 103 / 104**, on an operator's channel: semitones (±48), cents, and Fixed (the operator plays
  C4 whatever the note). The operator's pitch is clamped to 11–106.
- **CC 82 LFO Reset:** each new FM attack on the chosen channel writes `0x22` without the LFO, then `0x22`
  from the shadow. The chip has one LFO, so this restarts vibrato for every channel.

**Compatibility.** **This changes v1.34:** in OPS, MIDI 3 no longer keys all four operators. ONE NOTE with
Fixed is the closest to the old behaviour. Upstream, this would need a switch. **Hardware:** no extra wait
after the LFO write: SGDK's write already waits out the chip's busy time (about 25 µs), and BlastEm clears
the LFO step within one chip sample (18.8 µs). On a console the vibrato's start may vary by one LFO step.

## M8. CSM on channel 3

**What** (`src/synth.c`, `src/midi_fm.c`, `src/midi_fm_sm.c`): Ch3 Notes = 2. Timer A keys channel 3's four operators at the
note's frequency, which gives the speech-like CSM sound.

- Timer A from a table: `NA = 1024 − round(53267 / f)` NTSC (52781 PAL), cents interpolated. Below note 32,
  NA is 0. In CSM the ROM never writes `0x28` for channel 3.
- **Note Off is a mode change** (`0x27` mode `10 → 01`), not a timer stop. In BlastEm, stopping the timer
  right after an overflow left the operators keyed in 7 of 200 tries; the mode change, in 0 of 200.
- **AR 31 while in CSM.** Timer A keys the operators for one sample, and only AR 31 attacks within it.
  The ROM writes AR 31 to the chip for channel 3 while CSM is on; the stored voice keeps its AR.
- A pitch change under a sounding note writes only `0x24`/`0x25` and the formants, so legato works.

**Hardware:** CSM is one of the least emulated corners of the YM2612. All of this needs a console first.

## M9. Arpeggio rows, SysEx `0A 02/03`

```
F0 00 22 77 0A 02|03 <program> <loop | 7F> <step + 64> ... F7     (02 FM, 03 PSG; no steps clears)
```

Up to 32 steps, one per frame from Note On, each a shift of ±24 semitones, with an optional loop step. Two
tables in RAM (FM and PSG, 128 programs each, about 8.7 KB; `src/arp_rows.c`). A voice copies its program's
row at Note On. `midi_tick` steps the row once per frame, together with portamento, so a pitch is written
at most once per frame (`process_pitch` in `src/midi.c`). Not applied to the DAC, to channel 3 in OPS, or to
the noise at KIT. Doing arpeggios in the ROM rather than as a stream of notes keeps them within a slow
console link and inside an exported ROM. On the PSG an envelope step and an arpeggio step can both write
the tone in one frame; we left that, because reordering frame handlers would have touched MDMI's timing.

## M10. MONO, CC 105

CC 105 ≥ 64 on an FM channel. A note played over the sounding one on a channel that plays alone strikes
again: key-off, then key-on on the same voice. Releasing the top key strikes the one below again. Without
MONO, overlapping notes slide legato with no new attack. Portamento wins over MONO. The chip needs the
key-off to last at least one chip sample (18.8 µs); SGDK's busy wait between the two writes (about 25 µs)
gives that, by reading the SGDK source. Tests: `test_midi_mono_*` in `tests/unit/test_midi_portamento.c`.

## M11. PSG envelope release and speed

**Release** (`src/midi_psg.c`). In v1.34 a Note Off during an envelope's intro (before its loop) cut the
note, and a loop with no steps after its end played its pass out. Now a loop that has a tail (steps after
the loop end) releases even from the intro: the rest of the intro, the loop once, then the tail. A loop
without a tail stops at once. All Notes Off, All Sound Off and a GM reset silence the PSG at once, so no
tail plays on after a DAW's stop. **This changes how existing EEF envelopes with loops end.** A one-step
loop sounds the same.

**Speed.** CC 9 on a MIDI channel that plays a PSG voice (7–10 by default) sets that voice's envelope speed: 64 = ×1 (as before), 0 = ×1/16,
127 = ×4. A frame takes as many steps as have built up (0 to 4), and a step that ends the note ends the
frame's steps. The curve is one table, `src/env_speed.h`. Reset to ×1 in `init_midi_channel`.

## M12. A voice released mid-glide forgot nothing

Part of M1's patch: `dev_chan_note_off` and `all_notes_off` clear `glideTargetPitch`. See M1.

## M13. DAC: four voices on PCM4, and three races in SGDK's driver

**What** (`src/midi_dac.c` new, `src/pcm_driver.c` new, `src/pcm_sample.c`, `res/samples.res`):

- DAC Enable loads SGDK 2.00's **PCM4** driver instead of `drv_pcm`: four sample voices mixed on the Z80
  at one rate of about 16 kHz (every sample is now `PCM4 15500`). The same key takes its own voice, then a
  free one, then the oldest. Velocity is the voice's volume.
- `PcmSample` gets a flags byte in its padding (byte 9; the record stays 10 bytes): `PCM_LOOP` (repeat until
  Note Off, in whole 256-byte blocks), `PCM_ONE_SHOT` (Note Off does not cut it) and `PCM_MARKS` (a 14-byte
  record with loop start, loop end and a release after Note Off).
- CC 10 pans the DAC. CC 7 on channel 6 scales the velocity of new voices, `velocity × (CC7 + 1) >> 10`.
- Each start waits until the driver has copied it. A stop is sent as a command to play the null sample,
  instead of writing the driver's live address and length.

**Three races in SGDK's `drv_pcm4`** (for SGDK's author; found by reading the driver's Z80 RAM from the
68000 side in BlastEm):

1. `stopChannel` ends with `LD HL,STATUS+1 / RES v,(HL)` for every idle voice on every pass. The 68000 can
   take the bus inside that read-modify-write, and a loop bit it changed meanwhile is written back as it
   was: loops that never start, or start again after their release.
2. `handlePlayCommand` clears a start with `RES v,(COMMAND)` on the byte all four voices share. A bus grab
   inside it loses a start the 68000 just set for another voice, so a drum hit never plays.
3. Between `RES` COMMAND and `SET` STATUS, a voice looks free to the 68000, so a new start can overwrite one
   being copied. We avoid this in the ROM by waiting for the copy.

Our ROM patches the loaded driver in Z80 RAM (`pcm_driver_keep_loop_bits`, `pcm_driver_own_commands` in
`src/pcm_driver.c`). Both edits keep the instructions' size and cycles; the second gives each voice its own
command byte at `$0130+v`, RAM the driver's code jumps over. The right fix is in the driver's source.
**Hardware:** BUSREQ can land at the end of any Z80 M-cycle on a console too, so we expect the races there.

**Also seen:** in BlastEm, SGDK's PCM rates play 2–3% below their names (31460, 21600, 15820, 13235, 10880,
7930 Hz), so samples made for 22050 Hz play about 37 cents flat. Not measured on a console.

**Compatibility.** A different driver is a different sound: one rate of about 16 kHz instead of up to
32 kHz, starts 16–32 ms later, and a loud sum clips. We chose four voices knowing this. **For you:** the
flags byte (one-shot, loop) could work with `drv_pcm` alone.

## M14. The ROM's status screen

`src/ui.c`, `src/ui_tiles.c` (new), `src/ui_fm.c`, a VInt hook in `src/scheduler.c`. v1.34's text screen
became a status screen: per channel the sound's name, a ribbon of hits, a level meter, the PSG's wave, the
operators' envelope with a moving dot, and a log of warnings. It also shows the bank's name and a CRC-16, so
the plugin and the console can show they hold the same bank. It writes at most 64 words of VDP per frame
plus a VInt queue of up to 40, and was judged by MIDI latency (every key-on within 40 ms in our timing
tests), not by looks. Two counters were added to the voice in `midi.c` for it (`hits`, `lastPitch`); the MIDI
code knows nothing else about the screen. A picture is in the plugin's README. Large and tuned to our tests;
offered only as an idea.

## M15. Tables the plugin writes into the built image

The plugin's export writes the user's bank into a copy of the ROM at addresses from `out/symbol.txt`: FM
voices over `M_BANK_0`, `ENVELOPES`, the sample table, and two new tables in `.rodata`, `ARP_ROWS`
(`src/arp_rows.c`) and `PROGRAM_NAMES` (`src/program_names.c`). They look constant and empty to the
compiler, so the code reads them through an empty `asm` barrier (`__asm__("" : "+g"(arpRows));`). A reset
copies the rows from the image, so a GM reset keeps the bank. Plugin-only.

## M16. Tests and mocks

`tests/Makefile` wraps the new SGDK and synth calls; `tests/mocks/` gains a PCM driver mock, PSG noise,
`waitSubTick` and the new `synth_*` functions. New unit test files: `test_midi_arp`, `test_midi_ch3`,
`test_midi_dac`, `test_midi_dac_marks`, `test_synth`; `tests/system/test_e2e.c` gains end-to-end cases. They
go with their pieces. Besides `make test`, the plugin has its own test that runs the built ROM in BlastEm
and reads the chip's registers and the VDP; that is where the BlastEm numbers on this page come from.

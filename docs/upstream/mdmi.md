# Mega Drive MIDI Interface: what MDMI Slot changes and why

All of our MDMI changes are in `patches/0003-mdmi-psg-envelopes.patch`, against tag `v1.34`
(`6cfe921`). It grew from one feature (PSG envelopes per program) to 69 files, about 10,100 lines
added and 700 removed. About half of that is tests and the ROM status screen. `tools/fetch_deps.sh`
applies it to a clean clone, and `tools/build_plugin.sh` builds the ROM in the author's own SGDK image
(`ghcr.io/rhargreaves/docker-sgdk:v2.00-mw-bs`, pinned by digest) with `make release`, `BUILD=v1.34p`.
The same `out/rom.bin` goes into the plugin's emulator and, through the plugin's EXPORT button, onto
an SD card for a console.

The rule we kept to (D2): change the ROM only where the plugin's goal needs it, and keep MDMI's
behaviour wherever we could. Every change is marked in the code with a comment starting
`MDMI plugin fork` and a stage number. That is how to find them in the tree.

**Hardware: nothing here has run on a console.** The owner's setup (Genesis MK-1631, Mega EverDrive
X3 without USB, a Teensy on the controller port) is the subject of stages 25 and 26 of our plan, which
are not done. Each piece below says what we know only from BlastEm and from the SGDK sources. MDMI's
author has tested v1.34 on hardware, and we have not tested any of this.

How the patch splits, at a glance:

| # | Piece | Kind | Upstream? |
|---|---|---|---|
| [M1](#m1-the-note-stack-keeps-the-held-keys) | Note stack keeps the held keys | bug fix | as is, patch ready |
| [M2](#m2-psg-fm-and-0x27-survive-a-z80-driver-switch) | PSG, FM and `0x27` survive a Z80 driver switch | bug fix | PSG part as is (patch), FM part reshape |
| [M3](#m3-pitch-is-clamped-once-at-the-voices-keys) | Pitch clamped once at the voice's keys | bug fix | report; a smaller fix fits v1.34 |
| [M4](#m4-small-fixes-log-numbers-sysex-length-sram-notice) | Log numbers, SysEx length, SRAM notice | small fixes | as is (log part has a patch) |
| [M5](#m5-psg-envelopes-stored-per-program-sysex-0a-01) | PSG envelopes per program, SysEx `0A 01` | feature (issue #52) | reshape lightly |
| [M6](#m6-psg-noise-type-and-rate-by-cc) | PSG noise type and rate by CC | feature | reshape |
| [M7](#m7-channel-3-by-operators-and-lfo-reset) | Channel 3 by operators, LFO reset | feature, changes behaviour | feature branch |
| [M8](#m8-csm-on-channel-3) | CSM on channel 3 | feature | feature branch |
| [M9](#m9-arpeggio-rows-sysex-0a-0203) | Arpeggio rows, SysEx `0A 02/03` | feature | idea |
| [M10](#m10-mono-cc-105) | MONO, CC 105 | feature | idea |
| [M11](#m11-psg-envelope-release-and-speed) | PSG envelope release and speed (CC 9) | feature, changes behaviour | idea |
| [M12](#m12-portamento-voice-forgets-its-glide-target) | Portamento voice forgets its glide target | bug fix | in M1's patch |
| [M13](#m13-dac-four-voices-on-pcm4) | DAC: four voices on PCM4, loops, one-shot, volume | feature, changes driver | ours; driver races go to SGDK |
| [M14](#m14-the-rom-status-screen) | The ROM status screen | feature | ours (screenshots on request) |
| [M15](#m15-tables-the-plugin-patches-in-the-image) | Tables the plugin patches in the built image | plumbing | ours |
| [M16](#m16-tests-and-mocks) | Tests and mocks | tests | go with their pieces |

---

## M1. The note stack keeps the held keys

**What.** `src/note_priority.c` gets `note_priority_peek`. `midi_note_off` in `src/midi.c` reads the
top of the stack with it instead of popping it, and no longer pushes it back for portamento.
`all_notes_off` also empties the channel's stack.

```diff
-    u8 nextMostRecentPitch = note_priority_pop(&midiChannel->notePriority);
+    // Read the top without taking it, so the stack keeps exactly the held keys. A pop here lost
+    // the sounding note whenever a key that was not sounding was raised.
+    u8 nextMostRecentPitch = note_priority_peek(&midiChannel->notePriority);
@@
                 if (midiChannel->portamento) {
-                    note_priority_push(&midiChannel->notePriority, nextMostRecentPitch);
                     devChan->glideTargetPitch = nextMostRecentPitch;
@@ static void all_notes_off(u8 ch)
+    note_priority_init(&midiChannels[ch].notePriority);
```

**Why.** On a channel that plays alone (one FM voice, or a PSG channel), v1.34 removes the raised key
and then *pops* the next one. When the raised key was not the sounding one, that pop throws away the
key that is still sounding and held. An example, without portamento:

1. Hold C, then D. The stack is `C D`, and D sounds.
2. Release C. C is removed and D is popped, so the stack is empty. D still sounds and is still held.
3. Press E, then release it. The stack is empty again, so the channel goes silent although D is held.

With the fix, step 3 goes back to D. With portamento the same loss shows in a legato chain. Press each
note before releasing the previous one, five times. From the third note on, the note *strikes* instead
of gliding, because the stack no longer knows a held key. The owner heard this as an incomplete
timbre on PORTA lines (stage 22b, D57). The panic part: after All Notes Off, v1.34 kept the old keys
in the stack, and a later release could start one of them again (stage 35).

**How.** Peek leaves the stack exactly equal to the keys held. The push for portamento existed only
to undo the pop.

**Compatibility.** No API, SysEx or CC change. Behaviour changes only in the cases above, where v1.34
went silent or struck. Not checked on hardware, but it is 68000 logic with no timing in it.

**Upstream?** As is. **Patch:** `patches/mdmi-1-note-stack-keeps-held-keys.patch`. It also carries M12
and five unit tests from our fork, unchanged:
`test_midi_portamento_legato_chain_glides_on_every_note`,
`test_midi_portamento_raising_a_held_key_below_keeps_the_glide`,
`test_midi_note_stack_keeps_a_held_note_after_another_raised`,
`test_midi_portamento_keeps_a_held_note_after_another_raised`,
`test_midi_note_stack_without_portamento_as_before`. In our fork they pass in `make test`. The
cut-down patch was only apply-checked (see the [README](README.md)).

## M2. PSG, FM and `0x27` survive a Z80 driver switch

**What.** Turning the DAC on or off (CC 78) loads another Z80 driver. SGDK's `Z80_loadDriver` resets
the PSG (`PSG_reset`: tone 0 and silence on every channel, noise 0) and the YM2612 (`YM2612_reset`,
and in BlastEm the Z80 reset line). MDMI's shadows still hold the old values, and MDMI only writes a
register when its value changes. So after the switch:

- a PSG note that keeps sounding plays tone 0 (a very low buzz) and stays silent until its envelope
  changes level, and the noise has another mode;
- FM notes that are held go silent until the next note (we found this in v0.10.0 of the plugin and
  could reproduce it on clean v1.34 code, D35);
- register `0x27` reads 0, so channel 3 leaves special mode while MDMI still believes it is in it.

Our fork fixes all three:

- `midi_psg_chip_reset()` in `src/midi_psg.c` sets the PSG shadow to what the chip now holds and
  writes every sounding note's tone and level again (and the noise mode, in our fork). It is called
  at the end of `enable_dac`.
- `synth_restore_chip()` in `src/synth.c` writes the whole FM shadow back (all registers of
  channels 1–6, the LFO). It takes the Z80 bus once for all ~190 writes (about 5 ms with PCM4 holding
  its last value) instead of once per write (about 10–14 ms). Then `enable_dac` keys again the
  channels that hold a note (FM 1, 2, 4, 5; channel 3 unless in special mode; channel 6 is the DAC's)
  (stage 35, D80).
- Every write of `0x27` goes through one shadow (`write_ch3_mode_reg`), which `synth_enable_dac`
  writes again after each driver load.
- `synth_direct_write_ym2612`, the raw register SysEx `08`/`09`, now also stores D2R (`0x70`–`0x7E`) in
  the shadow. CCs reach only 0–15 there, and the plugin writes 16–31 raw, so the restore would otherwise
  put the old SR back.

The stand-alone patch has only the PSG part, written for v1.34:

```c
// Loading a Z80 driver resets the PSG (SGDK's PSG_reset): tone 0 and silence on every channel.
// The shadow now says the same, and a sounding note is written again, so it keeps its pitch and
// level instead of playing tone 0 or staying silent until its envelope changes.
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

**Why it matters musically.** A DAW track often turns the DAC on at the drums' entry. Every held pad
then cuts out, and a held PSG lead drops to a buzz. Before the fix, the plugin worked around it by
sending every FM voice again after each switch. That cost wire time, and it would cost far more on a
console link at 480 bytes per second (D12). The fix belongs in the ROM.

**Measured how.** `reg_test` `test_dac_psg` (a PSG note keeps its tone and level through the switch)
and `test_dac_held` (held FM notes sound again after it), both reading the chip's registers through
the emulator.

**Compatibility.** No new messages. A re-keyed FM note starts its attack from silence, because the
chip was reset and the old sound cannot go on. Channel 3 in special mode does not come back (its
operator pitches are not in the shadow), as before. **Hardware:** the reset is SGDK's own code, so the
console should behave as BlastEm does. The 5 ms bus hold during the FM restore is an estimate checked
only in BlastEm (hardware-specialist notes, stages 35–40). Not checked on a console.

**Upstream?** The PSG part as is: **patch** `patches/mdmi-2-psg-survives-driver-switch.patch`, with one
new unit test, `test_midi_psg_note_sounds_on_after_dac_switch` (written for this cut, not run). The
FM part needs reshaping. In our tree it is tangled with channel 3's operator keys (M7) and CSM (M8),
and a v1.34 version would be `synth_restore_chip` plus re-keying, without those.

## M3. Pitch is clamped once at the voice's keys

**What.** `effectivePitchCents` in `src/midi.c` adds bend, Fine Tune (and in our fork the arpeggio
step, M9) in cents as an `s32`. It then clamps the sum once, to the keys the voice can play: FM
11–106, PSG tone 45–127, noise on tone 3 0–79 (`key_range`, `midi_psg_key_range`). The key the
player pressed decides whether the voice sounds at all. A key outside the range is refused, whatever
bend would move it to (stage 62).

**Why.** In v1.34, `pc_shift` adds cents in a `u16`. Keys 0–1 bent down wrap below zero and become
keys 141–142. So a PSG tone on key 1 with bend down played the highest tone, and a bent FM note
outside 11–106 went silent at Note On but jumped when bent while sounding. Examples from the stage
notes: PSG key 44 with bend up sounded near 46, FM key 10 with bend up sounded near 12.

**Compatibility.** Keys inside the range sound as before. Keys outside the range now behave the same
way however they are bent.

**Upstream?** The bug report is worth more than our patch. Our fix sits on top of the arpeggio and
the noise ranges. For v1.34, clamping the bend result in `pc_bend`/`pc_shift` (signed, then held
within 0–127) would remove the wrap. **Test:** `reg_test` `test_pitch_edges` (`--edges`), plus two ROM unit
tests in `test_midi_psg.c` (key 1 bent down stays silent; noise on tone 3 holds key 79 bent up).

## M4. Small fixes: log numbers, SysEx length, SRAM notice

- **Program numbers in logs are 1-based**, as on the screen and in every DAW: "Prg %d: FM preset
  stored / cleared / dumped" now prints `program + 1`. **Patch:**
  `patches/mdmi-3-log-program-numbers.patch`. The unit tests check the format string, not the value,
  so they are unaffected.
- **Store Program (`0A`) checks its length per type.** In v1.34 the SysEx table fixes `0A`'s length
  at `6 + 4 × 11`, which only fits FM. Our fork sets the table entry to variable length. `store_program`
  then checks the header, then the length the type needs (FM exact, PSG and arpeggio rows their own
  rules) and logs `Invalid length` otherwise. This is needed by M5 and M9.
- **"No SRAM" is info, not a warning.** On an EverDrive X3 and in our emulator, no SRAM is the normal
  case, and the warning filled the ROM's on-screen log (stage 24).

## M5. PSG envelopes stored per program, SysEx `0A 01`

**What.** MDMI already reserves type `01` of Store Program for PSG in `midi.h`, but v1.34 does not
implement it (the author's issue #52). Our fork implements it:

```
F0 00 22 77 0A 01 <program> <hi lo> <hi lo> ... F7
```

Each EEF byte is sent as two nibbles, up to 124 steps (`MAX_STORED_ENVELOPE_STEPS`, the ROM's
limit). The envelope is stored in one of 128 program slots in RAM. Program Change on a PSG channel
selects the slot from the next note on, in the same way Program Change picks an FM user preset.

**Why.** In v1.34 there are two built-in envelopes. SysEx `06` loads one user envelope that replaces
the envelope on all four PSG channels at once. A song usually wants different sounds on its PSG lead
and on the noise, and the owner wanted every PSG channel to work like an FM channel with presets (D2,
D28).

**How.** `midi_psg_store_envelope` writes the slot. The tail is filled with `EEF_END`, so a shorter
envelope stored over a longer one ends inside its slot. At start and after a reset the slots are filled
from `ENVELOPES`, so the built-in envelopes keep their program numbers. **A sounding note plays a copy.**
At Note On the slot's envelope is copied into a buffer per PSG channel (4 × 125 bytes). Our reviewer
found that without the copy, storing another envelope under the same program changed a note in
mid-sound, or cut it. Envelopes from `ENVELOPES` and from `06` are not copied, as in v1.34.

**Cost.** About 16.6 KB of RAM for the 128 slots, which leaves about 14 KB of heap (D28). On a console
link at 480 bytes per second, one envelope costs up to about 256 bytes, roughly half a second (D12).

**Compatibility.** `06` keeps working as before. A ROM that never receives `0A 01` behaves as v1.34.
`06` and `0A 01` are independent, and a program's slot wins once something is stored there. Not
checked on hardware: it is RAM and SysEx parsing only, no timing (D2).

**Upstream?** It closes issue #52, so we think it is the most natural feature to offer. It needs light
reshaping: 16.6 KB of RAM may be more than the author wants to give, and fewer slots, or slots
allocated on demand, would be a reasonable change. **Test:** `test_midi_sysex.c` (stores, invalid
lengths), `test_midi_psg.c`; `reg_test` `test_envelopes`.

## M6. PSG noise type and rate by CC

**What.** On MIDI channel 10 only: CC 12 sets the noise type (0–63 periodic, 64–127 white) and CC 13
the rate (`value × 5 / 128`: N/512, N/1024, N/2048, from tone 3, KIT). The mode is written as one byte,
`E0 | mode`, and never followed by a data byte. It is written at every Note On of channel 10 (an even
hit, since a write resets the noise generator), at a mode change, and after a driver load (D45).

- **From tone 3:** a note `k` writes the tone of key `k + 48` into PSG channel 3. Periodic noise loops
  over 16 bits on Sega's PSG, so it sounds four octaves (48 keys) below that tone, which puts it on key
  `k`. While this mode runs, channel 3's own notes write nothing. That rule lives in one place,
  `midi_psg.c`.
- **KIT** (the owner's idea): a General MIDI drum layout per octave (C kick, C# rim, D snare, D# clap,
  E snare, F low tom, F# closed hat, G tom, G# pedal hat, A tom, A# open hat, B tom). Each drum is a
  type and a tone-3 value made for keys 36–47. An octave up halves the value, an octave down doubles it.
  Bend, fine tune and the envelope's pitch shift do not apply.

**Why.** v1.34 has no way to choose the noise mode from MIDI. The noise is the drum voice of every
PSG song, and with these CCs a DAW clip can switch between hats and snares.

**Why one byte only.** BlastEm and SMS Power's documentation disagree about a data byte that follows
a noise latch byte, but agree on a single latch byte (D45). **Hardware:** not checked.

**Compatibility.** CC 12 and 13 are General Purpose / Effect Control 2 in the MIDI standard. MDMI does
not use them. Only MIDI 10 listens.

**Upstream?** Reshape. Noise type and rate by CC are useful. The CC numbers are our choice, and the
author may want others (and maybe on any PSG noise channel). KIT is our taste. **Test:**
`test_midi_psg.c` (noise tests), `reg_test` `test_noise`.

## M7. Channel 3 by operators, and LFO reset

**What** (stage 21, D51):

- **CC 81 "Ch3 Notes"**, on any channel: `value × 3 / 128` gives 0 OPS, 1 ONE NOTE, 2 CSM (M8).
- In **OPS**, each operator of channel 3 has its own Note On and Off. MIDI 11–13 play operators 1–3,
  and MIDI 3 plays operator 4. In v1.34, a note on MIDI 3 keys all four.
- **CC 102 Semi, 103 Fine, 104 Fixed**, on an operator's own channel: the operator's pitch is
  note + Semi + Fine, held within 11–106. Fixed puts it on C4.
- **CC 82 LFO Reset:** off, or MIDI channel 1–6. Each new FM attack on that channel writes `0x22`
  without the LFO and then `0x22` from the shadow. The YM2612 has one LFO, so this restarts vibrato
  for every channel.
- `synth.c` keeps a shadow of channel 3's key bits and writes `0x28` as `mask << 4 | 2` in one write.
  CC 80, CC 81, a driver switch and All Notes Off release channel 3 (`ch3_keys_reset`).

**Why.** In v1.34, channel 3's special mode gives four frequencies but one key. Per-operator notes make
it a four-voice instrument for sound effects and chords of sine tones. LFO reset makes vibrato start the
same way on every note.

**Timing.** No extra wait for the LFO reset. SGDK's write already waits out the chip's busy time
(about 25 µs), and BlastEm needs one timer tick (18.8 µs) to clear the LFO step
(`docs/research/ch3-csm.md` in our repository). **Hardware:** on a console the vibrato's start may vary
by one LFO step out of 128, and AM jumps on every channel with AM. Not checked.

**Compatibility.** **This changes v1.34's behaviour:** in OPS, MIDI 3 no longer keys all four
operators. The closest to the old behaviour is ONE NOTE with Fixed. A feature switch would be needed
upstream.

**Upstream?** Feature branch, after hardware checks. **Test:** `test_midi_ch3.c`; `reg_test`
`test_ch3_keys`, `test_lfo_reset`, `test_ch3_on`, `test_ch3_off`.

## M8. CSM on channel 3

**What** (stage 22, D52, D57): Ch3 Notes = 2, with special mode on. Timer A keys channel 3's four
operators at the note's frequency, which gives the "speech-like" CSM formant sound.

- One shadow for `0x27` (`write_ch3_mode_reg`). Bits 7–6 and 0 follow the ROM's mode. Bits 1–3 can be
  set only by a raw SysEx `08` write to `0x27`. Bits 4–5 are not stored.
- Timer A from a table: `NA = 1024 − round(53267 / f)` NTSC (52781 PAL), with cents interpolated between
  notes. Below note 32, NA is 0. In CSM the ROM never writes `0x28` for channel 3.
- **Note Off is a mode change**, `10 → 01`, not a timer stop. In BlastEm, stopping the timer right
  after an overflow left the operators keyed in 7 of 200 tries. Changing the mode left them keyed in 0
  of 200.
- **AR 31 while in CSM.** Timer A keys the operators for one sample, and only AR 31 attacks within it,
  so a lower AR sounds or not depending on note and timer phase. The ROM writes AR 31 to the chip for
  channel 3's operators while CSM is on, and the stored voice keeps its own AR. This is the same trick
  the ROM uses to put volume into TL.
- Pitch changes under a sounding note write only `0x24`/`0x25` and the formants, so the timer keeps its
  phase and legato works.

**Hardware:** all numbers are from BlastEm. CSM is one of the least-emulated corners of the YM2612,
and it needs a console check first (stage 26).

**Upstream?** Feature branch, after hardware checks. **Test:** `test_midi_ch3.c`; `reg_test`
`test_csm`, `test_csm_attack`, `test_csm_portamento`; vowel spectra in `test_vowels` (D86).

## M9. Arpeggio rows, SysEx `0A 02/03`

**What** (stage 20, D50): a row of up to 32 steps, one per frame from Note On, each a shift of
±24 semitones, with an optional loop step:

```
F0 00 22 77 0A 02|03 <program> <loop | 7F> <step + 64> ... F7     (02 FM, 03 PSG; no steps clears)
```

Two tables in RAM (FM and PSG, 128 programs each, about 8.7 KB). A voice copies its program's row at
Note On. `midi_tick` steps the row once per frame, together with portamento, so a voice's pitch is
written at most once per frame (`process_pitch`). The row does not apply to the DAC, to channel 3's
operators in OPS, or to the noise at KIT.

**Why.** Arpeggios are the classic chiptune chord. Doing them in the ROM, not as a stream of notes from
the plugin, means they fit on a 480-byte-per-second console link and travel inside an exported ROM
(D44).

**Upstream?** An idea to offer. The SysEx types extend the author's own Store Program scheme. On PSG an
envelope step and an arpeggio step can both write the tone in one frame. We accepted that, because
changing the order of frame handlers would have touched MDMI's timing. **Test:** `test_midi_arp.c`;
`reg_test` `test_arp`.

## M10. MONO, CC 105

**What** (stage 38, D83): CC 105 ≥ 64 on an FM channel. A note played over the sounding one, on a
channel that plays alone, strikes again: key-off, then key-on on the same voice. Releasing the top key
strikes the one below again. Without MONO, overlapping notes on such a channel slide legato (no new
attack). Porta On wins over MONO.

**Why.** Bass lines with each note's own attack, without leaving gaps between notes.

**Hardware.** The chip needs key-off to last at least one chip sample (18.8 µs). SGDK's busy wait
between the two writes (about 25 µs) gives that (hardware-specialist). Not checked by ear on a console.

**Upstream?** Idea. **Test:** `test_midi_portamento.c` (`test_midi_mono_*`), `reg_test` `test_mono`.

## M11. PSG envelope release and speed

**Release** (stage 22b, D54). In v1.34 a Note Off during an envelope's intro (before the loop) cut the
note, and a loop with no steps after its end played its pass out. Now a loop that has a tail (steps
after the loop end) releases even in the intro: the rest of the intro, the loop once, then the tail.
A loop without a tail stops at once. All Notes Off, All Sound Off and a GM reset silence the PSG at
once, as they do the DAC; otherwise a tail would play on after the DAW's stop button. **This changes how
existing EEF envelopes with loops end.** A loop of a single step sounds the same.

**Speed** (stage 44, D88). CC 9 on MIDI 7–10 sets the envelope speed of that PSG channel: 64 = ×1 (as
before), 0 = ×1/16, 127 = ×4. A frame takes as many steps as whole ones have built up (0 to 4), and a
step that ends the note ends the frame's steps. One table, `src/env_speed.h`, is shared with the
plugin. CC 9 is undefined in the MIDI standard and unused by MDMI. Reset to ×1 in `init_midi_channel`.

**Upstream?** Ideas. The release change would need the author's view, since it changes existing
envelopes. **Test:** `test_midi_psg.c`; `reg_test` `test_envelopes`, `test_env_speed`.

## M12. Portamento voice forgets its glide target

`dev_chan_note_off` and `all_notes_off` clear `glideTargetPitch`. Without that, a voice released in
mid-glide (both legato keys released together) kept its target. In our plugin such a voice can be lent
to a chord on another MIDI channel (static mode, SysEx remap) and later taken back. Its next note then
glided to the old target without a key-on (1 case in 96 in `reg_test --porta`, stage 28, D69). In plain
MDMI the same happens whenever a voice moves between MIDI channels, for example by remap or in dynamic
mode. It is part of `patches/mdmi-1-note-stack-keeps-held-keys.patch`. **Test:** `reg_test`
`test_porta_lend`.

## M13. DAC: four voices on PCM4

This is the largest audio change, and it changes the sound driver, so we list it in detail but do
**not** propose it to MDMI as is. Some of what we found belongs to **SGDK**.

**What** (stage 19, D49 and later):

- DAC Enable loads SGDK 2.00's **PCM4** driver instead of `drv_pcm`. That gives four sample voices
  mixed on the Z80, at one rate of about 16 kHz (`res/samples.res`: every sample is now
  `PCM4 15500`). A new `src/midi_dac.c` picks the voice: the same key takes its own sounding voice,
  then a free one, then the oldest. Velocity sets the voice's volume.
- `PcmSample` gets a flags byte in its padding (byte +9, the record stays 10 bytes): `PCM_LOOP` (repeat
  until Note Off, in whole 256-byte blocks), `PCM_ONE_SHOT` (Note Off does not cut it) and `PCM_MARKS`
  (a 14-byte record with loop start and end, and a release played after Note Off). The ROM writes the
  driver's parameters itself to play the marks (stages 18, 18b, D38, D48).
- CC 10 pans the DAC. **CC 7 on channel 6 scales the velocity of new DAC voices**,
  `velocity × (CC7 + 1) >> 10`. The chip has no DAC volume. The code marks this as "not MDMI canon"
  (D61).
- **Start and stop handshake.** Each start waits until the driver has copied it (`VOICE_WAIT_COPY`).
  A stop is sent as a command to play the null sample, instead of writing the driver's live
  `IWAVADR`/`IWAVLEN` (D68, D99).

**What we found in PCM4 (for SGDK).** We traced all three races by reading the driver's Z80 RAM from
the 68000 side in BlastEm. They are in SGDK's `drv_pcm4`, not in MDMI:

1. `stopChannel` ends with `LD HL,STATUS+1 / RES v,(HL)` for every idle voice on every pass. The 68000
   can take the bus inside that read-modify-write, and a loop bit it set or cleared meanwhile is
   written back as it was. The result: loops that never start, or loops that start again after their
   release (stage 27, D70).
2. `handlePlayCommand` clears a voice's start with `RES v,(COMMAND)` on the byte shared by all four
   voices. A bus grab inside that RMW loses a start the 68000 just set for another voice, so the drum hit
   never plays (stage 58, D99; 1 case in 25 of our sweeps).
3. Between `RES` COMMAND and `SET` STATUS, a voice looks free to the 68000, so a new start can overwrite
   one being copied (24 cases in 25). We close this in the ROM (wait for the copy), not in the driver.

Our ROM patches the loaded driver in Z80 RAM, without rebuilding it (`src/pcm_driver.c`):

```c
// LD HL,STATUS+1 / RES v,(HL)  (21 03 01 CB 86+8v)  ->  LD A,(STATUS+1) / BIT v,(HL)  (3A 03 01 CB 46+8v)
// same 5 bytes and 25 cycles, so the driver's slots keep their timing; the 68000 owns the loop bits.
u8 pcm_driver_keep_loop_bits(void);
// LD HL,COMMAND / BIT|RES v,(HL)  ->  LD HL,COMMAND_V(v): each voice gets its own byte at $0130+v,
// RAM the driver's code jumps over; one operand byte changed, same cycles.
u8 pcm_driver_own_commands(void);
```

The places are found by scanning SGDK's `drv_pcm4` bytes in the ROM (8 of each), so the patch follows
the driver binary as it is. The right fix is in the driver's source. **Hardware:** BUSREQ can land at
the end of any Z80 M-cycle on a console too, so we expect the races there as well. Not checked (stage
26). PCM4 itself has never been tried on the owner's console.

**Also noted:** in BlastEm, SGDK's PCM rates play 2–3% below their names (31460, 21600, 15820, 13235,
10880, 7930 Hz). MDMI's own samples, made for 22050, therefore play about 37 cents flat in the emulator.
Not measured on a console (ROADMAP, stage 25).

**Compatibility.** A different driver means a different sound: one rate of about 16 kHz instead of up
to 32 kHz, so the bandwidth goes down to about 8 kHz, starts are 16–32 ms later, and a loud sum clips.
The owner chose four voices knowing this (D44, D49). MDMI's own samples were converted to PCM4.

**Upstream?** Ours, as a whole. The three driver races are worth reporting to SGDK's author with the
traces in `docs/research/pcm4.md`. The flags byte in `PcmSample` (one-shot, loop) could be offered to
MDMI separately, for `drv_pcm`. **Test:** `test_midi_dac.c`, `test_midi_dac_marks.c`, mocks in
`tests/mocks/mock_pcm_driver.c`; `reg_test` `test_four_voices`, `test_loop_marks`, `test_loop_sweep`
(`--sweep`, `--dac-loop`, `--stop-sweep`, `--stop-inject`), `test_loop_pan`, `test_dac_shown`.

## M14. The ROM status screen

`src/ui.c` (+2,900 lines), `src/ui_tiles.c` (new, 1,360), `src/ui_fm.c`, `src/scheduler.c` (a VInt
hook) and `res/sprite.res` (the algorithm sprites go). v1.34's text screen became a status screen.
Each of the 10 channels gets a row with its sound's name, a hit ribbon with a note flash, a level meter
in dB, the PSG's real wave from the period written to the chip, the operators' envelope curves with a
moving dot, and a log of warnings only. It also shows the bank's name and CRC-16, so the plugin and
the console can show they hold the same bank (D58, D63–D67, D71, D82, D91, D103; spec in
`docs/design/rom-screen.md`).

To keep MIDI timing, the screen has two write paths. `update` writes the tile map and patterns, at
most 64 words per frame, in order of importance, with no queue. A VInt queue of up to 40 words writes
the colours, the scroll and the sprites. The screen was judged by MIDI latency, not by looks: every
`reg_test` timing check had to pass, including "each key-on within 40 ms". Two counters it reads were
added to the voice in `midi.c`: `hits` (+1 per Note On) and `lastPitch`. The MIDI layer knows nothing
about the screen.

**Upstream?** Ours. It is large and tuned to our timing judges. The idea of a status screen may
interest the author, and screenshots are in `docs/img/`. **Hardware:** the frame's cost on a console is
the open question of experiment E4. One VDP write cost 12 times more in BlastEm than our first estimate.
**Test:** `reg_test` `test_screen*`, `test_dot_curve`, reading VDP memory through the BlastEm test hook.

## M15. Tables the plugin patches in the image

The plugin's EXPORT button writes its bank into a copy of the built ROM at addresses taken from
`out/symbol.txt` (`tools/gen_rom_map.py`): FM voices over `M_BANK_0`, `ENVELOPES` pointing at envelopes
placed after the samples, and the sample table. For this the ROM gains `ARP_ROWS` (`src/arp_rows.c`)
and `PROGRAM_NAMES` (`src/program_names.c`) in `.rodata`. A reset copies the rows from the image, so a
GM reset keeps the bank. These tables look constant and empty to the compiler, so the code reads them
through an empty `asm` barrier:

```c
    // The rows are const and look empty to the compiler; the plugin patches them in the image after
    // the build, so their bytes must be read, never folded.
    __asm__("" : "+g"(arpRows));
```

The same mechanism lets the plugin swap DAC samples in the running emulator without a restart (D39).
**Upstream?** Ours, though an "image is patched after the build" convention could serve other MDMI
tools.

## M16. Tests and mocks

`tests/Makefile` wraps the new SGDK and synth calls. `tests/mocks/` gains `mock_pcm_driver`, PSG noise,
`waitSubTick`, and the new `synth_*` functions. New unit test files: `test_midi_arp`, `test_midi_ch3`,
`test_midi_dac`, `test_midi_dac_marks`, `test_synth`. The system tests (`tests/system/test_e2e.c`) gain
end-to-end cases. As of plugin 0.53.0 (2026-11-29), `make test` with the whole patch is green.

From the plugin repository:

```sh
sh tools/test/run_tests.sh rom          # MDMI's make test with patch 0003, in the author's image
sh tools/test/run_tests.sh registers    # reg_test: the built ROM in BlastEm, chip registers and timing
```

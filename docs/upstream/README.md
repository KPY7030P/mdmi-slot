# What MDMI Slot changed in BlastEm and in the Mega Drive MIDI Interface

MDMI Slot is a CLAP/VST3 instrument plugin for Windows. It runs the
[Mega Drive MIDI Interface](https://github.com/rhargreaves/mega-drive-midi-interface) ROM (MDMI, by
Robert Hargreaves) inside an embedded [BlastEm](https://www.retrodev.com/blastem/) (by Mike Pavone),
so a DAW plays the YM2612, the PSG and the DAC. The same ROM file is meant to run on a real console
from an EverDrive. To get there, the project changed both code bases. This folder explains those
changes to the people who maintain them: what changed, why, how it works, what it may break, and
whether we think it belongs upstream.

Nothing here has been sent to either author. The project owner decides whether and when to offer
any of it.

| Document | What it covers |
|---|---|
| [mdmi.md](mdmi.md) | `patches/0003-mdmi-psg-envelopes.patch` against MDMI v1.34, split into 16 pieces |
| [blastem.md](blastem.md) | `patches/0001-mdmi-everdrive-bridge.patch` against the `ulalume/blastem` fork, split into 10 pieces, and how that fork differs from Mike Pavone's BlastEm |
| [patches/](patches/) | Stand-alone patches for six pieces that come apart cleanly (list below) |

A third patch, `patches/0002-clap-wrapper.patch`, changes two files of
[clap-wrapper](https://github.com/free-audio/clap-wrapper) (VST3 parameter and editor view handling).
It touches neither BlastEm nor MDMI and is not covered here.

## Read this first

- **Patch names do not match their targets.** `0001-mdmi-everdrive-bridge.patch` applies to
  **BlastEm**: it adds the emulated EverDrive USB port that MDMI talks through. All MDMI changes are in
  `0003-mdmi-psg-envelopes.patch`. That patch began with PSG envelopes and grew to about 10,000 lines.
- **Nothing has run on a real Mega Drive yet.** Stages 25 ("Console") and 26 ("Hardware check") of
  the project plan are not done, and neither is experiment E4 (this ROM on the owner's console). The
  owner has a Genesis MK-1631 and a Mega EverDrive X3 without USB, and plans a Teensy on the
  controller port (MDMI's `COMM_SERIAL`). Every timing number and every hardware claim below comes
  from BlastEm, from the SGDK and MDMI sources, or from documentation. Each piece says which.
- **Bases.** MDMI changes are against tag `v1.34` (`6cfe921`). The last upstream commit in our
  clone is `6a7da16` (docs only); nothing was fetched while writing this. BlastEm changes are against
  `ulalume/blastem` at `5702187`. That fork carries Mike Pavone's Mercurial history up to `6e255c36d1fa`
  plus its own commits (see [blastem.md](blastem.md#the-fork-we-build-from)).
- **Where the reasons live.** The project's notes are in Russian: `docs/DECISIONS.md` (D-numbers),
  `docs/ROADMAP.md` and `docs/archive/roadmap-done.md` (stages, experiments E1–E8). Each piece below
  gives the D-number or stage, so the full reasoning can be traced. You do not need to read them to
  follow these documents.

## Pieces in order of use to upstream

What we think is worth offering, best first. "As is" means the patch could be a pull request today.
"Reshape" means the idea is right but the code would need a different form upstream. "Ours" means it
only makes sense inside this plugin.

| # | Project | Piece | Verdict | Patch |
|---|---|---|---|---|
| 1 | MDMI | [Note stack loses held keys](mdmi.md#m1-the-note-stack-keeps-the-held-keys) | As is (bug fix) | `mdmi-1-note-stack-keeps-held-keys.patch` |
| 2 | MDMI | [PSG and FM state lost on a DAC switch](mdmi.md#m2-psg-fm-and-0x27-survive-a-z80-driver-switch) | PSG part as is, FM part reshape | `mdmi-2-psg-survives-driver-switch.patch` (PSG only) |
| 3 | MDMI | [Pitch wraps at the keyboard's edges](mdmi.md#m3-pitch-is-clamped-once-at-the-voices-keys) | Report the bug; the fix depends on later pieces | – |
| 4 | BlastEm | [libretro build fixes](blastem.md#b1-libretro-build-fixes) | As is | `blastem-1-libretro-build-fixes.patch` |
| 5 | MDMI | [PSG envelopes per program, SysEx `0A 01`](mdmi.md#m5-psg-envelopes-stored-per-program-sysex-0a-01) (issue #52) | Reshape lightly | – |
| 6 | SGDK, via MDMI | [PCM4 driver races](mdmi.md#m13-dac-four-voices-on-pcm4) | Report to SGDK | – |
| 7 | BlastEm | [Mega EverDrive USB serial](blastem.md#b3-mega-everdrive-usb-serial-port) | Reshape (needs a host-side backend) | `blastem-3-med-usb-serial.patch` |
| 8 | MDMI | [Small log and SysEx fixes](mdmi.md#m4-small-fixes-log-numbers-sysex-length-sram-notice) | As is | `mdmi-3-log-program-numbers.patch` |
| 9 | BlastEm | [Free the JIT's memory on unload](blastem.md#b2-give-back-jit-memory-when-the-dll-unloads) (Windows) | Reshape | `blastem-2-win32-free-jit-memory.patch` |
| 10 | MDMI | [PSG noise by CC](mdmi.md#m6-psg-noise-type-and-rate-by-cc) | Reshape (CC numbers are a choice) | – |
| 11 | MDMI | [Channel 3 per operator, LFO reset](mdmi.md#m7-channel-3-by-operators-and-lfo-reset), [CSM](mdmi.md#m8-csm-on-channel-3) | Offer as a feature branch; needs hardware checks | – |
| 12 | BlastEm | [Lowpass integer truncation](blastem.md#b4-each-voice-on-its-own-beside-the-mix) (a finding) | Report | – |
| 13 | MDMI | [Arpeggio rows](mdmi.md#m9-arpeggio-rows-sysex-0a-0203), [MONO](mdmi.md#m10-mono-cc-105), [PSG release and speed](mdmi.md#m11-psg-envelope-release-and-speed) | Offer as ideas | – |
| 14 | both | Everything else (ROM status screen, DAC input, per-voice outputs, test hooks, image patch points) | Ours | – |

## The six stand-alone patches

Each one was cut out of our full patch by hand. It is meant as the starting point of one pull request.

| File | Base | Apply check | Built and tested here? |
|---|---|---|---|
| `mdmi-1-note-stack-keeps-held-keys.patch` | MDMI `v1.34` | `git apply --check` clean on `6cfe921` and `6a7da16` | **No.** The code and its five unit tests are copied from our fork, where they pass in `make test`. The cut-down patch was only apply-checked. |
| `mdmi-2-psg-survives-driver-switch.patch` | MDMI `v1.34` | clean on both | **No.** The unit test was written for this cut (our fork tests the same behaviour through its noise code). |
| `mdmi-3-log-program-numbers.patch` | MDMI `v1.34` | clean on both | No (log strings only; the tests match format strings, not values) |
| `blastem-1-libretro-build-fixes.patch` | `ulalume/blastem` `5702187` | clean | No (it is a subset of what our engine builds with) |
| `blastem-2-win32-free-jit-memory.patch` | same | clean | No (same) |
| `blastem-3-med-usb-serial.patch` | same | clean | No. It is our bridge without the test hooks and the fatal-error path, so on its own it is only a sketch of the PR. |

The three MDMI patches also apply on top of each other, in the order 1, 3, 2. The three BlastEm
patches apply in the order 1, 2, 3. They were not checked against Mike Pavone's Mercurial tip, which
we did not fetch. The fork has not touched the files they change, except for one line of `Makefile`
context (see [blastem.md](blastem.md#the-fork-we-build-from)).

To check a patch yourself, from a clean clone:

```sh
git -C mega-drive-midi-interface checkout v1.34
git -C mega-drive-midi-interface apply --check ../docs/upstream/patches/mdmi-1-note-stack-keeps-held-keys.patch
git -C mega-drive-midi-interface apply ../docs/upstream/patches/mdmi-1-note-stack-keeps-held-keys.patch
# MDMI's own tests, in an image built from MDMI's own Dockerfile (tagged mdmi here):
docker run --privileged --rm -v "$PWD/mega-drive-midi-interface:/app" -w /app mdmi \
  sh -c 'mkdir -p tests/bin && setarch x86_64 -R make test'
```

Two things about the environment, not the code, which MDMI's author may want to know. First,
Debian 11 has left `deb.debian.org`, so `apt-get update` in MDMI's Dockerfile now fails. Our copy
(`tools/docker/rom/Dockerfile`) points apt at `archive.debian.org`. Second, the image's gcc 10 ASan
loops forever on current Docker kernels unless address randomisation is off, hence `setarch -R` and
`--privileged`. With both fixes, unmodified `v1.34` built in that image is byte-identical to the
released ROM (SHA-256 `cd4dc4f0…cfce`, experiment E2, D28).

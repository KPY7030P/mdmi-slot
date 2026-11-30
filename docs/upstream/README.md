# What MDMI Slot changed in MDMI and BlastEm

[MDMI Slot](https://github.com/KPY7030P/mdmi-slot) is a free, unofficial CLAP/VST3 instrument for
Windows. It runs the [Mega Drive MIDI Interface](https://github.com/rhargreaves/mega-drive-midi-interface)
ROM (MDMI, by Robert Hargreaves) inside the libretro core of [BlastEm](https://www.retrodev.com/blastem/)
(by Mike Pavone), so a DAW track plays the YM2612, the PSG and the DAC. The plugin can also write the same
ROM, with the user's bank inside, to an SD card for a console. To get there we changed both projects.

These pages are for their authors. They say what we changed, why, what it may break, and what we think
is worth taking:

| Page | For | In short |
|---|---|---|
| [mdmi.md](mdmi.md) | MDMI | two build-environment breakages; three bug fixes (two as ready patches); PSG envelopes per program (issue #52); a table of every change to the MIDI interface; features for information |
| [blastem.md](blastem.md) | BlastEm | the libretro core's Windows link fix, JIT memory on unload and the EverDrive USB port as ready patches; a lowpass finding; plugin hooks for information |
| [patches/](patches/) | both | the six ready patches |

Nothing here has run on a real console yet. Each section says where its numbers come from (BlastEm,
the SGDK and MDMI sources, or documentation).

## The ready patches

Each is a `git format-patch` file: its message says what it fixes, how to see the problem, and what was
tested.

| File | Base | Tested |
|---|---|---|
| `mdmi-1-note-stack-keeps-held-keys.patch` | MDMI `v1.34` | `make release` and `make test` green, five new unit tests |
| `mdmi-2-psg-survives-driver-switch.patch` | MDMI `v1.34` | `make release` and `make test` green, one new unit test |
| `mdmi-3-log-program-numbers.patch` | MDMI `v1.34` | `make release` and `make test` green |
| `blastem-1-libretro-build-fixes.patch` | BlastEm hg `930f80483cee` | `libblastem.dll` links (mingw-w64, x86_64); it does not without |
| `blastem-2-win32-free-jit-memory.patch` | after blastem-1 | `libblastem.dll` links |
| `blastem-3-med-usb-serial.patch` | after blastem-2 | `libblastem.dll` links; a sketch for discussion |

The MDMI patches apply on their own, or together in the order 1, 3, 2 (tested together too). The MDMI
tests ran in `ghcr.io/rhargreaves/docker-sgdk:v2.00-mw-bs` with the two environment fixes described at the
top of [mdmi.md](mdmi.md#0-the-build-environment-two-breakages).

To try one:

```sh
git -C mega-drive-midi-interface checkout v1.34
git -C mega-drive-midi-interface am ../patches/mdmi-1-note-stack-keeps-held-keys.patch

hg -R blastem import ../patches/blastem-1-libretro-build-fixes.patch      # or: patch -p1
```

Everything else is in the plugin's two full patches,
[`0003-mdmi-psg-envelopes.patch`](https://github.com/KPY7030P/mdmi-slot/blob/v1.0.0/patches/0003-mdmi-psg-envelopes.patch)
(MDMI) and
[`0001-mdmi-everdrive-bridge.patch`](https://github.com/KPY7030P/mdmi-slot/blob/v1.0.0/patches/0001-mdmi-everdrive-bridge.patch)
(BlastEm); the pages name the files and functions of each piece. Their names are historical: `0001`
applies to BlastEm, `0003` to MDMI. A third, `0002`, changes [clap-wrapper](https://github.com/free-audio/clap-wrapper)
and is not covered here.

All of it is GPL-3.0, the licence of both projects.

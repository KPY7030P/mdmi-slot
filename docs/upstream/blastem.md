# BlastEm: what MDMI Slot changed, for its author

Hello Mike. MDMI Slot ([github.com/KPY7030P/mdmi-slot](https://github.com/KPY7030P/mdmi-slot)) is a free,
unofficial CLAP/VST3 instrument for Windows. It loads BlastEm's libretro core as `libblastem.dll` and
runs the Mega Drive MIDI Interface ROM in it, so a DAW track plays the YM2612, the PSG and the DAC.
Thank you for BlastEm: its accuracy is the reason the plugin sounds like the console. This page lists
everything we changed in it, so you can see what we did and take what you want.

**What we offer you:**

1. [B1](#b1-the-libretro-core-does-not-link-as-a-windows-dll): two fixes without which the libretro core
   does not link as a Windows DLL. A ready patch.
2. [B2](#b2-the-jit-code-memory-is-not-given-back-on-windows): JIT code memory is not given back when
   the core unloads on Windows. A ready patch, offered as a starting point.
3. [B3](#b3-the-mega-everdrive-usb-serial-port): the Mega EverDrive v2 USB serial registers. A ready
   patch, offered as a sketch for discussion.
4. [A finding about the lowpass filter](#a-finding-integer-truncation-in-lowpass_sample) (a report, no
   patch).

B5–B10 are for information: hooks that only make sense inside our plugin.

**Nothing here has run against a real console**, and none of it changes emulation.

## Where the code is

- **Ready patches** for B1, B2 and B3 are in [patches/](patches/). They are `git format-patch` files
  against your Mercurial tip `930f80483cee` (2026-11-25), cut from a plain copy of that tree, so
  `patch -p1` or `hg import` takes them. They apply in the order 1, 2, 3, and the core links after each
  one. Each message says what it does, how to see the problem and what was tested.
- **Everything else** is in our full patch,
  [`patches/0001-mdmi-everdrive-bridge.patch`](https://github.com/KPY7030P/mdmi-slot/blob/v1.0.0/patches/0001-mdmi-everdrive-bridge.patch)
  in the plugin repository (14 files, about 800 lines). The plugin builds it on a git mirror of your
  repository, [`ulalume/blastem`](https://github.com/ulalume/blastem) at `5702187`, which carries your
  history up to `6e255c36d1fa` plus its owner's tools; we use none of those. In that patch, our names
  start with `mdmi_`.
- The plugin builds only the core, with mingw-w64 in Docker:
  `make OS=Windows CPU=x86_64 libblastem.dll`.

---

# Offered

## B1. The libretro core does not link as a Windows DLL

Two causes, both in library builds only:

```diff
--- a/config.c
+++ b/config.c
 void machine_freeze(tern_node *config, debug_callback callback, void *data, char *format, ...)
 {
-#ifdef ISLIB
+#ifdef IS_LIB
 	return;
```

- The Makefile defines `IS_LIB` for library builds (`LIBCFLAGS=$(CFLAGS) -fpic -DIS_LIB`), but
  `machine_freeze` tests `ISLIB`, so in the core it went on to the freeze dialog, which needs the SDL
  frontend.
- `vdp.c` calls `debug_create_window`, and `32x.c`, `psg.c` and `pico_pcm.c` call `scope_add_channel` and
  `scope_add_sample`, with no `IS_LIB` guard. Neither `debug_ui.c` nor `oscilloscope.c` is in
  `LIBOBJS`. On Linux the shared object links with those symbols undefined and fails only when it is
  loaded; a Windows DLL does not link at all. The patch adds stubs to `libblastem.c` that report "no
  window" and "no channel", which the callers already treat as nothing to do.

The SDL build is unchanged. **Patch:**
[`blastem-1-libretro-build-fixes.patch`](patches/blastem-1-libretro-build-fixes.patch).

## B2. The JIT code memory is not given back on Windows

Unloading the core's DLL does not release the blocks `alloc_code` got from `VirtualAlloc`. A frontend
that loads the core again loses the translator's code buffers each time, about 4 MB per load and
unload. Our plugin restarts the core whenever the ROM image changes, so this added up.

`mem_win.c` now keeps each block `alloc_code` hands out in a growable array, a new `free_all_code()`
releases them, and `retro_deinit` calls it on Windows. If the array cannot grow, the block is returned
anyway and stays allocated, as before.

**Caveat.** This is right only when `retro_deinit` is followed by unloading the DLL, as in our host. A
frontend that calls `retro_deinit` and then `retro_init` again in one process would be left with
translated code that points at freed memory. A complete version would free the code memory with the CPU
contexts that own it and cover `mem.c` (mmap) too. After the change, each restart still leaves about
0.5 MB of small allocations made at load (`alloc_config_system`, the config tree); we did not chase
those. **Patch:** [`blastem-2-win32-free-jit-memory.patch`](patches/blastem-2-win32-free-jit-memory.patch).

## B3. The Mega EverDrive USB serial port

Homebrew that uses the Mega EverDrive's USB serial port reads the status word at `0xA130E4`, polls bit 2
(read ready) and reads bytes from `0xA130E2`. `med_reg_read_w` answered `0x02` (write ready, nothing to
read), so such a ROM runs but never hears anything. MDMI is one: it finds the EverDrive this way at boot.

The patch adds two lock-free single-producer, single-consumer byte queues of 64 KB (`med_usb.c`):

```c
	case 0xE2:
		return med_usb_rx_pop();
	case 0xE4:
		//USB serial status: always ready to write, ready to read when the host has queued bytes
		return 0x02 | (med_usb_rx_ready() ? 0x04 : 0);
```

A read of `0xE2` pops a byte, or returns `0xFF` when the queue is empty; a write to `0xE2` (in
`write_bank_reg_w`) pushes a byte for the host. The host side is two exports, `med_usb_host_write()` and
`med_usb_host_read()`, safe to call from another thread. In our plugin this port carries all MIDI into
the ROM, so the plugin runs MDMI's released code path for a USB EverDrive, with no special build.

**Compatibility.** Only ROMs that BlastEm already maps as MED v2 see a change. Without a host the status
reads as before. With no host reading, outgoing bytes are dropped once the queue is full. The status high
byte stays `0x00`, which MDMI reads as an X7 with an SD card. **Not checked on hardware:** what a real X3
or X7 returns there follows MDMI's `comm_everdrive.c`, not KRIKzz's documentation.

**Why a sketch.** The register side is small and could serve any homebrew that uses this link. The host
side would rather be a real frontend backend (a socket, a pipe, or BlastEm's existing serial I/O) than
library exports. **Patch:** [`blastem-3-med-usb-serial.patch`](patches/blastem-3-med-usb-serial.patch).

## A finding: integer truncation in `lowpass_sample`

Our plugin gives each FM and PSG voice its own output (B4 below), filtered in float the same way as the
mix. Adding the voices up and comparing the sum with BlastEm's own mix, after a DC blocker, they match to
within 16 LSB, and the difference is not in the voices. `lowpass_sample()` in `render_audio.c` keeps its
feedback in integers and rounds down every sample. On the PSG (alpha ≈ 0.087) that leaves a slow offset of
up to 11 LSB, which the float path does not have. Small, but you may want to know.

---

# For information

These are in our full patch only. They serve the plugin; we list them so you know what is there.

### B4. Each voice on its own beside the mix

`ym_output_sample` records each channel's share of the sum it already computes, and the PSG does the same.
`render_audio.c` gains `render_audio_source_voices`, `render_put_voices_sample`, `render_swap_voices` and
`render_collect_voices`: the voices go through the same lowpass and interpolation as the mix, in float, at
the same output positions. `ym_data_write` sets a bit per channel on key-on, and that bit travels with the
voice's frames, because the plugin moves a voice's output to the MIDI channel that keys it. An export,
`mdmi_set_voice_batch(fn)`, hands 10 stereo voices (FM 1–6, PSG 1–4) to the host before each batch is
mixed. Sources that never call `render_audio_source_voices` take the old path. Decaying voices in float
reach denormals, so our host runs the emulation thread with FTZ/DAZ.

### B5. Lowpass cutoff at run time

`mdmi_set_lowpass(cutoff_hz)` calls a new `render_audio_set_lowpass`, which recomputes every source's RC
alpha as `render_audio_initialized` does from the config. The plugin's filter knob uses it without a
restart. Small and harmless; it could be a core option.

### B6. `retro_run` returns after each audio batch

`mdmi_set_audio_slices(1)` makes `render_do_audio_ready` call `system_request_exit` after each 256-byte
batch is handed to `retro_audio_sample_batch`, so `retro_run` returns after a few milliseconds of audio
instead of a whole frame. The plugin fills an audio ring one DAW block at a time and must not overshoot
it by 16.7 ms.

### B7. A track's audio through the DAC

`mdmi_set_dac_input(fn)` installs a callback. When the DAC is enabled and register `0x2A` is written, the
YM2612 adds `fn(n)` to the written value (`n` counts output samples), saturated to 8 bits at the moment
of the write. A DAW track can then sound through the console's DAC: 8-bit steps, the driver's write
moments, the pan and the output filter. A console cannot do this; emulator only.

### B8. A fatal error does not take the host down

In a library build, `fatal_error` calls a hook before `exit(1)` that sets a flag the host can read and
ends the emulation thread (`ExitThread` / `pthread_exit`), so `exit` is never reached. Without it, any
fatal error in the core closes the DAW with every unsaved project. Ending the thread is right only because
our host runs `retro_run` on a thread of its own; a general library would rather return an error to the
frontend. The idea that a core should never `exit()` its host may be worth a thought.

### B9. Inspection and write hooks

Read-only test hooks for a YM2612 register, the PSG's tone and volume, Z80 RAM, VDP memory (VRAM, CRAM,
VSRAM) and 68000 work RAM; writes to Z80 RAM, cartridge bytes (stored byte-swapped, so address `A` is at
`A ^ 1`) and 68000 work RAM. Our tests check the chips, not only the audio: all 768 FM voices of a bank
were compared register by register, the ROM's status screen is checked through VDP memory, and the DAC
driver's races (in SGDK's PCM4 driver, not in BlastEm) were found by reading its Z80 RAM. The cartridge
write lets the plugin swap DAC samples between frames instead of restarting the core; it changes data
only, never code the translator has compiled.

### B10. The rest

`Makefile` adds the bridge object; `render_audio.h` gets `RENDER_MAX_SOURCE_VOICES 6` and voice fields
in `audio_source`; `ym2612.h` gets the key-on bits and the sample counter in `ym2612_context`.

# BlastEm: what MDMI Slot changes and why

MDMI Slot builds BlastEm's libretro core as `libblastem.dll` (mingw-w64, x86_64) and loads it with
`LoadLibrary` from its own audio engine (`src/engine.c`). The engine calls the standard `retro_*`
functions plus a few exports of its own (`mdmi_*`). Every change to BlastEm's sources is in one file,
`patches/0001-mdmi-everdrive-bridge.patch` (799 lines, 14 files). `tools/fetch_deps.sh` applies it to
a clean checkout, and `tools/build_plugin.sh` builds it in Docker:

```sh
make -C third_party/blastem -j16 OS=Windows CPU=x86_64 libblastem.dll
x86_64-w64-mingw32-strip -o build/engine/libblastem.dll third_party/blastem/libblastem.dll
```

The build has no other sed, copy or generated-source steps. CMake only adds BlastEm's directory to the
include path, so the engine can share `libretro.h`. The rest of BlastEm is used unchanged.

None of this has run against a real console. The EverDrive port (B3) copies what MDMI's
`comm_everdrive.c` expects. It was not checked against KRIKzz's hardware or documentation, and the
owner's EverDrive X3 has no USB port.

## The fork we build from

`tools/deps.lock` pins `https://github.com/ulalume/blastem.git` at `5702187` (2026-10-30). That is a
personal git mirror of Mike Pavone's Mercurial repository. Its history holds about 2,960 upstream
commits (Michael/Mike Pavone and contributors such as doragasu and Eric Fry). The fork replays them
with its own `tools/sync-upstream.sh`. The last sync is `04b5ac2 sync: upstream blastem
@6e255c36d1fa` (2026-10-29). On top of that are 31 commits by the fork's author (2026-04 to 2026-10):

- a host-side profiler and frame tools: `kit_prof` (PC-bracket profiler, VRAM/CRAM hash, VRAM dump,
  FPS heads-up display), `kit_script` (frame-scripted input), `ctrl_fifo`, a Unix-socket control channel
  with burst capture;
- `gdb_remote`: optional TCP listen and single-step on the new CPU core;
- environment switches: `BLASTEM_NO_GUI`, `BLASTEM_FREEZE_ACTION`, `BLASTEM_HIDDEN_WINDOW`;
- the Inter font embedded in the Nuklear UI, SDL text input kept off outside text fields, and a
  stdout flush after KDEBUG output;
- CI that builds macOS, Linux and Windows releases, and a dedication of the fork's own changes to
  the public domain (`COPYING.fork`, The Unlicense).

MDMI Slot uses none of these. It builds only the libretro core, and the fork's changes are in the SDL
frontend, the debugger and CI. We picked the fork because it was a git repository with a recent
upstream sync. We keep its archive in `vendor/blastem-5702187.tar.gz` because it is one person's fork
(D7, D42).

The fork never touched the files our patch changes (`libblastem.c`, `render_audio.c/.h`, `psg.c`,
`ym2612.c/.h`, `sega_mapper.c`, `mem.h`, `mem_win.c`, `util.c`), with two exceptions. `Makefile`: the
fork added `kit_prof.o kit_script.o` to `COREOBJS`, so our one-line `Makefile` hunk needs its context
adjusted against Mercurial. `config.c`: the fork changed a different function there. The `ISLIB`
typo fixed in B1 is upstream's (`cc701e8f`, Michael Pavone, 2026-05-11).

## Pieces

Ordered by how useful they are upstream. B1–B3 have stand-alone patches in [patches/](patches/).

### B1. libretro build fixes

**What.** Two fixes, both needed before the libretro core links as a Windows DLL at this commit.

```diff
--- a/config.c
+++ b/config.c
 void machine_freeze(tern_node *config, debug_callback callback, void *data, char *format, ...)
 {
-#ifdef ISLIB
+#ifdef IS_LIB
 	return;
```

```c
/* libblastem.c, appended */
//the debug windows and oscilloscope belong to the SDL frontend
uint8_t debug_create_window(uint8_t debug_type, char *caption, uint32_t width, uint32_t height, window_close_handler close_handler)
{ return 0; }
uint8_t scope_add_channel(oscilloscope *scope, const char *name, uint32_t sample_rate)
{ return 0; }
void scope_add_sample(oscilloscope *scope, uint8_t channel, int16_t value, uint8_t trigger)
{ }
```

**Why.** The Makefile defines `IS_LIB` for library builds (`LIBCFLAGS=$(CFLAGS) -fpic -DIS_LIB`).
`machine_freeze` tests `ISLIB`, so in the core it went on to the freeze dialog code, which needs the
frontend. `vdp.c` calls `debug_create_window`, and `32x.c`, `psg.c` and `pico_pcm.c` call `scope_add_*`
without an `IS_LIB` guard, but neither `debug_ui.c` nor `oscilloscope.c` is in `LIBOBJS`. A shared
object on Linux links with those symbols undefined and fails only when loaded. A Windows DLL does not
link at all.

**How.** The macro name is corrected. The three functions get stubs in `libblastem.c` that report
"no window" and "no channel". The callers already treat those as "nothing to do".

**Compatibility.** Library builds only. The SDL build is unchanged.

**Upstream?** As is. This is the most clearly useful piece here.

**Test.** `make OS=Windows CPU=x86_64 libblastem.dll` links. Our `hosts` test group loads the DLL in
headless CLAP and VST3 hosts (`sh tools/test/run_tests.sh hosts vst3`). Patch:
`patches/blastem-1-libretro-build-fixes.patch`.

### B2. Give back JIT memory when the DLL unloads

**What.** `mem_win.c` remembers every `VirtualAlloc` block that `alloc_code` hands out. A new
`free_all_code()` releases them, and `retro_deinit` calls it on Windows.

```c
void * alloc_code(size_t *size)
{
	*size += PAGE_SIZE - (*size & (PAGE_SIZE - 1));
	void *block = VirtualAlloc(NULL, *size, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
	/* grow code_blocks by doubling; if that fails the block simply stays allocated, as before */
	if (block && code_count < code_storage) {
		code_blocks[code_count++] = block;
	}
	return block;
}
```

**Why.** The plugin restarts the core when the ROM image changes. Users load a project or snapshot
with other DAC samples, and the engine reloads the DLL (stage 12, D36). Unloading the DLL does not
release `VirtualAlloc`'d memory, so each restart leaked the 68000 translator's code buffers, about
4 MB per restart (measured in `reg_test` over 20 restarts). After the change, each restart still
leaves about 0.5 MB of small allocations made at load time (`alloc_config_system`, the config tree).
We did not chase that.

**How.** A growable array of block pointers, freed in `free_all_code`. If the array cannot grow, the
block is still returned and just stays allocated, which was the old behaviour.

**Compatibility.** Windows library builds only (`#ifdef _WIN32` in `retro_deinit`). It is safe only
because in our host `retro_deinit` is always followed by unloading the DLL. A frontend that calls
`retro_deinit` and then `retro_init` in the same process would be left with freed code that the
translator still points at (stage 12 review).

**Upstream?** Reshape. A proper version frees code memory together with the CPU contexts that own it,
and covers `mem.c` (mmap) too. The leak is real for any libretro frontend that reloads the core.

**Test.** `reg_test` (`run_tests.sh registers`) restarts the core in `test_restart` and
`test_samples`. Watch the process's private bytes. Patch:
`patches/blastem-2-win32-free-jit-memory.patch`.

### B3. Mega EverDrive USB serial port

**What.** The emulated MED v2 mapper now answers the USB serial registers that MDMI's
`comm_everdrive.c` polls. Two lock-free byte queues connect them to the host.

```diff
--- a/sega_mapper.c
+++ b/sega_mapper.c
@@ m68k_context * write_bank_reg_w(...)
 	if (gen->mapper_type == MAPPER_SEGA_MED_V2 && (address & 0xF0) < 0xF0) {
+		if ((address & 0xFE) == 0xE2) {
+			mdmi_bridge_tx_push(value);
+		}
 		// ignore writes to other MED extended registers for now
 		return context;
 	}
@@ uint16_t med_reg_read_w(uint32_t address, void *vcontext)
 	switch (address & 0xFE)
 	{
+	case 0xE2:
+		return mdmi_bridge_rx_pop();
 	case 0xE4:
-		//ensure USB serial read returns "not-ready" status
-		return 0x02;
+		//USB serial status: always ready to write, ready to read when the host has queued MIDI
+		return 0x02 | (mdmi_bridge_rx_ready() ? 0x04 : 0);
```

`mdmi_bridge.c` holds two single-producer, single-consumer queues of 64 KB each, built with
`__atomic` loads and stores. The host side is two exports:
`size_t mdmi_midi_write(const uint8_t *data, size_t length)` (host to cartridge, returns the bytes
accepted) and `size_t mdmi_midi_read(uint8_t *data, size_t length)` (cartridge to host).

**Why.** MDMI reads MIDI from whichever port it finds at boot. For an EverDrive it reads the status
word at `0xA130E4`, treats a high byte of `0x00` or `0x40` as present, then polls bit 2 ("read
ready") and reads bytes from `0xA130E2`. Feeding the emulated cartridge through that port lets the
plugin run MDMI's **released** code path. That path is the one a console with a USB EverDrive uses,
so the plugin needs no network, no virtual MIDI cable and no special build of the ROM. Before this
change the port always read "not ready", so MDMI ran but never heard anything.

**How.** Status bit 1 (write ready) is always set. Bit 2 (read ready) is set while the host queue holds
bytes. A read of `0xE2` pops one byte, or returns `0xFF` when the queue is empty. A write to `0xE2`
pushes into the queue the host reads. The queues are lock-free, so the host's audio thread can write
MIDI while the emulation thread runs.

**Compatibility.** Only ROMs that BlastEm already maps as MED v2 (`SEGA SSF` header) see a change.
Without a host feeding the queue, the port now reports "write ready, nothing to read", where before it
reported "write ready" only. Bit 2 stays clear, so nothing else changes. With no host draining the
cartridge-to-host queue, writes are dropped once it is full. The status high byte stays `0x00`, which
MDMI reads as an X7 with an SD card. **Not checked on hardware.** What a real X3 or X7 returns here
is an open question in our plan (ROADMAP, stage 26).

**Upstream?** Reshape. The register emulation is small and generally useful: KRIKzz's USB tools and
any homebrew that uses the EverDrive serial link could talk to BlastEm. The host side, though, would
need to be a real frontend backend (a TCP socket, a named pipe, or BlastEm's existing serial/socket
I/O options) instead of library exports with `mdmi_` in their names. The stand-alone patch keeps our
names and only the queue part. It is a sketch for that discussion, not a finished PR.

**Test.** Every plugin test drives MIDI through this port. Most direct: `reg_test` `test_values` and
`test_every_preset`, which write MIDI and read back the YM2612 registers (experiment E1, D16:
768 voices out of 768 matched). Patch: `patches/blastem-3-med-usb-serial.patch`.

### B4. Each voice on its own beside the mix

**What.** The YM2612 and the PSG can hand over each voice's samples, not just the stereo mix. The
voices go through the same lowpass and interpolation as the mix, in float, at the same output
positions. New in `render_audio.c`: `render_audio_source_voices`, `render_put_voices_sample`,
`render_swap_voices`, `render_collect_voices`. `render_put_stereo_sample` becomes a call to
`render_put_voices_sample` with no voices. `ym_output_sample` records each channel's share of the sum
it already computes:

```c
	for (int i = 0; i < OPN2_NUM_CHANNELS; i++) {
		int16_t left_before = left, right_before = right;
		/* ... the existing per-channel mixing ... */
		voice_left[i] = left - left_before;
		voice_right[i] = right - right_before;
	}
	render_put_voices_sample(context->audio, left, right, voice_left, voice_right, context->mdmi_keyon);
```

`ym_data_write` also sets a bit per channel on key-on (`mdmi_keyon`), and that bit travels with the
voice's frames. `libblastem.c` exports `mdmi_set_voice_batch(fn)`. Just before mixing each batch it
calls `fn(voices, keyon, frames)` with 10 stereo voices (FM 1–6, PSG 1–4) in the mix's units.

**Why.** The plugin gives the DAW one stereo output per MIDI channel, plus Main (stage 17, D46).
Voices are lent to chords on other channels, so a voice's output follows its owner. The owner changes
at the chip's key-on, which is why the key-on bits must line up with the samples.

**How it was measured.** The engine adds the voices up and compares the result with BlastEm's own
mix, after a DC blocker. They match to within 16 LSB. The difference does not come from the voices:
`lowpass_sample()` keeps its feedback in integers and rounds down every sample. That leaves a slow
offset of up to 11 LSB on the PSG (alpha ≈ 0.087), which the float path does not have. This is a
small accuracy finding about BlastEm's lowpass that may interest its author, separate from the
feature.

**Compatibility.** Additive. Sources that never call `render_audio_source_voices` take the old path.
Frontends that never register a batch callback pay for the extra copies only in the YM2612 and PSG
sources. Our host found that decaying voices in float reach denormals, which made `reg_test` run four
times longer, so it runs the emulation thread with FTZ/DAZ. A frontend using this would need the same.

**Upstream?** Ours as an API. Upstream might care about the lowpass truncation, and perhaps about
per-channel output for its oscilloscope or a multi-output libretro core.

**Test.** `reg_test` `test_outputs`, `test_voice_waves`, `test_wave_show`; the engine's
`voice_mix_error` check runs on every block.

### B5. Lowpass cutoff at run time

`mdmi_set_lowpass(double cutoff_hz)` calls a new `render_audio_set_lowpass`, which recomputes every
source's RC alpha the same way `render_audio_initialized` does from the config. The plugin's Filter
knob uses it to change the model's output filter without a restart. **Upstream?** Small and harmless.
It could be a libretro core option if anyone wants one. No hardware question: the filter models the
console's analogue output and is applied the same way BlastEm already applies it.

### B6. `retro_run` returns after each audio batch

`mdmi_set_audio_slices(1)` makes `render_do_audio_ready` call `system_request_exit` after each
256-byte batch is handed to `retro_audio_sample_batch`. So `retro_run` returns after a few
milliseconds of audio instead of a whole video frame. The plugin fills an audio ring a block at a time
and must not overshoot it by a frame (16.7 ms). With slices, each block needs only a small amount of
emulation (D14, stage 13, which fixed the dropouts in Live). **Upstream?** Ours. A libretro
frontend that wanted low latency might ask for something similar, but this is a host scheduling
choice.

### B7. A track's audio through the DAC

`mdmi_set_dac_input(fn)` installs a callback. When the 68000 or Z80 writes register `0x2A` with the
DAC enabled, the YM2612 adds `fn(n)` to the written value, where `n` counts output samples since the
chip started. The sum saturates to the 8-bit range, at the moment of the write:

```c
		case REG_DAC:
			if (context->dac_enable) {
				int16_t dac = ((int16_t)value) - 0x80;
				if (mdmi_dac_input) {
					dac += mdmi_dac_input(context->mdmi_samples);
					dac = dac > 127 ? 127 : dac < -128 ? -128 : dac;
				}
				context->channels[5].output = dac << 6;
			}
```

**Why.** It lets a DAW track sound "through the console's DAC": 8-bit steps, the driver's write
moments, the console's pan and output filter (stage 23, D73). We chose to mix at the write, not to
inject into the Z80's sample buffer (that races the driver) and not to add a fifth PCM4 voice (that
lowers every voice's rate). **Emulator only.** A console cannot do this. **Upstream?** Ours.
**Test.** `reg_test` `test_dac_input`, `--input`.

### B8. A fatal error does not take the host down

In a library build, `fatal_error` calls `mdmi_bridge_fatal()` before `exit(1)`. That sets a flag the
host can read (`mdmi_has_failed()`) and ends the emulation thread (`ExitThread` / `pthread_exit`), so
`exit` is never reached. Without it, any fatal error in the core (a bad ROM, a translator assertion)
closes the DAW with every unsaved project. The host then shows the engine as failed and keeps
running (run_tests' `expect=dead` cases, using `mdmi_test_fatal` and `mdmi_test_freeze`).
**Upstream?** Reshape. Ending the calling thread is right only because our host runs `retro_run` on a
thread of its own. A general library would rather return an error to the frontend (a callback, or a
`longjmp` back to `retro_run`). The idea that a core must not `exit()` its host is the part worth
raising.

### B9. Inspection and write hooks

Read-only test hooks: `mdmi_test_ym_read` (a YM2612 register), `mdmi_test_psg_volume` and
`mdmi_test_psg_tone`, `mdmi_test_z80_read` (Z80 RAM), `mdmi_test_vdp_read` (VRAM, CRAM, VSRAM),
`mdmi_test_ram_read` (68000 work RAM). Writes: `mdmi_test_z80_write` (forces a sound-driver state in a
test, stage 58), `mdmi_cart_differs` and `mdmi_write_cart` (cartridge bytes, which are stored
byte-swapped, so address `A` is at `A ^ 1`), and `mdmi_write_ram` (68000 work RAM).

**Why.** The project's sound tests check the chip, not only the audio. E1 compared all 768 FM voices
register by register (D16). The ROM status screen is tested by reading VDP memory, not pixels (D63).
The DAC fixes were found by reading the PCM4 driver's RAM (D68, D70, D99). The cartridge and RAM writes
swap DAC samples in the running core between frames. A restart took about 0.5 s and silenced every
other channel (D39). Writing into the cartridge changes data only; code the 68000 translator has
already compiled would not see it, and the plugin never writes code there. **Upstream?** Ours. libretro already offers
`retro_get_memory_data` for some of this. The cartridge write is a hot-patch tool for a host that
knows the ROM's symbol table.

### B10. What else is in the patch

- `Makefile`: `mdmi_bridge.o` added to `COREOBJS`.
- `render_audio.h`: `RENDER_MAX_SOURCE_VOICES 6`, and voice fields in `audio_source` (B4).
- `ym2612.h`: `mdmi_keyon` and `mdmi_samples` in `ym2612_context` (B4, B7).
- `libblastem.c`: includes `mem.h` for B2. `render_do_audio_ready` swaps the voice buffers alongside
  the mix's (B4).

## How we test the engine as a whole

From the plugin repository, after `sh tools/build_plugin.sh`:

```sh
sh tools/test/run_tests.sh hosts vst3     # CLAP and VST3 headless hosts: rates, block sizes, offline, 6 instances
sh tools/test/run_tests.sh registers      # reg_test: chip registers, timing, DAC, outputs, the ROM screen
```

The last full run (0.53.0, 2026-11-29) had `rom` and `registers` green.

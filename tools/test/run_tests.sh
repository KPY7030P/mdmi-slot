#!/bin/sh
# Runs the plugin through the headless hosts across rates, block sizes, modes and instance counts,
# then the knob test. Exits with the number of failed checks, so 0 means everything passed.
# Groups: rom hosts vst3 model registers dacloop knobs window. No arguments runs all of them;
# `run_tests.sh window model` runs only those (CLAUDE.md: test what the stage changed).
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
WIN_ROOT="$(cygpath -m "$ROOT")"
OUT="$ROOT/build/test"
WIN_OUT="$(cygpath -m "$OUT")"
mkdir -p "$OUT"
cp "$ROOT/build/cmake/out/CLAP/MDMI Slot.clap" "$ROOT/build/cmake/" && cd "$ROOT/build/cmake" || exit 1
export MDMI_PLUGIN_STATS=1
failures=0
TEST_GROUPS="$*"
want() { [ -z "$TEST_GROUPS" ] && return 0; case " $TEST_GROUPS " in *" $1 "*) return 0;; esac; return 1; }

fail() {
  echo "FAIL: $*"
  failures=$((failures + 1))
}

# Prints the slowest engine boot in ms if it outlasted the first note of a realtime run, otherwise 0.
late_boot_ms() {
  awk -v rate="$2" '
    /^EVENT 9/ && !first { split($4, a, "="); first = a[2] / rate * 1000 }
    /^boot / { t = 0; for (i = 2; i <= 5; i++) { split($i, a, "="); t += a[2] + 0 } if (t > slowest) slowest = t }
    END { print (slowest > first) ? int(slowest) : 0 }' "$1"
}

# expect is "sound" when the engine must keep playing, "dead" when it must fail while the host lives.
run() {
  name="$1"; rate="$2"; block="$3"; mode="$4"; instances="$5"; expect="${6:-sound}"
  echo "=== $name: rate=$rate block=$block $mode instances=$instances expect=$expect"
  log="$OUT/$name.log"
  # Booting can occasionally take over 10 seconds (see the ROADMAP); a realtime run then ends in
  # silence without saying anything about the sound. Say so and measure again; slow boots come in
  # runs of up to three in a row.
  attempt=1
  while :; do
    timeout 60 ./clap_host.exe "MDMI Slot.clap" "$WIN_OUT/$name" "$rate" "$block" "$mode" "$instances" > "$log" 2>&1
    code=$?
    late="$(late_boot_ms "$log" "$rate")"
    [ "$mode" = realtime ] && [ "$late" != 0 ] || break
    echo "SLOW BOOT: ${late} ms, later than the first note, attempt $attempt."
    [ "$attempt" -lt 8 ] || { fail "$name: boot stayed slower than the first note"; return; }
    attempt=$((attempt + 1))
  done
  grep -E "wall=|stats " "$log"
  [ "$code" = 0 ] || { fail "$name: host exit $code"; tail -5 "$log"; }
  grep -q "clean_shutdown=1" "$log" || fail "$name: no clean shutdown"
  if [ "$expect" = dead ]; then
    grep -q "failed=1" "$log" || fail "$name: engine was expected to fail"
    return
  fi
  ! grep -q "failed=1" "$log" || fail "$name: engine failed"
  i=0
  while [ "$i" -lt "$instances" ]; do
    python -I "$WIN_ROOT/tools/test/check_wav.py" "$WIN_OUT/$name.log" "$WIN_OUT/$name-$i.wav" || fail "$name: instance $i audio"
    i=$((i + 1))
  done
}

# The ROM's own tests, with patches/0003 (D28). ASan of the image's gcc loops forever on today's
# kernels unless address randomization is off, and setarch needs --privileged for that.
if want rom; then
echo "=== rom"
log="$OUT/rom_test.log"
MSYS_NO_PATHCONV=1 docker run --privileged --rm -v "$WIN_ROOT/third_party/mdmi:/app" -w /app mdmi-rom-build sh -c 'mkdir -p tests/bin && setarch x86_64 -R make test' > "$log" 2>&1
code=$?
grep -E "^\[  (PASSED|FAILED)" "$log"
[ "$code" = 0 ] || fail "rom: make test exit $code"
fi

if want hosts; then
run offline-48k 48000 128 offline 1
run offline-44k 44100 512 offline 1
run offline-96k 96000 256 offline 1
run realtime-48k-128 48000 128 realtime 1
run realtime-48k-64 48000 64 realtime 1
run realtime-two 48000 128 realtime 2
run offline-four 48000 256 offline 4
run realtime-eight 48000 64 realtime 8
# Live on a 4096 device buffer with 256 blocks calls 16 blocks in a row (D14); six instances, with the journal.
rm -rf "$OUT/journal"; mkdir -p "$OUT/journal"
export MDMI_TEST_BURST=16 MDMI_JOURNAL="$(cygpath -w "$OUT/journal")"; run realtime-burst 44100 256 realtime 6; unset MDMI_TEST_BURST MDMI_JOURNAL
! grep -q "underruns=[1-9]" "$OUT/realtime-burst.log" || fail "realtime-burst: $(grep -o "underruns=[0-9]*" "$OUT/realtime-burst.log" | tr '\n' ' ')"
# The waits of a burst must not make the host itself late: no more than one block (5.8 ms).
awk '/worst_host_late=/ { split($4, a, "="); if (a[2] + 0 > 5.8) bad = 1 } END { exit bad }' "$OUT/realtime-burst.log" || fail "realtime-burst: host late $(grep -o "worst_host_late=[0-9.]*ms" "$OUT/realtime-burst.log")"
[ "$(cat "$OUT"/journal/mdmi-journal-*.csv 2>/dev/null | grep -c "^[0-9]")" -ge 24 ] || fail "realtime-burst: journal has fewer than 4 lines per instance"
export MDMI_TEST_REACTIVATE=1; run reactivate 48000 128 realtime 1; unset MDMI_TEST_REACTIVATE
export MDMI_TEST_CRASH=fatal; run crash-fatal 48000 128 realtime 1 dead
export MDMI_TEST_CRASH=segv; run crash-segv 48000 128 realtime 1 dead
export MDMI_TEST_CRASH=freeze; run crash-freeze 48000 128 realtime 1; unset MDMI_TEST_CRASH
fi

if want vst3; then
echo "=== vst3"
log="$OUT/vst3.log"
timeout 60 ./vst3_host.exe "out/VST3/MDMI Slot.vst3" "$WIN_OUT/vst3" 48000 128 realtime > "$log" 2>&1
code=$?
[ "$code" = 0 ] || { fail "vst3: host exit $code"; tail -5 "$log"; }
label="$(tr -d '\r\n' < "$ROOT/build/label.txt")"
tr -d '\r' < "$log" | grep -qFx "version=$label" || fail "vst3: version is not $label"
grep -q "automatable=387 " "$log" || fail "vst3: expected 387 automatable controls"
grep -q "view=720x528 attached=1" "$log" || fail "vst3: window did not attach"
grep -q "clean_shutdown=1" "$log" || fail "vst3: no clean shutdown"
python -I "$WIN_ROOT/tools/test/check_wav.py" "$WIN_OUT/vst3.log" "$WIN_OUT/vst3-0.wav" || fail "vst3: audio"
# Stage 23 (D74): a sine on the VST3's input bus with DAC Enable on comes out through the DAC.
echo "=== vst3 input"
MDMI_TEST_INPUT=stereo timeout 60 ./vst3_host.exe "out/VST3/MDMI Slot.vst3" "$WIN_OUT/vst3-input" 48000 512 offline > "$OUT/vst3-input.log" 2>&1 || fail "vst3 input: host exit $?"
python -I "$WIN_ROOT/tools/test/check_input.py" "$WIN_OUT/vst3-input-0.wav" || fail "vst3 input: the input bus doesn't reach the DAC"
fi

if want model; then
echo "=== model"
log="$OUT/patch_test.log"
timeout 60 ./patch_test.exe "$WIN_ROOT/tools/test/files" > "$log" 2>&1
code=$?
grep -E "FAIL|PASSED|FAILED" "$log"
[ "$code" = 0 ] || fail "patch_test: exit $code"
fi

if want registers; then
echo "=== registers"
log="$OUT/reg_test.log"
timeout 600 ./reg_test.exe "$WIN_ROOT/tools/test/files" > "$log" 2>&1
code=$?
grep -E "FAIL|PASSED|FAILED" "$log"
[ "$code" = 0 ] || fail "reg_test: exit $code"
# D67 amendment: the screen's limits alone, where the numbers repeat (the full run above only prints them).
log="$OUT/reg_test_screen.log"
timeout 300 ./reg_test.exe "$WIN_ROOT/tools/test/files" --screen > "$log" 2>&1
code=$?
grep -E "one note's frames|FAIL|PASSED|FAILED" "$log"
[ "$code" = 0 ] || fail "reg_test --screen: exit $code"
fi

# Stage 58 (D99): the DAC loop of bars 111-114, one seed per fresh process (inside the run above a seed has
# another history and does not repeat). The notes and the state's samples come from the owner's check set.
# Seed 0 is the grid (the beats' levels); event 2, 7, 16 and moment 1 lost a start on 0.48.0; event 8, 18 and
# moment 6, 10 played on after a stop on 0.49.0 before fix (C).
if want dacloop; then
echo "=== DAC loop seeds"
if python -I "$WIN_ROOT/tools/live_probe_check.py" --notes > "$OUT/dac_loop_notes.log" 2>&1; then
  for seed in "0" "2" "7" "16" "1 moment" "8" "18" "6 moment" "10 moment"; do
    log="$OUT/dac_loop_$(echo "$seed" | tr ' ' '_').log"
    timeout 120 ./reg_test.exe "$WIN_ROOT/tools/test/files" --dac-loop "$WIN_ROOT/build/stage58/notes-110-114.txt" --seed $seed > "$log" 2>&1
    code=$?
    grep -E "verdict" "$log"
    [ "$code" = 0 ] || fail "DAC loop seed $seed: exit $code"
  done
else
  fail "DAC loop: no notes from the check set (python tools/make_live_check.py first)"
fi
fi

if want knobs; then
echo "=== knobs"
log="$OUT/param_test.log"
timeout 600 ./param_test.exe "MDMI Slot.clap" > "$log" 2>&1
code=$?
grep -E "FAIL|PASSED|FAILED" "$log"
[ "$code" = 0 ] || fail "param_test: exit $code"
fi

if want window; then
echo "=== window"
log="$OUT/gui.log"
timeout 240 ./gui_test.exe "MDMI Slot.clap" "$WIN_OUT/gui" > "$log" 2>&1
code=$?
grep -E "FAIL|PASSED|FAILED" "$log"
[ "$code" = 0 ] || fail "gui_test: exit $code"
# Stage 36 (D81): the window's TV looks against the model of docs/design/tv-look.md.
python -I "$WIN_ROOT/tools/test/check_tv.py" "$WIN_OUT/gui" || fail "TV looks"
log="$OUT/gui-crash.log"
export MDMI_TEST_CRASH=segv
timeout 240 ./gui_test.exe "MDMI Slot.clap" "$WIN_OUT/gui" > "$log" 2>&1
code=$?
unset MDMI_TEST_CRASH
grep -E "FAIL|PASSED|FAILED" "$log"
[ "$code" = 0 ] || fail "gui_test with a dead engine: exit $code"
fi

if [ "$failures" = 0 ]; then
  echo "ALL PASSED"
else
  echo "$failures CHECKS FAILED"
fi
exit "$failures"

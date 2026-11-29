"""MDMI in Bitwig Studio through the owner's bitwig-probe: notes in, the 11 outputs recorded, the sound judged.

    python tools/bitwig_check.py notes            write build/bitwig-check/tests.json (no Bitwig)
    python tools/bitwig_check.py run              play it with probe.py, then judge (Bitwig must be free)
    python tools/bitwig_check.py judge [DIR]      judge recorded WAVs again (default build/bitwig-probe)
    python tools/bitwig_check.py automation       MDMI Automation: lines drawn in the arrangement play
    python tools/bitwig_check.py two              MDMI Two: two instances do not hear each other
    python tools/bitwig_check.py run vst3         the same plan on MDMI Test VST3 (the VST3 build)
    python tools/bitwig_check.py dacloop          the ROM's drums on K6 under an arrangement loop (MDMI Test)
    python tools/bitwig_check.py dacin            MDMI DAC In: a track's sine through "DAC In Ch 6"

Shared Bitwig (bitwig-probe README): touched only through probe.py, one run at a time, exit 3 means wait.
No Docker build or test while it runs (D100).

The plan works with notes only (parameters by time are not in bitwig-probe yet), on the plugin's default sound.
MIDI channel N plays chip channel N. Each test names the bars it owns; the judge reads every output's WAV.
"""
import glob, json, math, os, struct, subprocess, sys, time

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBE = r'D:\ALL\MUSIC\TECH\MYPLUGINS\bitwig-probe\probe.py'
CFG = os.path.join(REPO, 'bitwig-probe.json')
OUT = os.path.join(REPO, 'build', 'bitwig-check')
TOOL_OUT = os.path.join(REPO, 'build', 'bitwig-probe')
NOTES = os.path.join(OUT, 'tests.json')
BB = 4
OUTPUTS = ['Main'] + ['Ch%d' % c for c in range(1, 11)]
FM, PSG, NOISE = range(1, 7), range(7, 10), 10
SOUND_DB, SILENCE_DB = -60, -80       # first guesses, set from the first run's numbers
WAIT_STEP, WAIT_MAX = 120, 3600


def note(bar, beat, key, dur, ch, vel=100):
    return dict(bar=bar, beat_in_bar=beat, key=key, duration_beats=dur, velocity=vel, channel=ch)


def plan():
    """(name, what, bars, notes, judge kwargs). Bars do not overlap: each test owns its bars."""
    t = []
    # 1. Routing: bar k plays chip channel k for three beats. Output Ch k sounds there only; Main everywhere.
    t.append(('routing', 'канал k звучит только в такте k и только на своём выходе', (1, 10),
              [note(k, 1, 69 if k != NOISE else 60, 3, k) for k in range(1, 11)], {}))
    # 2. All six FM and three PSG at once, two bars held: every output sounds the whole time.
    t.append(('all-at-once', 'девять каналов сразу держат ноту два такта', (12, 13),
              [note(12, 1, 57 + c, 8, c) for c in range(1, 10)], {}))
    # 3. Pitch: PSG 1 steps up a scale by beats; the square's fundamental is checked against the key.
    keys = [45, 48, 52, 57, 60, 64, 69, 72, 76, 81, 84, 88]
    t.append(('psg-pitch', 'PSG1: высота каждой ноты по частоте', (15, 17),
              [note(15 + i // 4, 1 + i % 4, k, 0.75, 7) for i, k in enumerate(keys)], {'keys': keys, 'ch': 7}))
    t.append(('fm-pitch', 'FM1: те же ноты, высота по частоте (для справки)', (19, 21),
              [note(19 + i // 4, 1 + i % 4, k, 0.75, 1) for i, k in enumerate(keys)], {'keys': keys, 'ch': 1}))
    # 4. Timing: sixteenths on PSG 1 for two bars; onsets on the grid, no drift, no hole.
    # FM 1, not PSG: a PSG note holds on after a short note-off (see ROADMAP), so its starts do not show.
    # Eighths of 1/8 beat: FM falls ~20 dB before the next attack, which marks the start.
    t.append(('timing', 'FM1 восьмыми: начала нот на сетке, без дрожи и дыр', (23, 24),
              [note(23 + i // 8, 1 + (i % 8) / 2, 72, 0.125, 1) for i in range(16)], {'ch': 1, 'step': 0.5}))
    # 5. Velocity: FM 1 and PSG 1, 127 / 90 / 60 / 30: each quieter than the one before.
    vels = [127, 90, 60, 30]
    t.append(('velocity', 'громкость по силе нажатия убывает', (26, 27),
              [note(26, 1 + i, 60, 0.75, 1, v) for i, v in enumerate(vels)]
              + [note(27, 1 + i, 60, 0.75, 7, v) for i, v in enumerate(vels)], {'vels': vels}))
    # 6. Long hold: one FM 1 note four bars, PSG 2 the same; no dropout anywhere.
    t.append(('hold', 'нота держится четыре такта без провалов', (29, 32),
              [note(29, 1, 60, 16, 1), note(29, 1, 64, 16, 8)], {}))
    # 7. Note-off: short notes then silence: the sound ends (FM release allowed one beat).
    t.append(('release', 'после отпускания звук кончается', (34, 35),
              [note(34, 1, 60, 0.5, c) for c in (1, 7, 10)], {}))
    # 8. DAC on and off under held notes (stage 35): FM 1 and FM 2 hold four bars, DAC Enable goes on at 38
    # and off at 40. The held notes strike again by themselves and sound on; a beat after a switch is free.
    t.append(('dac-toggle', 'DAC вкл/выкл под держащимися нотами: ноты звучат дальше', (37, 40),
              [note(37, 1, 60, 16, 1), note(37, 1, 67, 16, 2),
               dict(bar=38, beat_in_bar=1, name='DAC Enable', value=1.0),
               dict(bar=40, beat_in_bar=1, name='DAC Enable', value=0.0)], {'switch': [38, 40]}))
    # 9. Pitch bend on PSG 1 (range 2): beat 1 plain, 2 bent up a whole tone, 3 plain, 4 down a whole tone.
    # Bend goes live (+-30 ms), so the judge measures the middle of each beat.
    t.append(('bend', 'PSG1 изгиб: +2 и -2 полутона и обратно', (42, 42),
              [note(42, 1, 69, 3.9, 7), dict(bar=42, beat_in_bar=1.9, channel=7, bend=8191),
               dict(bar=42, beat_in_bar=2.9, channel=7, bend=0), dict(bar=42, beat_in_bar=3.9, channel=7, bend=-8192),
               dict(bar=42, beat_in_bar=4.95, channel=7, bend=0)], {'cents': [0, 200, 0, -200], 'ch': 7}))
    # 10. Bend at the bottom of PSG (stage 62): key 46 bent down a semitone sounds as key 45 on beat 1.
    t.append(('bend-edge', 'PSG1: нота 46 с изгибом вниз звучит как 45', (44, 44),
              [note(44, 1, 45, 0.75, 7), dict(bar=44, beat_in_bar=1.85, channel=7, bend=-4096),
               note(44, 2, 46, 0.75, 7), dict(bar=44, beat_in_bar=2.95, channel=7, bend=0)], {'ch': 7}))
    # 11. How long a PSG note sounds on after its note-off, by note length (for reference, not judged):
    # the first run showed PSG and noise holding up to ~0.4 beat past a short note-off, FM not.
    lens = [0.25, 0.5, 1.0, 2.0]
    t.append(('psg-hold', 'PSG1 и шум: сколько звук держится после отпускания (для справки)', (46, 49),
              [note(46 + i, 1, 69, d, 7) for i, d in enumerate(lens)]
              + [note(46 + i, 1, 60, d, 10) for i, d in enumerate(lens)]
              + [note(46 + i, 1, 69, d, 1) for i, d in enumerate(lens)], {'lens': lens}))
    # 12. MONO on FM 1 (stage 38): C held, E over it on beat 2. One voice: E takes over with its own attack,
    # and once E is let go C sounds again. Mono CH1 goes on before bar 51 and off after it.
    t.append(('mono', 'MONO на К1: новая нота перебивает, после отпускания снова прежняя', (51, 51),
              [dict(bar=50, beat_in_bar=4, name='Mono CH1', value=1.0),
               note(51, 1, 60, 4, 1), note(51, 2, 64, 1, 1),
               dict(bar=52, beat_in_bar=4, name='Mono CH1', value=0.0)], {'keys': [60, 64, 60, 60]}))
    return t


def write_notes():
    os.makedirs(OUT, exist_ok=True)
    every = [n for _, _, _, ns, _ in plan() for n in ns]
    params = [n for n in every if 'name' in n]
    notes = [n for n in every if 'name' not in n]
    with open(NOTES, 'w', encoding='utf-8') as f:
        json.dump({'notes': notes, 'params': params}, f, ensure_ascii=False, indent=1)
    last = max(b[1] for _, _, b, _, _ in plan())
    print('%s: %d notes, bars 1-%d' % (NOTES, len(notes), last))
    return last


def read_wav(path):
    """Mono float array and rate; reads PCM 16/24/32 and float 32/64 (Bitwig records float)."""
    with open(path, 'rb') as f:
        data = f.read()
    pos, fmt, raw = 12, None, None
    while pos + 8 <= len(data):
        cid, size = data[pos:pos + 4], struct.unpack('<I', data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + size]
        if cid == b'fmt ':
            fmt = struct.unpack('<HHIIHH', body[:16])
            if fmt[0] == 0xFFFE:
                fmt = (struct.unpack('<H', body[24:26])[0],) + fmt[1:]
        elif cid == b'data':
            raw = body
        pos += 8 + size + (size & 1)
    tag, chans, rate, _, _, bits = fmt
    if tag == 3:
        a = np.frombuffer(raw, '<f4' if bits == 32 else '<f8').astype(np.float64)
    elif bits == 24:
        b = np.frombuffer(raw[:len(raw) // 3 * 3], np.uint8).reshape(-1, 3)
        a = (b[:, 0].astype(np.int32) | b[:, 1].astype(np.int32) << 8 | b[:, 2].astype(np.int32) << 16)
        a = np.where(a >= 1 << 23, a - (1 << 24), a) / float(1 << 23)
    else:
        a = np.frombuffer(raw, '<i%d' % (bits // 8)).astype(np.float64) / float(1 << (bits - 1))
    a = a[:len(a) // chans * chans].reshape(-1, chans)
    return a.mean(axis=1), rate


def db(x):
    r = math.sqrt(float(np.mean(x * x))) if len(x) else 0.0
    return 20 * math.log10(r) if r > 1e-10 else -200.0


class Rec:
    def __init__(self, d):
        meta = json.load(open(os.path.join(d, 'audio.json'), encoding='utf-8'))
        self.tempo = meta.get('tempo', 120.0)
        self.wav, self.start = {}, {}
        tracks = meta.get('tracks', meta)
        for o in OUTPUTS:
            path = os.path.join(d, 'audio_REC_%s.wav' % o)
            if not os.path.exists(path):
                continue
            x, rate = read_wav(path)
            self.rate = rate
            self.wav[o] = x
            tr = tracks.get('REC ' + o) or tracks.get('REC_' + o) or {} if isinstance(tracks, dict) else {}
            self.start[o] = tr.get('start_beat', meta.get('start_beat', 0.0))
            self.tempo = tr.get('tempo', self.tempo)

    def spb(self):
        return self.rate * 60.0 / self.tempo

    def seg(self, o, b0, b1):
        """Samples between song beats b0 and b1 (0 = bar 1 beat 1)."""
        s = self.spb()
        i0 = int(round((b0 - self.start[o]) * s))
        i1 = int(round((b1 - self.start[o]) * s))
        x = self.wav[o]
        return x[max(i0, 0):max(min(i1, len(x)), 0)]


def beat(bar, b=1.0):
    return (bar - 1) * BB + (b - 1)


def f0(x, rate, lo=40, hi=4000):
    """Fundamental by autocorrelation (good for the PSG square)."""
    x = x - x.mean()
    n = 1 << int(math.ceil(math.log2(2 * len(x))))
    F = np.fft.rfft(x * np.hanning(len(x)), n)
    ac = np.fft.irfft(F * np.conj(F))[:len(x)]
    a, b = int(rate / hi), int(rate / lo)
    if b >= len(ac) or ac[0] <= 0:
        return 0.0
    w = ac[a:b]
    top = float(w.max())
    k = a + int(np.argmax(w))      # the shortest lag near the top: longer ones are octaves below
    for i in range(1, len(w) - 1):
        if w[i] >= 0.9 * top and w[i] >= w[i - 1] and w[i] >= w[i + 1]:
            k = a + i
            break
    if 0 < k < len(ac) - 1:
        y0, y1, y2 = ac[k - 1], ac[k], ac[k + 1]
        d = y0 - 2 * y1 + y2
        k = k + (0.5 * (y0 - y2) / d if d else 0)
    return rate / k


def hz(key):
    return 440.0 * 2 ** ((key - 69) / 12.0)


PSG_CLOCK = 3579545 / 32.0     # NTSC: tone = clock / (32 * N); the ROM truncates N (measured 2026-11-29)


def psg_hz(key):
    """What the chip can play nearest the key: high notes land off pitch on real hardware."""
    return PSG_CLOCK / math.floor(PSG_CLOCK / hz(key))


def judge(d):
    r = Rec(d)
    lines, fails = [], 0
    missing = [o for o in OUTPUTS if o not in r.wav]
    if missing:
        lines.append('нет записи выходов: ' + ' '.join(missing))
        fails += 1

    def out(name, ok, msg):
        nonlocal fails
        fails += 0 if ok else 1
        lines.append('%-12s %s  %s' % (name, 'OK  ' if ok else 'FAIL', msg))

    for name, what, bars, notes, kw in plan():
      try:
            b0, b1 = beat(bars[0]), beat(bars[1] + 1)
            if name == 'routing':
                bad = []
                for k in range(1, 11):
                    on0, on1 = beat(k) + 0.1, beat(k) + 2.9
                    for o in OUTPUTS:
                        if o not in r.wav:
                            continue
                        v = db(r.seg(o, on0, on1))
                        want = o == 'Main' or o == 'Ch%d' % k
                        if want and v < SOUND_DB:
                            bad.append('такт %d %s тихо %.0f' % (k, o, v))
                        if not want and v > SILENCE_DB:
                            bad.append('такт %d %s слышно %.0f' % (k, o, v))
                out(name, not bad, what if not bad else '; '.join(bad[:8]))
            elif name == 'all-at-once':
                bad = []
                for c in range(1, 10):
                    o = 'Ch%d' % c
                    if o in r.wav:
                        for q in range(8):
                            v = db(r.seg(o, b0 + q + 0.1, b0 + q + 0.9))
                            if v < SOUND_DB:
                                bad.append('%s доля %d %.0f' % (o, q + 1, v))
                out(name, not bad, what if not bad else '; '.join(bad[:8]))
            elif name in ('psg-pitch', 'fm-pitch'):
                o, errs = 'Ch%d' % kw['ch'], []
                if o in r.wav:
                    for i, k in enumerate(kw['keys']):
                        s = beat(bars[0] + i // 4, 1 + i % 4)
                        f = f0(r.seg(o, s + 0.15, s + 0.65), r.rate)
                        ref = psg_hz(k) if name == 'psg-pitch' else hz(k)
                        c = 1200 * math.log2(f / ref) if f > 0 else 9999
                        errs.append((k, c))
                worst = max((abs(c) for _, c in errs), default=9999)
                ok = worst < 15 if name == 'psg-pitch' else True
                out(name, ok, '%s; хуже всего %.0f цент (%s)' % (what, worst,
                    ' '.join('%d:%+.0f' % (k, c) for k, c in errs)))
            elif name == 'timing':
                o = 'Ch%d' % kw['ch']
                x = r.wav.get(o)
                if x is None:
                    continue
                on = []
                n = int(round((bars[1] - bars[0] + 1) * BB / kw['step']))
                ms = r.rate // 1000
                for i in range(n):
                    t = beat(bars[0]) + i * kw['step']
                    seg = r.seg(o, t - 0.1, t + 0.1)
                    lv = np.array([db(seg[j:j + ms]) for j in range(0, len(seg) - ms, ms)])
                    if not len(lv):
                        on.append(None)
                        continue
                    floor = np.median(lv[:20])
                    hit = np.nonzero(lv > max(floor + 10, lv.max() - 6))[0]
                    on.append(hit[0] - 0.1 * 60000 / r.tempo if len(hit) else None)
                got = [v for v in on if v is not None]
                holes = on.count(None)
                jit = (max(got) - min(got)) if got else 0
                mean = sum(got) / len(got) if got else 0
                out(name, holes == 0 and jit <= 5.0,   # 1 ms steps; 3 ms measured in the first run
                    '%s; дыр %d, сдвиг %.2f мс, разброс %.2f мс'
                    % (what, holes, mean, jit))
            elif name == 'velocity':
                bad, info = [], []
                for row, c in ((0, 1), (1, 7)):
                    o = 'Ch%d' % c
                    if o not in r.wav:
                        continue
                    vs = [db(r.seg(o, beat(bars[0] + row, 1 + i) + 0.1, beat(bars[0] + row, 1 + i) + 0.6))
                          for i in range(4)]
                    info.append('%s %s' % (o, ' '.join('%.0f' % v for v in vs)))
                    if any(vs[i + 1] >= vs[i] - 1 for i in range(3)):
                        bad.append(o)
                out(name, not bad, '%s; дБ: %s' % (what, ', '.join(info)))
            elif name == 'hold':
                bad = []
                for o in ('Ch1', 'Ch8'):
                    if o not in r.wav:
                        continue
                    for q in range(1, 64):   # quarter beats, the attack left out
                        v = db(r.seg(o, b0 + q * 0.25, b0 + q * 0.25 + 0.25))
                        if v < SOUND_DB:
                            bad.append('%s %.2f доли %.0f' % (o, q * 0.25, v))
                out(name, not bad, what if not bad else '; '.join(bad[:8]))
            elif name == 'release':
                bad = []
                for c in (1, 7, 10):
                    o = 'Ch%d' % c
                    if o not in r.wav:
                        continue
                    v_on = db(r.seg(o, b0 + 0.05, b0 + 0.45))
                    v_off = db(r.seg(o, b0 + 2, b1))
                    if v_on < SOUND_DB or v_off > SILENCE_DB:
                        bad.append('%s нота %.0f, после %.0f' % (o, v_on, v_off))
                out(name, not bad, what if not bad else '; '.join(bad))
            elif name == 'dac-toggle':
                bad = []
                sw = [beat(b) for b in kw['switch']]
                for o in ('Ch1', 'Ch2'):
                    if o not in r.wav:
                        continue
                    for q in range(1, 16):
                        w0 = b0 + q
                        if any(0 <= w0 - x < 1 for x in sw):
                            continue
                        v = db(r.seg(o, w0 + 0.1, w0 + 0.9))
                        if v < SOUND_DB:
                            bad.append('%s доля %d %.0f' % (o, q + 1, v))
                out(name, not bad, what if not bad else '; '.join(bad[:8]))
            elif name in ('bend', 'bend-edge'):
                o = 'Ch%d' % kw['ch']
                if o not in r.wav:
                    continue
                if name == 'bend':
                    got = []
                    for i, want in enumerate(kw['cents']):
                        s0 = b0 + i
                        f = f0(r.seg(o, s0 + 0.3, s0 + 0.75), r.rate)
                        got.append(1200 * math.log2(f / hz(69)) - want if f > 0 else 9999)
                    worst = max(abs(c) for c in got)
                    out(name, worst < 25, '%s; ошибка, цент: %s' % (what, ' '.join('%+.0f' % c for c in got)))
                else:
                    fa = f0(r.seg(o, b0 + 0.15, b0 + 0.65), r.rate)
                    fb = f0(r.seg(o, b0 + 1.15, b0 + 1.65), r.rate)
                    c = 1200 * math.log2(fb / fa) if fa > 0 and fb > 0 else 9999
                    out(name, abs(c) < 25, '%s; разница %.0f цент (%.1f и %.1f Гц)' % (what, c, fa, fb))
            elif name == 'psg-hold':
                info = []
                ms = r.rate // 1000
                for o in ('Ch7', 'Ch10', 'Ch1'):
                    if o not in r.wav:
                        continue
                    row = []
                    for i, d in enumerate(kw['lens']):
                        s0 = beat(bars[0] + i)
                        seg = r.seg(o, s0, s0 + 4)
                        lv = np.array([db(seg[j:j + ms]) for j in range(0, len(seg) - ms, ms)])
                        off = int(d * 60000 / r.tempo)
                        ref = np.median(lv[max(off - 30, 5):off]) if off > 10 else lv[5]
                        low = np.nonzero(lv[off:] < ref - 3)[0]
                        row.append('%g:%s' % (d, '%d мс' % low[0] if len(low) else '-'))
                    info.append('%s %s' % (o, ' '.join(row)))
                out(name, True, '%s; спад на 3 дБ после note-off: %s' % (what, ', '.join(info)))
            elif name == 'mono':
                got = []
                for i, k in enumerate(kw['keys']):
                    f = f0(r.seg('Ch1', b0 + i + 0.2, b0 + i + 0.8), r.rate)
                    got.append(1200 * math.log2(f / hz(k)) if f > 0 else 9999)
                others = max(db(r.seg('Ch%d' % c, b0, b0 + 4)) for c in range(2, 7) if 'Ch%d' % c in r.wav)
                ok = max(abs(c) for c in got) < 30 and others < SILENCE_DB
                out(name, ok, '%s; ошибка высоты по долям, цент: %s; соседние FM %.0f дБ'
                    % (what, ' '.join('%+.0f' % c for c in got), others))
      except (ValueError, ZeroDivisionError, IndexError) as e:   # bars not recorded in this run
        out(name, False, 'нет данных (%s)' % e)
    lines.append('итог: %s' % ('ВСЁ OK' if not fails else 'ошибок %d' % fails))
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'summary.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    return fails


# --- Projects of their own (built by the bitwig-probe session): drawn automation and two instances ---

def wav_of(d, track):
    """Mono samples, rate and start beat of one recorded track ('REC A Ch1' -> audio_REC_A_Ch1.wav)."""
    meta = json.load(open(os.path.join(d, 'audio.json'), encoding='utf-8'))
    x, rate = read_wav(os.path.join(d, 'audio_%s.wav' % track.replace(' ', '_').replace('/', '_')))
    tr = meta.get('tracks', {}).get(track, {})
    return x, rate, tr.get('start_beat', 0.0), tr.get('tempo', meta.get('tempo', 120.0))


def seg_of(w, b0, b1):
    x, rate, start, tempo = w
    s = rate * 60.0 / tempo
    return x[max(int((b0 - start) * s), 0):max(int((b1 - start) * s), 0)]


def side_config(name, set_rel, extra):
    """A config next to the main one for another test project in bitwig-probe/sets."""
    c = json.load(open(CFG, encoding='utf-8'))
    c['set'] = os.path.join(os.path.dirname(os.path.abspath(PROBE)), 'sets', set_rel)
    c['copy_name'], c['out_dir'] = 'MDMI %s Auto' % name, os.path.join(REPO, 'build', 'bitwig-probe-' + name.lower())
    c.update(extra)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name.lower() + '.json')
    json.dump(c, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return path, c['out_dir']


def probe_run(cfg, bars, notes, params=(), extra=()):
    path = os.path.join(OUT, os.path.basename(cfg)[:-5] + '-notes.json')
    json.dump({'notes': notes, 'params': list(params)}, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    waited = 0
    while True:
        p = subprocess.run([sys.executable, PROBE, 'run', '--config', cfg, '--bars', bars, '--notes', path] + list(extra))
        if p.returncode != 3 or waited >= WAIT_MAX:
            return p.returncode
        time.sleep(WAIT_STEP)
        waited += WAIT_STEP


def automation():
    """MDMI Automation: lines drawn in the arrangement (bitwig-probe session, by mouse). DAC Enable Off, On at
    3.1, Off at 5.1 (steps); Ch1 Volume 0 up to 7.1, rising to 127 at 9.1, 127 after. Notes go to the NOTES
    track: a launcher clip on MDMI's own track would switch its arrangement automation off.
    FM 2 holds bars 1-6: D80, the ROM presses it again after each DAC switch. FM 6 holds bars 1-6: silent from
    the DAC on and not pressed again after it (D80). FM 1 strikes every beat of bars 6-10 to show the volume."""
    cfg, d = side_config('Automation', 'MDMI Automation/MDMI Automation.bwproject', {'play_track': 'NOTES'})
    notes = [note(1, 1, 64, 24, 2), note(1, 1, 67, 24, 6)]
    notes += [note(b, q, 60, 0.5, 1) for b in range(6, 11) for q in (1, 2, 3, 4)]
    code = probe_run(cfg, '1-10', notes)
    if code != 0:
        print('probe.py вышел с кодом %d' % code)
        return 2
    c1, c2, c6 = wav_of(d, 'REC Ch1'), wav_of(d, 'REC Ch2'), wav_of(d, 'REC Ch6')
    lines, fails = [], 0

    def bars_db(w, b0, b1):
        return [db(seg_of(w, beat(b) + 0.25, beat(b) + 3.75)) for b in range(b0, b1 + 1)]

    lv2, lv6 = bars_db(c2, 1, 6), bars_db(c6, 1, 6)
    ok = lv6[0] > SOUND_DB and lv6[1] > SOUND_DB and lv6[2] < SILENCE_DB and lv6[3] < SILENCE_DB
    ok = ok and min(lv2) > SOUND_DB
    fails += not ok
    lines.append('auto-dac     %s  линия DAC Enable на 3.1 и 5.1: К6 FM звучит в 1-2, молчит в 3-4 (D80: '
                 'после DAC не нажимается); К2 звучит все шесть тактов (ROM нажимает заново); дБ К6 %s, К2 %s'
                 % ('OK  ' if ok else 'FAIL', ' '.join('%.0f' % v for v in lv6), ' '.join('%.0f' % v for v in lv2)))
    peaks = []
    for b in range(6, 11):
        hits = [seg_of(c1, beat(b, q), beat(b, q) + 0.25) for q in (1, 2, 3, 4)]
        peaks.append([20 * math.log10(max(float(np.abs(h).max()), 1e-10)) if len(h) else -200 for h in hits])
    flat = [v for row in peaks[1:3] for v in row]
    rising = all(flat[k + 1] >= flat[k] - 0.5 for k in range(len(flat) - 1)) and flat[-1] > flat[0] + 12
    ok = rising and max(peaks[0]) < SILENCE_DB and min(peaks[3] + peaks[4]) > max(flat) - 1.5
    fails += not ok
    lines.append('auto-volume  %s  линия Ch1 Volume: удары К1 молчат в 6, растут в 7-8, громко в 9-10; '
                 'пик дБ %s' % ('OK  ' if ok else 'FAIL', ' | '.join(' '.join('%.0f' % v for v in r) for r in peaks)))
    print(chr(10).join(lines))
    return 1 if fails else 0


def two():
    """MDMI Two: two instances play at once and each records only its own notes (embedded BlastEm each)."""
    cfg, d = side_config('Two', 'MDMI Two/MDMI Two.bwproject',
                         {'play_track': 'MDMI A', 'audio_tracks': ['REC A', 'REC B', 'REC A Ch1', 'REC B Ch1']})
    notes = ([dict(note(1, 1, 60, 8, 1), track='MDMI A'), dict(note(2, 1, 67, 4, 1), track='MDMI B')]
             + [dict(note(4, 1 + i, 72 + i, 0.75, 7), track='MDMI A') for i in range(4)])
    code = probe_run(cfg, '1-4', notes)
    if code != 0:
        print('probe.py вышел с кодом %d' % code)
        return 2
    a, b = wav_of(d, 'REC A Ch1'), wav_of(d, 'REC B Ch1')
    ma, mb = wav_of(d, 'REC A'), wav_of(d, 'REC B')
    lines, fails = [], 0
    fa = [f0(seg_of(a, beat(k) + 0.3, beat(k) + 0.9), a[1]) for k in (1, 2)]
    fb = f0(seg_of(b, beat(2) + 0.3, beat(2) + 0.9), b[1])
    quiet_b1 = db(seg_of(mb, beat(1) + 0.1, beat(1) + 3.9))
    quiet_b4 = db(seg_of(mb, beat(4) + 0.1, beat(4) + 3.9))
    loud_a4 = db(seg_of(ma, beat(4) + 0.1, beat(4) + 3.9))
    cents = [1200 * math.log2(f / hz(k)) if f > 0 else 9999 for f, k in ((fa[0], 60), (fa[1], 60), (fb, 67))]
    ok = max(abs(c) for c in cents) < 30 and quiet_b1 < SILENCE_DB and quiet_b4 < SILENCE_DB and loud_a4 > SOUND_DB
    fails += not ok
    lines.append('two          %s  два экземпляра: A держит 60, B играет 67 со 2-го такта, A один в 4-м; '
                 'высота, цент %s; B молчит в 1 и 4: %.0f %.0f дБ; A в 4: %.0f дБ'
                 % ('OK  ' if ok else 'FAIL', ' '.join('%+.0f' % c for c in cents), quiet_b1, quiet_b4, loud_a4))
    print(chr(10).join(lines))
    return 1 if fails else 0


LOOP_PASSES = 8


def dacloop():
    """The ROM's kit on K6 under an arrangement loop, as bars 111-114 of the Live set (stages 51, 58; D97, D98):
    closed hat (41) in eighths, kick (35) on 1 and 3, snare (37) on 2 and 4, crash (48) over the loop's third bar.
    DAC Enable goes on at 1.1, the kit plays bars 2-5, the loop 2-5 returns LOOP_PASSES times. Each pass must
    sound as the first (level per 16th within 3 dB, no 16th lost), and a bar after the last pass is silent."""
    cfg, d = side_config('DAC Loop', 'MDMI Test/MDMI Test.bwproject', {})
    kit = [(41, 1 + i * 0.5, 0.4) for i in range(8)] + [(35, 1, 1.5), (37, 2, 1.5), (35, 3, 1.5), (37, 4, 1.5)]
    notes = [note(b, q, k, dur, 6) for b in range(2, 6) for k, q, dur in kit]
    notes.append(note(4, 1, 48, 4, 6))
    params = [dict(bar=1, beat_in_bar=1, name='DAC Enable', value=1.0)]
    code = probe_run(cfg, '1-6', notes, params, ['--loop', '2-5', '--passes', str(LOOP_PASSES), '--tail-beats', '4'])
    if code != 0:
        print('probe.py вышел с кодом %d' % code)
        return 2
    w = wav_of(d, 'REC Ch6')

    def sixteenths(p):
        b0 = beat(2) + 16 * p
        return [db(seg_of(w, b0 + i * 0.25, b0 + (i + 1) * 0.25)) for i in range(64)]

    first = sixteenths(0)
    worst, lost = 0.0, 0
    # probe.py plays LOOP_PASSES passes in all, then the tail beats from the loop's start again.
    for p in range(1, LOOP_PASSES):
        cur = sixteenths(p)
        lost += sum(1 for a, c in zip(first, cur) if a > SOUND_DB + 20 and c < SOUND_DB)
        worst = max(worst, max(abs(a - c) for a, c in zip(first, cur) if a > SOUND_DB + 20))
    end = beat(2) + 16 * LOOP_PASSES + 4
    tail = db(seg_of(w, end + 1, end + 2))
    ok = lost == 0 and worst < 3 and tail < SILENCE_DB and max(first) > SOUND_DB + 20
    print('dac-loop     %s  барабаны DAC под лупом, %d возвратов: каждый проход как первый (хуже всего %.1f дБ '
          'на шестнадцатую, пропало %d); после стопа тишина: %.0f дБ'
          % ('OK  ' if ok else 'FAIL', LOOP_PASSES, worst, lost, tail))
    return 0 if ok else 1


def dacin():
    """MDMI DAC In (bitwig-probe session): track SRC plays a steady sine into "DAC In Ch 6". DAC Enable on at
    1.1; the input sounds on Ch 6 and Main once the DAC is on (~0.3 s), at the source's pitch, and not before."""
    cfg, d = side_config('DAC In', 'MDMI DAC In/MDMI DAC In.bwproject', {'audio_tracks': ['REC Main', 'REC Ch6']})
    params = [dict(bar=2, beat_in_bar=1, name='DAC Enable', value=1.0)]
    code = probe_run(cfg, '1-4', [], params)
    if code != 0:
        print('probe.py вышел с кодом %d' % code)
        return 2
    c6, m = wav_of(d, 'REC Ch6'), wav_of(d, 'REC Main')
    before = db(seg_of(c6, beat(1) + 0.25, beat(1) + 3.75))
    on6, onm = db(seg_of(c6, beat(3), beat(4, 4))), db(seg_of(m, beat(3), beat(4, 4)))
    f = f0(seg_of(c6, beat(3), beat(3) + 1), c6[1])
    cents = 1200 * math.log2(f / 440.0) if f > 0 else 9999
    ok = before < SILENCE_DB and on6 > SOUND_DB and onm > SOUND_DB and abs(cents) < 30
    print('dac-in       %s  вход DAC In Ch 6: тишина до DAC Enable (%.0f дБ), потом звучит на Ch 6 (%.0f дБ) и '
          'Main (%.0f дБ); высота 440 Гц, %+.0f цент' % ('OK  ' if ok else 'FAIL', before, on6, onm, cents))
    return 0 if ok else 1


def run(name=None):
    cfg, out = CFG, TOOL_OUT
    if name == 'vst3':
        cfg, out = side_config('Test VST3', 'MDMI Test VST3/MDMI Test VST3.bwproject', {})
    last = write_notes()
    waited = 0
    while True:
        p = subprocess.run([sys.executable, PROBE, 'run', '--config', cfg, '--bars', '1-%d' % last,
                            '--notes', NOTES])
        if p.returncode != 3 or waited >= WAIT_MAX:
            break
        time.sleep(WAIT_STEP)
        waited += WAIT_STEP
    if p.returncode != 0:
        print('probe.py вышел с кодом %d' % p.returncode)
        return 2
    return 1 if judge(out) else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'notes'
    if cmd == 'notes':
        write_notes()
    elif cmd == 'run':
        sys.exit(run(sys.argv[2] if len(sys.argv) > 2 else None))
    elif cmd == 'dacloop':
        sys.exit(dacloop())
    elif cmd == 'dacin':
        sys.exit(dacin())
    elif cmd == 'automation':
        sys.exit(automation())
    elif cmd == 'two':
        sys.exit(two())
    elif cmd == 'judge':
        sys.exit(1 if judge(sys.argv[2] if len(sys.argv) > 2 else TOOL_OUT) else 0)

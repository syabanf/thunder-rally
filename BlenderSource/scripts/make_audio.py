"""Synthesise every sound in the game with numpy: engine loops, effects and two original music loops."""
import numpy as np, os, wave
SR = 44100
OUT = '/Users/syabanf/Documents/works/3d-cart/ThunderRally/Assets/Audio'
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(5)


def save(name, x, peak=.89):
    x = np.atleast_2d(x)
    x = x / np.abs(x).max() * peak
    with wave.open(f'{OUT}/{name}.wav', 'wb') as w:
        w.setnchannels(x.shape[0]); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x.T * 32767).astype('<i2').tobytes())


def t(d): return np.arange(int(SR * d)) / SR


def band(x, lo, hi, soft=.35):
    """Circular FFT band-pass, so filtered loops stay seamless."""
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR) + 1e-6
    return np.fft.irfft(X / (1 + (lo / f) ** (2 / soft)) / (1 + (f / hi) ** (2 / soft)), len(x))


def noise(d): return rng.standard_normal(int(SR * d))
def env(x, a, r): u = np.arange(len(x)) / SR; return x * np.minimum(u / a, 1) * np.exp(-u / r)


def engine(name, fire, cyl, rough, bright):
    """One loop of an engine firing at `fire` Hz; the game shifts its pitch with rpm."""
    d = 2.0
    u = t(d)
    cyc = fire / cyl
    out = np.zeros(len(u))
    amps = 1 + rough * rng.uniform(-1, 1, cyl)
    for h in range(1, 60):
        f = cyc * h
        k = (1 if h % cyl == 0 else .32 * rough + (.5 if h % (cyl // 2) == 0 else 0)) * amps[h % cyl]
        out += k * np.sin(2 * np.pi * round(f * d) / d * u + rng.uniform(0, 6.28)) / (1 + (f / bright) ** 1.5) / h ** .25
    gate = .55 + .45 * np.abs(np.sin(np.pi * round(fire * d) / d * u))
    out = np.tanh(1.8 * out / out.std() * .6) + .22 * band(noise(d), 200, 2600) * gate
    save(name, band(out, 45, 5200))


engine('engine_v8', 88, 8, .55, 420)
engine('engine_exotic', 150, 10, .22, 1100)
u = t(2)
save('skid', band(noise(2), 700, 2600) * (1 + .35 * np.sin(2 * np.pi * 23 * u)) + .5 * band(np.sign(np.sin(2 * np.pi * 870 * u + 3 * np.sin(2 * np.pi * 11 * u))), 800, 3000))
save('nitro', band(noise(2), 120, 4200) + .9 * band(noise(2), 60, 260) * 3)
save('wind', band(noise(3), 90, 700))
save('crowd', sum(band(noise(4), f, f * 1.7) * (1 + .4 * np.sin(2 * np.pi * k / 4 * t(4) + p)) for f, k, p in ((300, 1, 0), (600, 2, 1), (1100, 3, 2), (1900, 5, 4))))
x = noise(.9); save('impact', env(band(x, 40, 900), .001, .12) * 3 + env(band(x, 1500, 6500), .001, .06) + env(np.sin(2 * np.pi * 62 * t(.9)), .001, .16) * .1)
save('beep_low', env(np.sin(2 * np.pi * 440 * t(.45)) + .4 * np.sin(2 * np.pi * 880 * t(.45)), .004, .14))
save('beep_go', env(np.sin(2 * np.pi * 880 * t(1)) + .5 * np.sin(2 * np.pi * 1320 * t(1)), .004, .35))
v = t(.09); save('ui_move', env(np.sin(2 * np.pi * 1250 * v), .002, .018), .5)
v = t(.35); save('ui_select', env(np.sin(2 * np.pi * (620 + 900 * v / .35) * v), .003, .09) + .4 * env(band(noise(.35), 2000, 8000), .002, .03) * .4, .7)
v = t(.6); save('pickup', sum(np.where(v > k * .075, np.sin(2 * np.pi * f * v) * np.exp(-np.maximum(v - k * .075, 0) / .11), 0) for k, f in enumerate((659, 880, 1109, 1319))))
v = t(1.4); save('shockwave', env(np.sin(2 * np.pi * (170 * np.exp(-v * 3) + 34) * v), .002, .5) + .5 * env(band(noise(1.4), 100, 1800), .002, .25))
save('twister', band(noise(2), 180, 900) * (1.2 + np.sin(2 * np.pi * 3 * t(2))) + .4 * band(noise(2), 1200, 3000) * (1 + np.sin(2 * np.pi * 3 * t(2) + 1)))
v = t(1.1); save('whoosh', band(noise(1.1), 250, 3000) * np.sin(np.pi * v / 1.1) ** 3)

# Music
A = 440.0
hz = lambda m: A * 2 ** ((m - 69) / 12)


def saw(f, n, det=(0,)):
    u = np.arange(n) / SR
    out = np.zeros(n)
    for c in det:
        g = f * 2 ** (c / 1200)
        ph = (g * u + rng.random()) % 1
        dt = g / SR
        s = 2 * ph - 1                       # PolyBLEP keeps the high notes from aliasing
        a = ph < dt; b = ph > 1 - dt
        s[a] -= (2 * ph[a] / dt - (ph[a] / dt) ** 2 - 1); w = (ph[b] - 1) / dt; s[b] -= (w * w + 2 * w + 1)
        out += s
    return out / len(det)


def song(name, bpm, bars, chords, riff, drive, lead):
    beat = 60 / bpm; s16 = beat / 4
    n = int(round(SR * beat * 4 * bars))
    L, R = np.zeros(n), np.zeros(n)

    def put(x, at, gain=1.0, pan=0.0):
        i = np.arange(len(x)) + int(at * SR)
        i %= n
        np.add.at(L, i, x * gain * (1 - max(pan, 0))); np.add.at(R, i, x * gain * (1 + min(pan, 0)))
    v = t(.32); kick = np.sin(2 * np.pi * (48 * v + 26 * (1 - np.exp(-v * 28)) / 4)) * np.exp(-v / .11) + .25 * np.exp(-v / .004) * rng.standard_normal(len(v))
    v = t(.28); snare = band(rng.standard_normal(len(v)), 900, 7500) * np.exp(-v / .075) * 1.5 + np.sin(2 * np.pi * 190 * v) * np.exp(-v / .05)
    v = t(.12); hat = band(rng.standard_normal(len(v)), 7000, 15000) * np.exp(-v / .022) * 2
    v = t(1.6); crash = band(rng.standard_normal(len(v)), 3500, 14000) * np.exp(-v / .45) * 2
    duck = np.ones(n)
    for bar in range(bars):
        t0 = bar * 4 * beat
        full = bar % 16 >= (0 if drive else 4)
        root, kind = chords[bar % len(chords)]
        if bar % 8 == 0: put(crash, t0, .3, .2)
        for st in range(16):
            at = t0 + st * s16
            if full and st in ((0, 6, 8, 14) if drive else (0, 4, 8, 12)):
                put(kick, at, 1.0)
                i = (np.arange(int(.16 * SR)) + int(at * SR)) % n
                duck[i] = np.minimum(duck[i], np.linspace(.35, 1, len(i)))
            if full and (st in (4, 12) or (bar % 8 == 7 and st >= 12)): put(snare, at, .62)
            if st % 2 == 0 or drive: put(hat, at, .16 if st % 4 else .24, .35)
            m = riff[(bar % 2) * 16 + st]
            if m is not None:
                k = int(s16 * SR * .95)
                x = saw(hz(root + m - 24), k, (-7, 7)) + .7 * np.sin(2 * np.pi * hz(root + m - 24) * np.arange(k) / SR)
                put(np.tanh(2.2 * x) * np.minimum(1, np.arange(k)[::-1] / 300) * np.minimum(1, np.arange(k) / 60), at, .42)
        k = int(4 * beat * SR)
        for j, iv in enumerate((0, 7, 12, 15 if kind == 'm' else 16)):
            x = saw(hz(root + iv), k, (-11, -4, 4, 11))
            fade = np.minimum(1, np.arange(k) / 900) * np.minimum(1, np.arange(k)[::-1] / 900)
            put(band(x, 180, 3400 if drive else 2200) * fade, t0, .17, (-.6, .6, -.25, .25)[j])
        if bar % 16 >= 8:
            for st, ln, m in lead[(bar % 4)]:
                k = int(ln * s16 * SR)
                u2 = np.arange(k) / SR
                f = hz(chords[0][0] + m + 12)
                x = saw(f, k, (-5, 5)) * np.minimum(1, u2 / .01) * np.exp(-u2 / (ln * s16 * .9))
                x = np.tanh(1.8 * band(x, 200, 5000))
                for e, g in ((0, .26), (3 * s16, .1), (6 * s16, .05)): put(x, t0 + st * s16 + e, g, .3 if e else 0)
    mix = np.stack([L, R]) * duck
    save(name, np.tanh(mix * .85), .8)


_ = None
r1 = [0, _, 0, 0, _, 0, _, 0, 3, _, 3, _, 5, _, 7, 5] + [0, _, 0, 0, _, 0, _, 0, 10, _, 7, _, 5, _, 3, _]
r2 = [0, _, _, 0, _, _, 0, _, 0, _, _, 0, _, _, 12, _] * 2
lead1 = [[(0, 3, 12), (3, 3, 15), (6, 2, 14), (8, 6, 12)], [(0, 3, 10), (3, 3, 7), (6, 8, 10)], [(0, 3, 12), (3, 3, 15), (6, 2, 17), (8, 6, 19)], [(0, 4, 17), (4, 4, 15), (8, 8, 12)]]
song('music_race', 152, 32, [(52, 'm'), (52, 'm'), (48, 'M'), (50, 'M')], r1, True, lead1)
song('music_menu', 108, 16, [(50, 'm'), (46, 'M'), (53, 'M'), (48, 'M')], r2, False, lead1)
print('DONE audio')

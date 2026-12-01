# -*- coding: utf-8 -*-
"""Tổng hợp nhạc nền giao hưởng (dây, kèn đồng, hợp xướng, đàn hạc, trống timpani) bằng numpy.

Cấu trúc bám theo mốc thời gian các phân cảnh trong build/timing.json:
  Cảnh 1–2: Rê thứ, trầm lắng  → Cảnh 3: dồn lên, timpani → Cảnh 4–5: sáng, hiện đại (đàn hạc arpeggio)
  Cảnh 6: hào hùng, kèn đồng + timpani, kết hợp âm Rê trưởng.
"""
import json, math, os, sys
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from render import load_timing

SR = 44100
TM = load_timing()
TOTAL = TM[-1]["start"] + TM[-1]["D"] + 0.5
N = int(TOTAL * SR)
st = {s["id"]: s["start"] for s in TM}
rng = np.random.default_rng(11)

NOTE = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}

def midi(n):
    name, octv = n[:-1], int(n[-1])
    return 12 * (octv + 1) + NOTE[name]

def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)

# bảng sóng giới hạn băng tần
TL = 4096
def make_table(harm, rolloff=1.0, odd_only=False):
    x = np.arange(TL) / TL
    w = np.zeros(TL)
    for k in range(1, harm + 1):
        if odd_only and k % 2 == 0:
            continue
        w += np.sin(2 * np.pi * k * x) / k ** rolloff
    return (w / np.abs(w).max()).astype(np.float32)

SAW = make_table(40, 1.0)
SOFT = make_table(14, 1.6)
HORN = make_table(18, 1.25)

def osc(table, f, n, vib=0.0, vib_rate=5.0, detune=0.0, phase0=None):
    t = np.arange(n) / SR
    fr = f * 2 ** (detune / 1200) * (1 + vib * np.sin(2 * np.pi * vib_rate * t + rng.random() * 6))
    ph = np.cumsum(fr) / SR + (rng.random() if phase0 is None else phase0)
    idx = ((ph % 1.0) * TL).astype(np.int32)
    return table[idx]

def env(n, a, r, s=1.0):
    e = np.ones(n, np.float32) * s
    na, nr = int(a * SR), int(r * SR)
    na = min(na, n); nr = min(nr, n - na)
    if na > 0: e[:na] = np.linspace(0, s, na) ** 1.5
    if nr > 0: e[n - nr:] *= np.linspace(1, 0, nr) ** 1.5
    return e

class Bus:
    def __init__(self, pan=0.0):
        self.L = np.zeros(N, np.float32); self.R = np.zeros(N, np.float32)
    def add(self, t0, sig, pan=0.0, gain=1.0):
        i0 = int(t0 * SR)
        if i0 >= N: return
        sig = sig[: N - i0] * gain
        l = math.cos((pan + 1) * math.pi / 4); r = math.sin((pan + 1) * math.pi / 4)
        self.L[i0:i0 + len(sig)] += sig * l
        self.R[i0:i0 + len(sig)] += sig * r
    def filt(self, kind, f, order=2):
        sos = butter(order, f, kind, fs=SR, output="sos")
        self.L = sosfilt(sos, self.L).astype(np.float32); self.R = sosfilt(sos, self.R).astype(np.float32)
        return self

strings = Bus(); low = Bus(); brass = Bus(); choir = Bus(); harp = Bus(); perc = Bus(); fx = Bus()

def string_note(t0, dur, m, vel=0.5, pan=0.0, attack=1.2, release=1.6, bus=None):
    n = int((dur + release) * SR)
    sig = np.zeros(n, np.float32)
    for dt in (-9, -3, 4, 10):
        sig += osc(SAW, hz(m), n, vib=0.0035, vib_rate=5 + rng.random(), detune=dt)
    sig *= env(n, attack, release) / 4
    (bus or strings).add(t0, sig, pan, vel)

def horn_note(t0, dur, m, vel=0.5, pan=0.0, attack=0.25, release=0.8):
    n = int((dur + release) * SR)
    sig = osc(HORN, hz(m), n, vib=0.002, detune=-4) + osc(HORN, hz(m), n, vib=0.002, detune=5)
    sig *= env(n, attack, release) / 2
    brass.add(t0, sig, pan, vel)

def choir_note(t0, dur, m, vel=0.4, pan=0.0):
    n = int((dur + 2.0) * SR)
    sig = np.zeros(n, np.float32)
    for dt in (-12, -5, 0, 6, 13):
        sig += osc(SOFT, hz(m), n, vib=0.004, vib_rate=4.5 + rng.random(), detune=dt)
    sig *= env(n, 2.0, 2.0) / 5
    choir.add(t0, sig, pan, vel)

def harp_note(t0, m, vel=0.4, pan=0.0, decay=1.4):
    n = int(decay * 2.5 * SR)
    t = np.arange(n) / SR
    f = hz(m)
    sig = np.zeros(n, np.float32)
    for k, a in [(1, 1.0), (2, 0.45), (3, 0.22), (4, 0.12), (5, 0.06)]:
        sig += a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * k / decay)
    sig *= np.minimum(1, t / 0.004)
    harp.add(t0, sig.astype(np.float32), pan, vel)

def timpani(t0, m=midi("D2"), vel=0.8, decay=1.6):
    n = int(decay * 3 * SR)
    t = np.arange(n) / SR
    f = hz(m) * (1 + 0.06 * np.exp(-t * 12))
    ph = np.cumsum(f) / SR
    sig = (np.sin(2 * np.pi * ph) + 0.4 * np.sin(2 * np.pi * ph * 1.5) * np.exp(-t * 3)) * np.exp(-t / decay)
    noise = rng.normal(0, 1, n) * np.exp(-t * 30) * 0.4
    sig = sig + sosfilt(butter(2, 600, "low", fs=SR, output="sos"), noise)
    sig *= np.minimum(1, t / 0.003)
    perc.add(t0, sig.astype(np.float32), 0.0, vel)

def timp_roll(t0, dur, m=midi("D2"), v0=0.1, v1=0.6):
    k = 0; step = 0.07
    while k * step < dur:
        x = k * step / dur
        timpani(t0 + k * step + rng.random() * 0.01, m, (v0 + (v1 - v0) * x) * (0.8 + 0.2 * rng.random()), 0.9)
        k += 1

def cymbal_swell(t_peak, dur=3.0, vel=0.25):
    n = int((dur + 2.5) * SR)
    t = np.arange(n) / SR
    noise = rng.normal(0, 1, n).astype(np.float32)
    noise = sosfilt(butter(2, 3000, "high", fs=SR, output="sos"), noise).astype(np.float32)
    e = np.where(t < dur, (t / dur) ** 3, np.exp(-(t - dur) * 1.6))
    fx.add(t_peak - dur, noise * e.astype(np.float32), 0.0, vel)

def low_boom(t0, vel=0.7):
    n = int(4 * SR); t = np.arange(n) / SR
    f = 55 * (1 + 0.5 * np.exp(-t * 5))
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 1.2)
    perc.add(t0, sig.astype(np.float32), 0.0, vel)

# --------------------------------------------------------------- hợp âm
CH = {
    "Dm": ["D3", "A3", "D4", "F4", "A4"], "Bb": ["Bb2", "F3", "Bb3", "D4", "F4"], "F": ["F2", "C3", "F3", "A3", "C4"],
    "C": ["C3", "G3", "C4", "E4", "G4"], "Gm": ["G2", "D3", "G3", "Bb3", "D4"], "A": ["A2", "E3", "A3", "C#4", "E4"],
    "Eb": ["Eb3", "Bb3", "Eb4", "G4", "Bb4"], "D": ["D3", "A3", "D4", "F#4", "A4"], "Am": ["A2", "E3", "A3", "C4", "E4"],
    "Gsus": ["G2", "D3", "G3", "C4", "D4"], "Asus": ["A2", "E3", "A3", "D4", "E4"],
}
ROOTS = {k: v[0] for k, v in CH.items()}

def pad(t0, dur, chord, vel=0.4, choir_vel=0.0, low_vel=0.5, att=1.4, rel=1.8):
    notes = CH[chord]
    for i, nn in enumerate(notes[1:]):
        string_note(t0, dur, midi(nn), vel * (0.8 if i == 0 else 1.0), pan=-0.5 + i * 0.33, attack=att, release=rel)
    string_note(t0, dur, midi(notes[0]) - 12 if midi(notes[0]) > midi("E2") else midi(notes[0]), low_vel, pan=0.1, attack=att, release=rel, bus=low)
    string_note(t0, dur, midi(notes[0]), low_vel * 0.7, pan=-0.1, attack=att, release=rel, bus=low)
    if choir_vel > 0:
        for nn in notes[2:4]:
            choir_note(t0, dur, midi(nn) + 12, choir_vel, pan=rng.random() - 0.5)

def progression(t0, t1, chords, bar, **kw):
    t = t0; i = 0
    while t < t1 - 0.5:
        d = min(bar, t1 - t)
        pad(t, d, chords[i % len(chords)], **kw)
        t += bar; i += 1
    return chords[(i - 1) % len(chords)]

def arpeggio(t0, t1, chords, bar, step=0.25, vel=0.25, octave=12, pattern=(0, 1, 2, 3, 2, 1, 2, 3)):
    t = t0; i = 0
    while t < t1 - 0.1:
        chord = chords[int((t - t0) // bar) % len(chords)]
        nn = [midi(x) + octave for x in CH[chord][1:]]
        m = nn[pattern[i % len(pattern)] % len(nn)]
        harp_note(t, m, vel * (1.1 if i % 4 == 0 else 0.85), pan=-0.3 + 0.6 * ((i % 8) / 7))
        t += step; i += 1

def melody(t0, notes, beat, vel=0.45, inst="horn", pan=0.15):
    t = t0
    for nn, b in notes:
        if nn != "-":
            if inst == "horn":
                horn_note(t, b * beat * 0.95, midi(nn), vel, pan)
            else:
                string_note(t, b * beat * 0.95, midi(nn), vel, pan, attack=0.35, release=0.9)
        t += b * beat

def ostinato(t0, t1, chords, bar, step=0.5, vel=0.3):
    t = t0; i = 0
    while t < t1 - 0.1:
        chord = chords[int((t - t0) // bar) % len(chords)]
        r = midi(CH[chord][0]); r = r if r < midi("C3") else r - 12
        m = r if i % 2 == 0 else r + 12
        string_note(t, step * 0.8, m, vel * (1.0 if i % 4 == 0 else 0.75), pan=-0.2, attack=0.03, release=0.25, bus=low)
        t += step; i += 1

# ---------------------------------------------------------------- bố cục
s1, s2, s3, s4, s5, s6 = (st[i] for i in range(1, 7))
end = TOTAL - 0.5
BAR = 4.0

# Cảnh 1 – sâu lắng
cymbal_swell(s1 + 4.5, 4.0, 0.12)
progression(s1 + 0.0, s1 + 13, ["Dm", "Bb"], 6.5, vel=0.22, choir_vel=0.12, low_vel=0.3, att=2.5, rel=3)
progression(s1 + 13, s2, ["Dm", "Bb", "F", "C", "Gm", "A"], BAR + 1.0, vel=0.3, choir_vel=0.14, low_vel=0.35)
arpeggio(s1 + 13, s1 + 27, ["Dm", "Bb", "F"], 5.0, step=0.5, vel=0.14)
low_boom(s1 + 4.3, 0.35)

# Cảnh 2 – hành trình
progression(s2, s3, ["Dm", "Bb", "F", "C", "Dm", "Gm", "Bb", "A"], BAR, vel=0.32, choir_vel=0.08, low_vel=0.4)
ostinato(s2 + 8, s3, ["Dm", "Bb", "F", "C", "Dm", "Gm", "Bb", "A"], BAR, 0.5, 0.18)
theme = [("D4", 2), ("F4", 1), ("A4", 1), ("G4", 2), ("F4", 1), ("E4", 1), ("D4", 3), ("-", 1),
         ("A4", 2), ("C5", 1), ("Bb4", 1), ("A4", 2), ("G4", 1), ("F4", 1), ("E4", 3), ("-", 1)]
melody(s2 + 16, theme, 1.0, 0.25, "horn", 0.2)
melody(s2 + 40, theme, 1.0, 0.22, "str", -0.1)

# Cảnh 3 – dồn nén, kiên trì
progression(s3, s3 + 28, ["Gm", "Dm", "Bb", "A"], BAR, vel=0.36, choir_vel=0.12, low_vel=0.45)
ostinato(s3, s3 + 28, ["Gm", "Dm", "Bb", "A"], BAR, 0.25, 0.2)
for k in range(7):
    timpani(s3 + k * BAR, midi("D2"), 0.25 + 0.03 * k)
timp_roll(s3 + 25.5, 2.9, midi("A1"), 0.08, 0.45)
cymbal_swell(s3 + 28.4, 3.0, 0.22)
progression(s3 + 28.4, s4, ["Bb", "F", "Gm", "D"], BAR, vel=0.42, choir_vel=0.22, low_vel=0.55)
melody(s3 + 28.4, [("D5", 2), ("C5", 1), ("Bb4", 1), ("A4", 2), ("F4", 2), ("G4", 2), ("A4", 1), ("Bb4", 1), ("A4", 4)], 1.0, 0.3, "horn")
timpani(s3 + 28.4, midi("Bb1"), 0.7); low_boom(s3 + 28.4, 0.5)
timpani(s3 + 49.8, midi("D2"), 0.6)

# Cảnh 4 – kỷ nguyên số: sáng, chuyển động
cymbal_swell(s4 + 1.4, 2.5, 0.15)
progression(s4, s5, ["F", "C", "Dm", "Bb"], BAR, vel=0.3, choir_vel=0.1, low_vel=0.4)
arpeggio(s4 + 1.0, s5, ["F", "C", "Dm", "Bb"], BAR, step=0.125, vel=0.12, octave=12, pattern=(0, 1, 2, 3, 2, 3, 1, 2))
ostinato(s4 + 6, s5, ["F", "C", "Dm", "Bb"], BAR, 0.25, 0.14)

# Cảnh 5 – Kiểm sát viên: vững vàng, hy vọng
progression(s5, s6, ["Bb", "F", "Gm", "Eb", "Bb", "F", "Eb", "F"], BAR, vel=0.32, choir_vel=0.1, low_vel=0.42)
arpeggio(s5, s6, ["Bb", "F", "Gm", "Eb", "Bb", "F", "Eb", "F"], BAR, step=0.25, vel=0.11)
ostinato(s5 + 4, s6, ["Bb", "F", "Gm", "Eb", "Bb", "F", "Eb", "F"], BAR, 0.5, 0.16)
theme2 = [("F4", 2), ("Bb4", 1), ("C5", 1), ("D5", 3), ("C5", 1), ("Bb4", 2), ("G4", 2), ("A4", 4),
          ("Bb4", 2), ("A4", 1), ("G4", 1), ("F4", 3), ("Eb4", 1), ("D4", 2), ("Eb4", 2), ("F4", 4)]
melody(s5 + 16, theme2, 1.0, 0.2, "str", 0.1)
melody(s5 + 48, theme2, 1.0, 0.24, "horn", 0.2)

# Cảnh 6 – hào hùng
cymbal_swell(s6 + 1.0, 3.0, 0.2)
timp_roll(s6 - 2.0, 2.9, midi("D2"), 0.05, 0.5)
endE = s6 + TM[5]["E"]
progression(s6, endE - 4, ["Bb", "C", "F", "Dm", "Gm", "C", "F", "A"], BAR, vel=0.42, choir_vel=0.2, low_vel=0.55)
ostinato(s6, endE - 4, ["Bb", "C", "F", "Dm", "Gm", "C", "F", "A"], BAR, 0.25, 0.2)
for k in range(int((endE - 4 - s6) / BAR)):
    timpani(s6 + k * BAR, midi(ROOTS[["Bb", "C", "F", "Dm", "Gm", "C", "F", "A"][k % 8]]) - 12 if k % 2 == 0 else midi("D2"), 0.35)
heroic = [("F4", 1), ("A4", 1), ("C5", 2), ("D5", 2), ("C5", 1), ("A4", 1), ("Bb4", 2), ("A4", 1), ("G4", 1), ("F4", 4),
          ("A4", 1), ("C5", 1), ("F5", 2), ("E5", 2), ("D5", 1), ("C5", 1), ("D5", 3), ("E5", 1), ("F5", 4)]
melody(s6 + 8, heroic, 1.0, 0.36, "horn", 0.0)
melody(s6 + 8, heroic, 1.0, 0.18, "str", -0.2)
# câu khẩu hiệu → kết thúc
slog = s6 + TM[5]["L"][3]
timp_roll(slog - 3.0, 2.9, midi("A1"), 0.05, 0.55)
cymbal_swell(slog, 3.0, 0.25)
pad(slog, 4.0, "Bb", 0.48, 0.28, 0.6); horn_note(slog, 3.8, midi("D4"), 0.35); horn_note(slog, 3.8, midi("F4"), 0.3); horn_note(slog, 3.8, midi("Bb4"), 0.3)
timpani(slog, midi("Bb1"), 0.8)
pad(slog + 4, 4.0, "C", 0.5, 0.3, 0.6); horn_note(slog + 4, 3.8, midi("E4"), 0.35); horn_note(slog + 4, 3.8, midi("G4"), 0.3); horn_note(slog + 4, 3.8, midi("C5"), 0.3)
timpani(slog + 4, midi("C2"), 0.8)
final = slog + 8
dur_final = end - final
pad(final, dur_final - 2.5, "D", 0.55, 0.35, 0.7, att=0.4, rel=3.5)
for nn in ("D4", "F#4", "A4", "D5"):
    horn_note(final, dur_final - 3.5, midi(nn), 0.28, 0.0, 0.3, 3.0)
timpani(final, midi("D2"), 1.0); low_boom(final, 0.7); timp_roll(final + 0.1, 1.6, midi("D2"), 0.5, 0.1)
cymbal_swell(final + 0.05, 0.05, 0.3)
arpeggio(final + 1.0, end - 3.0, ["D"], 8.0, step=0.25, vel=0.12, octave=24)

# --------------------------------------------------------------- trộn & vang
strings.filt("low", 4000); low.filt("low", 1400); brass.filt("low", 2600); choir.filt("low", 2600).filt("high", 250)
harp.filt("high", 120); fx.filt("low", 9000)

def bus_sum(spec):
    L = np.zeros(N, np.float32); R = np.zeros(N, np.float32)
    for b, g in spec:
        L += b.L * g; R += b.R * g
    return L, R

dryL, dryR = bus_sum([(strings, 1.0), (low, 1.0), (brass, 0.9), (choir, 0.7), (harp, 0.9), (perc, 0.9), (fx, 0.8)])

def ir(seconds=3.2, seed=0):
    n = int(seconds * SR); t = np.arange(n) / SR
    r = np.random.default_rng(seed).normal(0, 1, n) * np.exp(-t * 6.9 / seconds)
    r = sosfilt(butter(1, 6000, "low", fs=SR, output="sos"), r)
    r[: int(0.02 * SR)] *= np.linspace(0, 1, int(0.02 * SR))
    return (r / np.sqrt((r ** 2).sum())).astype(np.float32)

wetL = fftconvolve(dryL, ir(3.2, 1))[:N]
wetR = fftconvolve(dryR, ir(3.2, 2))[:N]
L = dryL * 0.75 + wetL * 0.9
R = dryR * 0.75 + wetR * 0.9
# fade cuối
fo = int(4.0 * SR)
L[-fo:] *= np.linspace(1, 0, fo) ** 2; R[-fo:] *= np.linspace(1, 0, fo) ** 2
fi = int(0.5 * SR)
L[:fi] *= np.linspace(0, 1, fi); R[:fi] *= np.linspace(0, 1, fi)
st_ = np.stack([L, R], 1)
st_ = st_ / (np.abs(st_).max() + 1e-9) * 0.89
sf.write(os.path.join(ROOT, "build", "music.wav"), st_, SR)
print("music", round(N / SR, 1), "s")

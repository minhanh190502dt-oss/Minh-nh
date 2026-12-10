# Nhạc nền lo-fi nhẹ tự soạn: Fmaj7 – Em7 – Dm7 – Cmaj7, 80 BPM, piano điện + pad + trống nhẹ
import numpy as np, wave, sys
SR = 48000; BPM = 80; beat = 60 / BPM; bar = 4 * beat
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 40
n = int((DUR + 3) * SR); L = np.zeros(n); R = np.zeros(n)
rng = np.random.default_rng(7)
def hz(m): return 440 * 2 ** ((m - 69) / 12)
def add(sig, at, pan=0.0, g=1.0):
    i = int(at * SR); j = min(n, i + len(sig))
    if j <= i: return
    L[i:j] += sig[:j - i] * g * (1 - pan) * 0.5 * 2 ** .5; R[i:j] += sig[:j - i] * g * (1 + pan) * 0.5 * 2 ** .5
def epiano(m, d, vel=0.5):
    t = np.arange(int((d + 1.2) * SR)) / SR; f = hz(m)
    mod = np.sin(2 * np.pi * f * 1 * t) * 1.2 * np.exp(-t * 3)
    s = np.sin(2 * np.pi * f * t + mod) * np.exp(-t * 1.6) + 0.25 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 3.5)
    env = np.minimum(1, t / 0.004); rel = np.clip((d + 1.2 - t) / 1.2, 0, 1)
    return s * env * rel * vel
def pad(ms, d):
    t = np.arange(int(d * SR)) / SR; s = np.zeros_like(t)
    for m in ms:
        for det in (-0.07, 0.07):
            s += np.sin(2 * np.pi * hz(m) * (1 + det / 100) * t + rng.uniform(0, 6))
    env = np.minimum(1, t / 0.8) * np.minimum(1, (d - t) / 0.8)
    return s * env / len(ms) * 0.18
def kick():
    t = np.arange(int(0.35 * SR)) / SR; f = 50 + 70 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * 0.55
def hat():
    t = np.arange(int(0.06 * SR)) / SR; x = rng.standard_normal(len(t)); x = np.diff(np.concatenate([[0], x]))
    return x * np.exp(-t * 70) * 0.05
def snap():
    t = np.arange(int(0.2 * SR)) / SR; x = rng.standard_normal(len(t))
    return (x * np.exp(-t * 25) * 0.12 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30) * 0.15)
CH = [[53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [48, 52, 55, 59]]   # Fmaj7 Em7 Dm7 Cmaj7
BASS = [41, 40, 38, 36]
MEL = [[72, 69, 67, 69], [71, 67, 64, 67], [69, 65, 64, 62], [67, 64, 62, 64]]
nb = int(np.ceil(DUR / bar)) + 1
for b in range(nb):
    t0 = b * bar; c = CH[b % 4]
    add(pad([m + 12 for m in c], bar + 0.6), t0, 0, 1)
    for k, off in enumerate([0, 1.5, 2.5]):  # hợp âm rải nhẹ
        for j, m in enumerate(c):
            add(epiano(m, beat * 1.2, 0.16), t0 + off * beat + j * 0.018, -0.2 + 0.13 * j)
    bt = np.arange(int(bar * SR)) / SR; f = hz(BASS[b % 4])
    add(np.sin(2 * np.pi * f * bt) * np.minimum(1, bt / 0.02) * np.minimum(1, (bar - bt) / 0.1) * 0.22, t0)
    if b >= 1:
        for q in range(4):
            if q in (0, 2): add(kick(), t0 + q * beat, 0, 1)
            if q in (1, 3): add(snap(), t0 + q * beat, 0.1, 1)
            for e in range(2): add(hat(), t0 + q * beat + e * beat / 2 + (0.03 if e else 0), 0.35, 1)
    if b >= 2 and b % 2 == 0:  # câu nhạc nhẹ
        for q, m in enumerate(MEL[b % 4]):
            add(epiano(m, beat * 0.9, 0.12), t0 + q * beat + 0.02, 0.25)
# vang (reverb) đơn giản
ir_t = np.arange(int(1.8 * SR)) / SR
for ch in (0, 1):
    ir = rng.standard_normal(len(ir_t)) * np.exp(-ir_t * 3.2); ir[0] = 0
    X = L if ch == 0 else R
    N = 1 << int(np.ceil(np.log2(len(X) + len(ir))))
    wet = np.fft.irfft(np.fft.rfft(X, N) * np.fft.rfft(ir, N), N)[:len(X)]
    wet = wet / np.abs(wet).max() * np.abs(X).max() * 0.35
    if ch == 0: L = X + wet
    else: R = X + wet
# lọc tối nhẹ kiểu lo-fi
def lp(x, a=0.35):
    y = np.zeros_like(x); s = 0
    from scipy.signal import lfilter
    return lfilter([a], [1, a - 1], x)
try:
    L, R = lp(L), lp(R)
except ImportError:
    pass
m = int(DUR * SR); L, R = L[:m], R[:m]
fade = int(1.0 * SR); r = np.linspace(0, 1, fade)
for X in (L, R): X[:fade] *= r; X[-fade:] *= r[::-1]
pk = max(np.abs(L).max(), np.abs(R).max()); L /= pk * 1.25; R /= pk * 1.25
st = np.stack([L, R], 1)
w = wave.open('nhac_nen.wav', 'w'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((st * 32767).astype(np.int16).tobytes()); w.close(); print('ok', DUR)

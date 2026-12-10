# Lọc ồn theo mẫu tiếng ồn thật (Wiener + làm mượt), giữ giọng tự nhiên
# python loc_on.py vao.wav ra.wav  (mẫu ồn: các đoạn lặng của video thô)
import sys, wave, numpy as np
w = wave.open(sys.argv[1]); sr = w.getframerate()
x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
NOISE = [(45.0, 46.3), (47.3, 48.0), (0.88, 1.22)]
N, Hp = 2048, 512; win = np.hanning(N)
def stft(s):
    s = np.pad(s, (N, N)); fr = np.lib.stride_tricks.sliding_window_view(s, N)[::Hp] * win
    return np.fft.rfft(fr, axis=1)
def istft(S, L):
    fr = np.fft.irfft(S, axis=1) * win; out = np.zeros(L + 2 * N + N); ws = np.zeros_like(out)
    for i, f in enumerate(fr): out[i * Hp:i * Hp + N] += f; ws[i * Hp:i * Hp + N] += win ** 2
    return (out / np.maximum(ws, 1e-6))[N:N + L]
ns = np.concatenate([x[int(a * sr):int(b * sr)] for a, b in NOISE])
Pn = (np.abs(stft(ns)) ** 2).mean(0)
S = stft(x); P = np.abs(S) ** 2
OVER = float(sys.argv[3]) if len(sys.argv) > 3 else 2.5
FLOOR = 10 ** (-22 / 20)
# decision-directed Wiener
G = np.zeros_like(P); prev = np.zeros(P.shape[1])
for t in range(P.shape[0]):
    post = P[t] / (OVER * Pn + 1e-12)
    prio = 0.96 * (prev ** 2) * (P[t - 1] if t else P[t]) / (OVER * Pn + 1e-12) + 0.04 * np.maximum(post - 1, 0)
    g = prio / (1 + prio); g = np.maximum(g, FLOOR); G[t] = g; prev = g
# làm mượt theo tần số để bớt tiếng "lục bục"
k = np.ones(5) / 5
G = np.apply_along_axis(lambda r: np.convolve(r, k, 'same'), 1, G)
G = np.maximum(G, FLOOR)
y = istft(S * G, len(x))
o = wave.open(sys.argv[2], 'w'); o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr)
o.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes()); o.close()

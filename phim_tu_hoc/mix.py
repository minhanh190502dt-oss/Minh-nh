# -*- coding: utf-8 -*-
"""Xử lý giọng đọc (trầm, ấm), trộn với nhạc nền có ducking, tạo phụ đề ASS/SRT, xuất MP4 1080p."""
import json, os, re, subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve, resample_poly

ROOT = os.path.dirname(os.path.abspath(__file__))
B = os.path.join(ROOT, "build")
sys.path.insert(0, ROOT)
from render import load_timing
from script_data import SCENES

SR = 48000
TM = load_timing()
TJ = json.load(open(os.path.join(B, "timing.json")))
TOTAL = TM[-1]["start"] + TM[-1]["D"]
N = int(TOTAL * SR)

def run(cmd):
    subprocess.run(cmd, check=True)

# ---------------------------------------------------------- 1. giọng đọc
PITCH = 0.94  # hạ tông ~1 cung cho giọng trầm, giữ nguyên tốc độ
VOICE_AF = (f"asetrate={16000 * PITCH:.0f},aresample=48000,atempo={1 / PITCH:.5f},"
            "highpass=f=75,equalizer=f=140:t=q:w=1.0:g=3.5,equalizer=f=320:t=q:w=1.2:g=-1.5,"
            "equalizer=f=2800:t=q:w=1.4:g=2.5,lowpass=f=7600,"
            "acompressor=threshold=-20dB:ratio=3:attack=8:release=160:makeup=2")
voice = np.zeros(N, np.float32)
for s in TM:
    src = os.path.join(B, f"vo_{s['id']}.wav"); dst = os.path.join(B, f"vo_{s['id']}_proc.wav")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af", VOICE_AF, "-ac", "1", "-ar", str(SR), dst])
    v, _ = sf.read(dst, dtype="float32")
    i0 = int((s["start"] + s["lead_in"]) * SR)
    v = v[: N - i0]
    voice[i0:i0 + len(v)] += v

# phòng thu nhỏ: vang ngắn, ấm
n = int(0.7 * SR); t = np.arange(n) / SR
irv = np.random.default_rng(3).normal(0, 1, n) * np.exp(-t * 9.0)
irv = sosfilt(butter(1, 4500, "low", fs=SR, output="sos"), irv); irv /= np.sqrt((irv ** 2).sum())
wet = fftconvolve(voice, irv)[:N].astype(np.float32)
voice = voice + 0.10 * wet
voice /= np.abs(voice).max() + 1e-9
voice *= 0.80

# ---------------------------------------------------------- 2. nhạc + ducking
m, msr = sf.read(os.path.join(B, "music.wav"), dtype="float32")
m = resample_poly(m, SR, msr, axis=0).astype(np.float32)
if len(m) < N:
    m = np.pad(m, ((0, N - len(m)), (0, 0)))
m = m[:N]
# đường bao giọng nói
win = int(0.05 * SR)
def movsum(x, w):
    c = np.concatenate([[0.0], np.cumsum(x, dtype=np.float64)])
    i = np.arange(len(x)); lo = np.clip(i - w // 2, 0, len(x)); hi = np.clip(i + w // 2, 0, len(x))
    return (c[hi] - c[lo]).astype(np.float32)
e = np.sqrt(np.maximum(movsum(voice ** 2, win) / win, 0))
active = (e > 0.02).astype(np.float32)
# giữ ducking qua các khoảng ngắt ngắn
hold = int(0.7 * SR)
act = movsum(active, hold) > 0
g_target = np.where(act, 10 ** (-9 / 20), 1.0).astype(np.float32)
# làm mượt (attack 0.25s, release 0.9s)
g = np.empty_like(g_target); cur = 1.0
a_att, a_rel = 1 / (0.25 * SR), 1 / (0.9 * SR)
step = 240
for i in range(0, N, step):
    tgt = g_target[i]
    cur += (tgt - cur) * min(1.0, (a_att if tgt < cur else a_rel) * step)
    g[i:i + step] = cur
MUSIC_GAIN = 1.0
mix = m * (g * MUSIC_GAIN)[:, None] + voice[:, None] * np.array([1.0, 1.0], np.float32)
peak = np.abs(mix).max()
mix = mix / peak * 0.95
sf.write(os.path.join(B, "mix.wav"), mix, SR)
print("mix done", round(N / SR, 2), "s")

# ---------------------------------------------------------- 3. phụ đề
def ts_ass(x):
    h = int(x // 3600); mnt = int(x % 3600 // 60); s = x % 60
    return f"{h}:{mnt:02d}:{s:05.2f}"

def ts_srt(x):
    ms = int(round(x * 1000)); h, ms = divmod(ms, 3600000); mnt, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{mnt:02d}:{s:02d},{ms:03d}"

def wrap(s, maxc=46):
    if len(s) <= maxc:
        return [s]
    words = s.split(" ")
    best, bi = 1e9, 1
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        sc = max(len(a), len(b))
        if sc < best:
            best, bi = sc, i
    return [" ".join(words[:bi]), " ".join(words[bi:])]

cues = []
for s in TM:
    off = s["start"] + s["lead_in"]
    for ln in TJ[str(s["id"])]["lines"]:
        ph = ln["phrases"]
        group = []
        for p in ph:
            cand = " ".join(x["text"] for x in group + [p])
            if group and len(cand) > 88:
                cues.append([off + group[0]["start"], off + group[-1]["end"], " ".join(x["text"] for x in group)])
                group = []
            group.append(p)
        if group:
            cues.append([off + group[0]["start"], off + group[-1]["end"], " ".join(x["text"] for x in group)])
for c in cues:
    c[0] = max(0, c[0] - 0.08)
for i, c in enumerate(cues):
    nxt = cues[i + 1][0] if i + 1 < len(cues) else c[1] + 1
    c[1] = min(c[1] + 0.35, nxt - 0.04)
    c[2] = re.sub(r"\s+", " ", c[2]).strip()

hdr = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Be Vietnam Pro Medium,52,&H00FFFFFF,&H00FFFFFF,&H78000000,&H78000000,0,0,0,0,100,100,0.3,0,3,9,0,2,200,200,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
with open(os.path.join(B, "phu_de.ass"), "w", encoding="utf-8") as f:
    f.write(hdr)
    for a, b, s in cues:
        f.write(f"Dialogue: 0,{ts_ass(a)},{ts_ass(b)},Sub,,0,0,0,,{{\\fad(120,120)}}" + "\\N".join(wrap(s)) + "\n")
with open(os.path.join(B, "phu_de.srt"), "w", encoding="utf-8") as f:
    for i, (a, b, s) in enumerate(cues, 1):
        f.write(f"{i}\n{ts_srt(a)} --> {ts_srt(b)}\n" + "\n".join(wrap(s)) + "\n\n")
print("subs", len(cues))

# ---------------------------------------------------------- 4. xuất phim
if "--no-video" not in sys.argv:
    import shutil; shutil.copy(os.path.join(B, "phu_de.srt"), os.path.join(ROOT, "phu_de.srt"))
    out = os.path.join(ROOT, "BAC_HO_TU_HOC_KY_NGUYEN_SO_1080p.mp4")
    # mã hóa 2 lượt, giới hạn dung lượng ~95 MB (GitHub chặn tệp > 100 MB)
    target_mb = float(os.environ.get("TARGET_MB", "95"))
    a_kbps = 160
    v_kbps = int(target_mb * 8192 / TOTAL - a_kbps)
    vf = f"ass={os.path.join(B, 'phu_de.ass')}:fontsdir={os.path.join(ROOT, 'fonts')}"
    base = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(B, "chunks.txt"),
            "-i", os.path.join(B, "mix.wav"), "-vf", vf, "-map", "0:v", "-map", "1:a",
            "-c:v", "libx264", "-preset", "slow", "-b:v", f"{v_kbps}k", "-maxrate", f"{int(v_kbps * 2.2)}k",
            "-bufsize", f"{v_kbps * 4}k", "-pix_fmt", "yuv420p", "-profile:v", "high", "-r", "25"]
    plog = os.path.join(B, "x264pass")
    run(base + ["-pass", "1", "-passlogfile", plog, "-an", "-f", "mp4", os.devnull])
    run(base + ["-pass", "2", "-passlogfile", plog, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                "-c:a", "aac", "-b:a", f"{a_kbps}k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out])
    print("->", out)

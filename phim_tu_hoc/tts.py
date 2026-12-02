# -*- coding: utf-8 -*-
"""Sinh lời thuyết minh (giọng nam tiếng Việt, MMS-TTS VITS) + mốc thời gian phụ đề."""
import json, re, unicodedata, os
import numpy as np, soundfile as sf, torch
from transformers import VitsModel, AutoTokenizer
from script_data import SCENES, tts_text

OUT = os.path.join(os.path.dirname(__file__), "build")
os.makedirs(OUT, exist_ok=True)
SR = 16000
PAUSE = {",": 0.16, ";": 0.28, "–": 0.26, ".": 0.48, "!": 0.6, "": 0.48}
LINE_GAP = 0.18  # thêm giữa các câu

model = VitsModel.from_pretrained("facebook/mms-tts-vie")
tok = AutoTokenizer.from_pretrained("facebook/mms-tts-vie")
model.speaking_rate = 0.96
model.noise_scale = 0.3        # độ ngẫu nhiên thấp → giọng đều, không đổi ngữ điệu giữa các câu
model.noise_scale_duration = 0.35
SEED = 1234                    # cùng một hạt giống cho toàn bộ phim → một giọng duy nhất


def synth(text, seed=SEED):
    torch.manual_seed(SEED)
    t = unicodedata.normalize("NFC", tts_text(text)).lower()
    t = re.sub(r"[^\w\s'-]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    with torch.no_grad():
        w = model(**tok(t, return_tensors="pt")).waveform.squeeze().numpy()
    # cắt khoảng lặng đầu/cuối
    env = np.abs(w) > 0.02
    if env.any():
        a, b = np.argmax(env), len(w) - np.argmax(env[::-1])
        w = w[max(0, a - 400): min(len(w), b + 1200)]
    return w.astype(np.float32)


def phrases(line):
    # tách thành cụm theo dấu ngắt, giữ dấu để quyết định khoảng lặng
    parts = re.findall(r"[^,;–!.]+[,;–!.]?", line)
    out = []
    for p in parts:
        p = p.strip()
        if not re.search(r"\w", p):
            continue
        punct = p[-1] if p[-1] in PAUSE else ""
        out.append((p, punct))
    return out


HOP = int(np.prod(model.config.upsample_rates))  # số mẫu âm thanh cho mỗi khung
_cap = {}
model.duration_predictor.register_forward_hook(lambda mod, inp, out: _cap.__setitem__("logd", out))


def clean(text):
    t = unicodedata.normalize("NFC", tts_text(text)).lower()
    t = re.sub(r"[^\w\s'-]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def synth_sentence(parts):
    """Đọc TRỌN câu trong một lần (một ngữ điệu, một giọng xuyên suốt), rồi cắt đúng tại dấu cách
    giữa các cụm, dựa trên độ dài từng ký tự do chính mô hình dự đoán."""
    texts = [clean(p) for p, _ in parts]
    full = " ".join(texts)
    torch.manual_seed(SEED)
    with torch.no_grad():
        w = model(**tok(full, return_tensors="pt")).waveform.squeeze().numpy()
    dur = torch.ceil(torch.exp(_cap["logd"]) / model.speaking_rate).squeeze().numpy()
    cum = np.concatenate([[0], np.cumsum(dur)]) * HOP
    n = len(w)
    fr = int(0.005 * SR)
    rms = np.sqrt(np.convolve(w ** 2, np.ones(fr) / fr, "same"))
    cuts, pos = [], 0
    for t in texts[:-1]:
        pos += len(t)                      # vị trí ký tự dấu cách nối hai cụm
        a, b = int(cum[2 * pos]), int(cum[min(len(cum) - 1, 2 * pos + 3)])
        a, b = max(0, a - int(0.02 * SR)), min(n, b + int(0.02 * SR))
        c = a + int(np.argmin(rms[a:b])) if b > a else a
        cuts.append(c)
        pos += 1
    bounds = [0] + cuts + [n]
    segs = []
    fade = int(0.006 * SR)
    for a, b in zip(bounds[:-1], bounds[1:]):
        x = w[a:b].copy()
        env = np.abs(x) > 0.02           # bỏ khoảng lặng thừa đầu/cuối mỗi cụm
        if env.any():
            p, q = np.argmax(env), len(x) - np.argmax(env[::-1])
            x = x[max(0, p - 300): min(len(x), q + 800)]
        if len(x) > 2 * fade:
            x[:fade] *= np.linspace(0, 1, fade); x[-fade:] *= np.linspace(1, 0, fade)
        segs.append(x.astype(np.float32))
    return segs


timing = {}
for sc in SCENES:
    audio = []
    t = 0.0
    lines_t = []
    for li, line in enumerate(sc["lines"]):
        ph_t = []
        parts = phrases(line)
        for (text, punct), w in zip(parts, synth_sentence(parts)):
            dur = len(w) / SR
            ph_t.append({"text": text, "start": round(t, 3), "end": round(t + dur, 3)})
            audio.append(w)
            gap = PAUSE[punct]
            audio.append(np.zeros(int(gap * SR), np.float32))
            t += dur + gap
        audio.append(np.zeros(int(LINE_GAP * SR), np.float32)); t += LINE_GAP
        lines_t.append({"line": line, "phrases": ph_t})
    wav = np.concatenate(audio)
    wav = wav / (np.abs(wav).max() + 1e-6) * 0.9
    sf.write(os.path.join(OUT, f"vo_{sc['id']}.wav"), wav, SR)
    timing[sc["id"]] = {"duration": round(len(wav) / SR, 3), "lines": lines_t}
    print("scene", sc["id"], round(len(wav) / SR, 1), "s")

json.dump(timing, open(os.path.join(OUT, "timing.json"), "w"), ensure_ascii=False, indent=1)
print("total", round(sum(v["duration"] for v in timing.values()), 1))

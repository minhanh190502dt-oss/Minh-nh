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
model.noise_scale = 0.55
model.noise_scale_duration = 0.6


def synth(text, seed):
    torch.manual_seed(seed)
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


timing = {}
seed = 1
for sc in SCENES:
    audio = []
    t = 0.0
    lines_t = []
    for li, line in enumerate(sc["lines"]):
        ph_t = []
        for text, punct in phrases(line):
            w = synth(text, seed); seed += 1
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

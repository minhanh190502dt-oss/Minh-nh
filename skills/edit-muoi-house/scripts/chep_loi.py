#!/usr/bin/env python3
"""Chép lời tiếng Việt có mốc từng từ (faster-whisper large-v3, chạy CPU).

Dùng:  python chep_loi.py <video_hoặc_wav> [--goi-y "câu gợi ý tên món/quán"]
In: mỗi câu một dòng "[a-b] lời", dòng dưới là từng từ[từ-đến].

Cài lần đầu: pip install faster-whisper soundfile  (model ~3 GB tự tải).
Máy chép hay nghe sai giọng miền Nam: "phô mì riêng" = "phô mai viên",
"gèm" = "ghiền". Đưa tên món vào --goi-y để máy nghe đúng hơn, nhưng đừng
tin 100%: khúc nào không chắc thì hỏi chị.
"""
import sys, subprocess, tempfile, os, argparse


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--goi-y", default="Quán Muối House. Khách nhà em ghiền lắm.")
    ap.add_argument("--model", default="large-v3")
    a = ap.parse_args()
    import soundfile as sf
    from faster_whisper import WhisperModel
    wav = a.file
    if not wav.lower().endswith(".wav"):
        wav = os.path.join(tempfile.mkdtemp(), "a.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.file, "-map", "0:a:0", "-ac", "1", "-ar", "16000", wav],
                       check=True)
    audio, sr = sf.read(wav, dtype="float32")  # đọc bằng soundfile: tránh lỗi PyAV mới
    if sr != 16000:
        raise SystemExit("cần wav 16 kHz")
    m = WhisperModel(a.model, device="cpu", compute_type="int8")
    segs, _ = m.transcribe(audio, language="vi", word_timestamps=True, initial_prompt=a.goi_y)
    for s in segs:
        print(f"[{s.start:.2f}-{s.end:.2f}] {s.text.strip()}")
        print("    " + " ".join(f"{w.word.strip()}[{w.start:.2f}-{w.end:.2f}]" for w in s.words))


if __name__ == "__main__":
    main()

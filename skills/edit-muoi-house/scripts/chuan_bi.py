#!/usr/bin/env python3
"""Chuẩn bị video thô: chuyển từng video về 1080x1920, 30 fps (bản nhẹ để dựng).

Video iPhone 4K HEVC giải mã cùng lúc nhiều file sẽ hết RAM, nên luôn chuyển
từng file một trước khi dựng.

Dùng:  python chuan_bi.py <thư_mục_ra> <video1> [video2 ...]
In ra thời lượng, có HDR không.
"""
import subprocess, sys, os, json


def probe(f):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,color_transfer:format=duration", "-of", "json", f],
                         capture_output=True, text=True).stdout
    j = json.loads(out)
    s = j["streams"][0]
    return float(j["format"]["duration"]), s.get("color_transfer", "")


def main():
    ra = sys.argv[1]
    os.makedirs(ra, exist_ok=True)
    for f in sys.argv[2:]:
        dur, tr = probe(f)
        hdr = tr in ("arib-std-b67", "smpte2084")
        vf = "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,fps=30"
        if hdr:  # HLG/PQ của iPhone -> SDR gần đúng
            vf = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
                  "zscale=t=bt709:m=bt709:r=tv,format=yuv420p," + vf)
        out = os.path.join(ra, os.path.splitext(os.path.basename(f))[0] + ".mov")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", "2", "-i", f, "-map", "0:v:0", "-map", "0:a:0?",
                        "-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-threads", "2",
                        "-c:a", "pcm_s16le", "-ar", "48000", out], check=True)
        print(f"{out}\t{dur:.2f}s\t{'HDR (đã chuyển SDR, xem lại màu)' if hdr else 'SDR'}")


if __name__ == "__main__":
    main()

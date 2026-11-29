#!/usr/bin/env python3
"""Ảnh bìa TikTok 1080x1920 kiểu Muối House.

Dùng:  python anh_bia.py <anh_bia.json>
{
 "video": "px/IMG_9731.mov", "giay": 1.2,       # khung hình làm nền (chọn cảnh món ăn rõ, đẹp nhất)
 "ra": "Anh_bia.jpg",
 "the": [ {"x":540,"y":420,"dong":[{"chu":"KHÁCH GHIỀN","co":118,"mau":"xanh","nghieng":4}]},
          {"x":540,"y":770,"hang":true,"nghieng_ca":4,"dong":[{"chu":"mua luôn","co":92},{"chu":"3 PHẦN!","co":138,"mau":"do","day":14}]},
          {"x":890,"y":290,"dong":[{"emoji":"🧀","co":160}]} ]
}
Chữ đặt trong khoảng y 300–1100 để TikTok cắt ô vuông trên trang cá nhân vẫn thấy đủ.
"""
import json, os, sys, subprocess, tempfile
from PIL import Image, ImageEnhance

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kieu

W, H = 1080, 1920


def main():
    kp = os.path.abspath(sys.argv[1]); goc = os.path.dirname(kp)
    P = lambda p: p if os.path.isabs(p) else os.path.join(goc, p)
    K = json.load(open(kp))
    png = os.path.join(tempfile.mkdtemp(), "f.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(K.get("giay", 1)), "-i", P(K["video"]),
                    "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                    "-frames:v", "1", png], check=True)
    bg = Image.open(png).convert("RGB")
    bg = ImageEnhance.Contrast(ImageEnhance.Color(bg).enhance(1.2)).enhance(1.06)
    bg = bg.resize((int(W * 1.08), int(H * 1.08)), Image.LANCZOS).crop((40, 60, 40 + W, 60 + H)).convert("RGBA")
    g = Image.linear_gradient("L").resize((W, H)).point(lambda v: int(max(0, 110 * (1 - v / 255 * H / 1100))))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 255)); sh.putalpha(g)
    bg = Image.alpha_composite(bg, sh)  # tối nhẹ phía trên cho chữ nổi
    for e in K["the"]:
        im = kieu.the(e)
        bg.alpha_composite(im, (int(e.get("x", 540) - im.width / 2), int(e.get("y", 600) - im.height / 2)))
    bg.convert("RGB").save(P(K["ra"]), quality=95)
    print("Xong:", P(K["ra"]))


if __name__ == "__main__":
    main()

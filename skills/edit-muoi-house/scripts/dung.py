#!/usr/bin/env python3
"""Dựng video TikTok kiểu Muối House từ một file kế hoạch JSON.

Dùng:
  python dung.py <ke_hoach.json>                 # dựng ra mp4
  python dung.py <ke_hoach.json> --khung 1.0 4.9  # dựng + lưu ảnh kiểm tra ở các giây đó
  python dung.py <ke_hoach.json> --moc            # chỉ in mốc giây từng đoạn (sau khi cắt + tăng tốc)

Đường dẫn trong kế hoạch tính từ thư mục chứa file kế hoạch.

=== Định dạng kế hoạch ===
{
 "ra": "Ten_video_v1.mp4",
 "toc_do": 1.1,                     # nói nhanh hơn (1.0–1.15). Hình + tiếng cùng nhanh.
 "doan": [                          # các đoạn giữ lại, theo thứ tự phát
   {"video":"px/IMG_9731.mov","tu":0,"den":2.4,
    "tieng":{"video":"px/IMG_9730.mov","tu":4.76}},   # (tuỳ chọn) lấy tiếng chỗ khác đè lên hình
   {"video":"px/IMG_9730.mov","tu":0.0,"den":1.3}
 ],
 "chop": [1, 12],                   # chớp trắng ở đầu các đoạn này (chuyển cảnh lớn)
 "phu_de": [ {"doan":1,"tu":0.0,"den":1.28,"chu":"Mua phô mai viên không vậy đó hả?","nhan":["phô","mai","viên"]} ],
             # tu/den = giây trong VIDEO GỐC của đoạn đó (lấy từ chep_loi.py)
 "the": [  # thẻ chữ/emoji hiệu ứng
   {"vao":{"doan":2,"giay":3.66}, "ra":{"doan":3}, "x":540, "y":800,
    "hieu_ung":"slam",              # pop | slam | spin | sub
    "lac":0,                        # lắc lư nhẹ (độ)
    "am":"boom",                    # tiếng hiệu ứng lúc vào: pop ding whoosh boom sparkle
    "rung":{"dai":0.45,"manh":22},  # rung khung hình lúc vào
    "hang":true, "dong":[{"chu":"3","co":230,"mau":"cam","nghieng":-6},{"chu":"PHẦN!!","co":150,"nghieng":-6}]}
 ],
 "am": [ {"ten":"whoosh","vao":{"doan":3,"cong":-0.1}} ],
 "nhac": {"file":"nhac.mp3","db":-24}      # (tuỳ chọn) nhạc nền, nhỏ hơn giọng
}
Mốc thời gian (vao/ra) viết được nhiều kiểu:
  4.87                       giây trên video thành phẩm
  {"doan":2}                 lúc đoạn 2 bắt đầu      {"doan":2,"cuoi":true} lúc đoạn 2 hết
  {"doan":2,"giay":3.66}     đúng lúc giây 3.66 của video gốc trong đoạn 2 (khớp lời nói)
  "het"                      hết video
  thêm "cong":0.2            cộng/trừ giây
"""
import json, os, sys, math, subprocess, tempfile, shutil
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kieu

W, H, FPS = 1080, 1920, 30


# ---------------- âm hiệu ứng (tự tạo, không cần tải) ----------------
def tao_sfx(thu_muc):
    import wave
    sr = 48000
    rng = np.random.default_rng(1)

    def env(n, a=0.003, r=0.1):
        t = np.arange(n) / sr
        return np.minimum(1, t / a) * np.exp(-t / r)

    def tone(fs, dur, r):
        n = int(dur * sr); t = np.arange(n) / sr
        return sum(np.sin(2 * np.pi * f * t) * g for f, g in fs) * env(n, 0.002, r)

    def sweep(f0, k, f1, dur, r):
        n = int(dur * sr); t = np.arange(n) / sr
        return np.sin(2 * np.pi * np.cumsum(f0 * np.exp(-t * k) + f1) / sr) * env(n, 0.002, r)

    def whoosh():
        n = int(.45 * sr); x = rng.standard_normal(n)
        X = np.fft.rfft(x); fr = np.fft.rfftfreq(n, 1 / sr); X *= np.exp(-((fr - 2500) / 1800) ** 2)
        y = np.fft.irfft(X, n); t = np.arange(n) / sr
        return y / np.abs(y).max() * np.sin(np.pi * np.minimum(t / .45, 1)) ** 2

    def sparkle():
        out = np.zeros(int(.7 * sr))
        for i, f in enumerate([2093, 2637, 3136, 4186]):
            s = tone([(f, 1)], .35, .08); o = int(i * .07 * sr); out[o:o + len(s)] += s
        return out

    sfx = {"pop": sweep(900, 25, 300, .12, .03), "ding": tone([(1568, 1), (2349, .5), (3136, .3)], .9, .25),
           "whoosh": whoosh(), "boom": sweep(120, 6, 40, .6, .18), "sparkle": sparkle()}
    os.makedirs(thu_muc, exist_ok=True)
    for k, y in sfx.items():
        y = (y / np.abs(y).max() * 0.9 * 32767).astype(np.int16)
        with wave.open(os.path.join(thu_muc, k + ".wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(y.tobytes())


SFX_DB = {"pop": -17, "ding": -19, "whoosh": -18, "boom": -14, "sparkle": -20}  # dưới giọng (-14 LUFS)


# ---------------- hoạt cảnh ----------------
def ease_back(x):
    c1 = 1.9; c3 = c1 + 1; x = min(max(x, 0), 1)
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def trang_thai(e, t):
    dt = t - e["t0"]; s = 1; a = 1; rot = 0; dy = 0; hu = e["hu"]
    if hu in ("pop", "spin"):
        s = ease_back(dt / 0.28)
    if hu == "spin":
        rot = (1 - min(dt / 0.3, 1)) * -40 + math.sin(t * 4) * 6
    if hu == "slam":
        x = min(dt / 0.18, 1)
        s = 2.2 - 1.2 * x if x < 1 else 1 + 0.06 * math.exp(-(dt - .18) * 12) * math.cos((dt - .18) * 40)
        a = min(dt / 0.1, 1)
    if hu == "sub":
        s = 0.85 + 0.15 * ease_back(dt / 0.18); a = min(dt / 0.08, 1)
    if e["lac"]:
        rot += math.sin(t * 5) * e["lac"]
    if hu != "sub":
        dy = math.sin(t * 3 + e["x"]) * 4  # nhấp nhô nhẹ cho sống động
    if e["mo"]:
        a *= min(1, max(0, (e["t1"] - t) / 0.12))
    return max(s, 0.01), a, rot, dy


# ---------------- hiệu ứng WOW khi show món ----------------
def wow_tia():
    """Tia sáng vàng (sunburst) 2400x2400, giữa có lỗ để không che món."""
    from PIL import ImageDraw, ImageFilter
    N = 3900; c = N / 2
    im = Image.new("L", (N, N)); d = ImageDraw.Draw(im)
    for i in range(18):
        a = i * 2 * math.pi / 18; b = 0.07
        d.polygon([(c, c), (c + N * math.cos(a - b), c + N * math.sin(a - b)),
                   (c + N * math.cos(a + b), c + N * math.sin(a + b))], fill=255)
    im = im.filter(ImageFilter.GaussianBlur(14))
    yy, xx = np.mgrid[0:N, 0:N]; rr = np.hypot(xx - c, yy - c)
    fall = np.clip((rr - 150) / 250, 0, 1) * np.clip(1 - (rr - 400) / 900, 0, 1)
    return (np.asarray(im, np.float32) / 255 * fall)


def wow_sao(cx, cy, r):
    rng = np.random.default_rng(7); out = []
    for i in range(14):
        a = i * 2 * math.pi / 14 + rng.uniform(-0.2, 0.2); rr = rng.uniform(r * 0.9, r * 1.8)
        out.append((cx + rr * math.cos(a), cy + rr * math.sin(a) * 1.1, rng.uniform(34, 70), rng.uniform(0, 1.4)))
    return out


def ngoi_sao(size):
    from PIL import ImageDraw, ImageFilter
    s = int(size * 2); im = Image.new("RGBA", (s, s)); d = ImageDraw.Draw(im); c = s / 2
    pts = []
    for i in range(8):
        a = i * math.pi / 4 - math.pi / 2; rr = c if i % 2 == 0 else c * 0.18
        pts.append((c + rr * math.cos(a), c + rr * math.sin(a)))
    d.polygon(pts, fill=(255, 250, 220, 255))
    glow = im.filter(ImageFilter.GaussianBlur(size / 6))
    return Image.alpha_composite(glow, im)


_sao_cache = {}


def ve_wow(fr, w, t, tia):
    from PIL import ImageEnhance, ImageChops
    d, r = t - w["t0"], w["t1"] - t
    k = min(1, d / 0.25, r / 0.2)
    # 1) món tươi + sáng hơn
    fr = ImageEnhance.Brightness(ImageEnhance.Color(fr).enhance(1 + 0.3 * k)).enhance(1 + 0.07 * k)
    a = np.asarray(fr, np.float32)
    # 2) viền tối (spotlight vào món)
    yy, xx = np.ogrid[0:H, 0:W]
    rr = np.hypot((xx - w["x"]) / 1.0, (yy - w["y"]) / 1.25)
    vig = 1 - 0.45 * k * np.clip((rr - 380) / 700, 0, 1)
    # 3) tia sáng xoay + quầng sáng vàng (cộng kiểu screen)
    N = tia.shape[0]; ang = d * 25
    rot = np.asarray(Image.fromarray((tia * 255).astype(np.uint8)).rotate(ang, resample=Image.BILINEAR), np.float32) / 255
    x0, y0 = int(N / 2 - w["x"]), int(N / 2 - w["y"])
    ray = rot[y0:y0 + H, x0:x0 + W]
    glow = np.exp(-(rr / (w["r"] * 1.6)) ** 2)
    light = np.clip(0.75 * ray + 0.45 * glow, 0, 1)[..., None] * k * (0.85 + 0.15 * math.sin(d * 9))
    gold = np.array([255, 214, 120], np.float32)
    a = a * vig[..., None]
    a = 255 - (255 - a) * (1 - light * gold / 255)
    fr = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    # 4) sao lấp lánh quanh món
    fr = fr.convert("RGBA")
    for sx, sy, sz, ph in w["sao"]:
        p = (d * 3.2 + ph) % 1.4
        if p > 1: continue
        sc = math.sin(p * math.pi) * k
        if sc < 0.08: continue
        key = int(sz * sc)
        if key < 6: continue
        if key not in _sao_cache: _sao_cache[key] = ngoi_sao(key)
        im = _sao_cache[key].rotate(d * 90 + ph * 100, resample=Image.BILINEAR)
        fr.alpha_composite(im, (int(sx - im.width / 2), int(sy - im.height / 2)))
    return fr.convert("RGB")


def main():
    args = sys.argv[1:]
    kh_path = os.path.abspath(args[0])
    goc = os.path.dirname(kh_path)
    P = lambda p: p if os.path.isabs(p) else os.path.join(goc, p)
    KH = json.load(open(kh_path))
    SP = float(KH.get("toc_do", 1.1))
    doan = KH["doan"]

    # mốc đoạn trên video thành phẩm
    sp = lambda d: float(d.get("toc_do", SP))   # mỗi đoạn có thể có tốc độ riêng (quay chậm)
    mk = []; t = 0
    for d in doan:
        mk.append(t); t += (d["den"] - d["tu"]) / sp(d)
    TOT = t

    def T(v):
        if v == "het":
            return TOT
        if isinstance(v, (int, float)):
            return float(v)
        k = v["doan"]; d = doan[k]
        if v.get("cuoi"):
            x = mk[k] + (d["den"] - d["tu"]) / sp(d)
        elif "giay" in v:
            base = d["tieng"]["tu"] if "tieng" in d and v.get("theo_tieng") else d["tu"]
            x = mk[k] + (v["giay"] - base) / sp(d)
        else:
            x = mk[k]
        return x + v.get("cong", 0)

    if "--moc" in args:
        for k, d in enumerate(doan):
            print(f"đoạn {k:2d}: {mk[k]:6.2f}s → {mk[k] + (d['den'] - d['tu']) / sp(d):6.2f}s  ({os.path.basename(d['video'])} {d['tu']}–{d['den']})")
        print(f"tổng {TOT:.2f}s"); return
    khung = []
    if "--khung" in args:
        khung = [float(x) for x in args[args.index("--khung") + 1:]]

    tmp = tempfile.mkdtemp(prefix="muoi_")
    # 1) nền: cắt + nối + tăng tốc + màu + làm sạch giọng
    files = []
    for d in doan:
        for f in [d["video"]] + ([d["tieng"]["video"]] if "tieng" in d else []):
            if P(f) not in files: files.append(P(f))
    idx = {f: i for i, f in enumerate(files)}
    fc = []; outs = []
    for k, d in enumerate(doan):
        i = idx[P(d["video"])]; L = d["den"] - d["tu"]; s_ = sp(d)
        fc.append(f"[{i}:v:0]trim={d['tu']}:{d['den']},setpts=(PTS-STARTPTS)/{s_},"
                  f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv420p[v{k}]")
        if "tieng" in d:
            ai, a0 = idx[P(d["tieng"]["video"])], d["tieng"]["tu"]
        else:
            ai, a0 = i, d["tu"]
        fc.append(f"[{ai}:a:0]atrim={a0}:{a0 + L},asetpts=PTS-STARTPTS,atempo={s_},volume={d.get('am_luong', 1)},"
                  f"aformat=sample_rates=48000:channel_layouts=mono[a{k}]")
        outs.append(f"[v{k}][a{k}]")
    fc.append("".join(outs) + f"concat=n={len(doan)}:v=1:a=1[vc][ac]")
    fc.append("[vc]fps=30,eq=saturation=1.18:contrast=1.06:brightness=0.01,unsharp=5:5:0.6[vo]")
    fc.append("[ac]highpass=f=90,afftdn=nf=-28,equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=1.2:g=4,"
              "acompressor=threshold=-22dB:ratio=3.5:attack=5:release=80:makeup=4,loudnorm=I=-14:TP=-1.5:LRA=7[ao]")
    base = os.path.join(tmp, "base.mov")
    subprocess.run(["ffmpeg", "-v", "error", "-y"] + sum([["-i", f] for f in files], []) +
                   ["-filter_complex", ";".join(fc), "-map", "[vo]", "-map", "[ao]", "-c:v", "libx264", "-preset",
                    "fast", "-crf", "16", "-c:a", "pcm_s16le", base], check=True)

    # 2) lớp chữ
    L = []; SFX = []; RUNG = []
    for s in KH.get("phu_de", []):
        k = s["doan"]
        L.append(dict(img=kieu.phu_de(s["chu"], s.get("nhan", []), s.get("co", 70)),
                      t0=T({"doan": k, "giay": s["tu"], "theo_tieng": True}),
                      t1=T({"doan": k, "giay": s["den"], "theo_tieng": True}) + 0.05,
                      x=540, y=s.get("y", 1330), hu="sub", lac=0, mo=True))
    for e in KH.get("the", []):
        t0 = T(e["vao"]); t1 = T(e.get("ra", "het"))
        L.append(dict(img=kieu.the(e), t0=t0, t1=t1, x=e.get("x", 540), y=e.get("y", 600),
                      hu=e.get("hieu_ung", "pop"), lac=e.get("lac", 0), mo=e.get("mo_ra", True)))
        if e.get("am"): SFX.append((e["am"], t0))
        if e.get("rung"): RUNG.append((t0, e["rung"].get("dai", 0.4), e["rung"].get("manh", 18)))
    for a in KH.get("am", []):
        SFX.append((a["ten"], T(a["vao"])))
    CHOP = [mk[k] for k in KH.get("chop", [])]
    WOW = []
    for w in KH.get("wow", []):
        a0, a1 = T(w["vao"]), T(w.get("ra", "het"))
        WOW.append(dict(t0=a0, t1=a1, x=w.get("x", 540), y=w.get("y", 1000), z=w.get("zoom", 1.22),
                        r=w.get("ban_kinh", 260), sao=wow_sao(w.get("x", 540), w.get("y", 1000), w.get("ban_kinh", 260))))
        CHOP.append(a0)
        SFX += [("whoosh", a0 - 0.12), ("sparkle", a0), ("ding", a0 + 0.05)]
    TIA = wow_tia() if WOW else None
    ZC = KH.get("zoom_cat", 0.09); DC = KH.get("day_cham", 0.05)

    def cam(t):
        z = 1.0; sx = sy = 0
        for m in mk[1:]:
            d = t - m
            if 0 <= d < 0.3: z += ZC * (1 - d / 0.3) ** 2      # giật zoom ở mỗi lần cắt
        seg = max(i for i, m in enumerate(mk) if m <= t + 1e-6)
        nxt = mk[seg + 1] if seg + 1 < len(mk) else TOT
        z += DC * (t - mk[seg]) / max(nxt - mk[seg], 1e-3)    # đẩy chậm trong đoạn
        ax, ay = W / 2, H / 2
        for w in WOW:
            if w["t0"] <= t < w["t1"]:
                d, r = t - w["t0"], w["t1"] - t
                k = min(1, d / 0.35, r / 0.25); k = k * k * (3 - 2 * k)
                zw = 1 + (w["z"] - 1) * k + 0.03 * d          # zoom vào ly + tiếp tục đẩy chậm
                z *= zw; ax, ay = w["x"], w["y"]
        for st, dur, amp in RUNG:
            d = t - st
            if 0 <= d < dur:
                k = amp * (1 - d / dur); sx += k * math.sin(d * 90); sy += k * math.cos(d * 70)
        return z, sx, sy, ax, ay

    vid = os.path.join(tmp, "vid.mp4")
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", base, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", "30", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                            "-pix_fmt", "yuv420p", vid], stdin=subprocess.PIPE)
    ra = P(KH["ra"]); os.makedirs(os.path.dirname(ra) or ".", exist_ok=True)
    n = 0; trang = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    while True:
        buf = dec.stdout.read(W * H * 3)
        if len(buf) < W * H * 3: break
        t = n / FPS; n += 1
        fr = Image.frombytes("RGB", (W, H), buf)
        z, sx, sy, ax, ay = cam(t)
        if z > 1.001 or sx or sy:
            cw, ch = W / z, H / z
            x0 = min(max(ax - ax / z + sx, 0), W - cw); y0 = min(max(ay - ay / z + sy, 0), H - ch)  # giữ điểm neo đứng yên
            fr = fr.transform((W, H), Image.EXTENT, (x0, y0, x0 + cw, y0 + ch), Image.BILINEAR)
        for w in WOW:
            if w["t0"] <= t < w["t1"]:
                fr = ve_wow(fr, w, t, TIA)
        fr = fr.convert("RGBA")
        for e in L:
            if e["t0"] <= t < e["t1"]:
                s, a, rot, dy = trang_thai(e, t); im = e["img"]
                if s != 1: im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BILINEAR)
                if rot: im = im.rotate(rot, resample=Image.BILINEAR, expand=True)
                if a < 1:
                    im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
                fr.alpha_composite(im, (int(e["x"] - im.width / 2), int(e["y"] + dy - im.height / 2)))
        for c in CHOP:
            d = t - c
            if -0.03 <= d < 0.15:
                fr = Image.blend(fr, trang, max(0, min(0.85, 1 - abs(d - 0.02) / 0.13)))
        out = fr.convert("RGB")
        for x in khung:
            if abs(t - x) < 0.5 / FPS:
                out.save(os.path.splitext(ra)[0] + f"_khung_{x:.2f}.jpg", quality=85)
        enc.stdin.write(out.tobytes())
    enc.stdin.close(); enc.wait()

    # 3) trộn tiếng: giọng + hiệu ứng (+ nhạc)
    sd = os.path.join(tmp, "sfx"); tao_sfx(sd)
    inp = ["-i", base]; fc = []; labs = []
    for k, (ten, t0) in enumerate(SFX):
        inp += ["-i", os.path.join(sd, ten + ".wav")]; ms = int(max(t0, 0) * 1000)
        fc.append(f"[{k + 1}:a]volume={SFX_DB[ten]}dB,adelay={ms}|{ms},aformat=channel_layouts=stereo:sample_rates=48000[s{k}]")
        labs.append(f"[s{k}]")
    if KH.get("nhac"):
        j = len(SFX) + 1; inp += ["-stream_loop", "-1", "-i", P(KH["nhac"]["file"])]
        fc.append(f"[{j}:a]volume={KH['nhac'].get('db', -24)}dB,afade=t=in:d=1,atrim=0:{TOT},"
                  f"afade=t=out:st={max(TOT - 1, 0)}:d=1,aformat=channel_layouts=stereo:sample_rates=48000[nh]")
        labs.append("[nh]")
    fc.append("[0:a]aformat=channel_layouts=stereo:sample_rates=48000[v]")
    fc.append("[v]" + "".join(labs) + f"amix=inputs={len(labs) + 1}:normalize=0:duration=first,alimiter=limit=0.95[a]")
    mix = os.path.join(tmp, "mix.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y"] + inp + ["-filter_complex", ";".join(fc), "-map", "[a]", mix], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", ra], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"Xong: {ra}  ({TOT:.1f}s, {n} khung)")
    for k, m in enumerate(mk): print(f"  đoạn {k}: {m:.2f}s")


if __name__ == "__main__":
    main()

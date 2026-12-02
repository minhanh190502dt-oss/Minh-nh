# -*- coding: utf-8 -*-
"""Dựng hình phim tư liệu 1920x1080 @25fps.

Ảnh tùy chọn (đặt trong thư mục assets/, chấp nhận .jpg/.jpeg/.png):
  kiem_sat_vien   – ảnh Kiểm sát viên cho CẢNH 5 (hiển thị nguyên vẹn, không cắt mặt, không chỉnh sửa)
  bac_ho_chan_dung – chân dung Chủ tịch Hồ Chí Minh (cảnh 1 và cảnh 6)
  nguyen_ai_quoc  – ảnh tư liệu Nguyễn Ái Quốc thời kỳ ở Pháp (cảnh 3)
Nếu thiếu ảnh, phim dùng khung thay thế/thẻ chữ trang trọng.
"""
import json, math, os, sys, glob, functools, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

ROOT = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(ROOT, "build")
ASSETS = os.path.join(ROOT, "assets")
FD = os.path.join(ROOT, "fonts")
W, H, FPS = 1920, 1080, 25
sys.path.insert(0, ROOT)
from script_data import SCENES, TITLE, SUBTITLE, UNIT, CLOSING

GOLD = (232, 196, 110)
GOLD2 = (255, 222, 140)
CYAN = (90, 220, 255)
WHITE = (245, 245, 240)
INK = (40, 30, 22)
PAPER = (226, 210, 178)

# ----------------------------------------------------------------- utilities
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x

def sm(x):
    x = clamp(x); return x * x * (3 - 2 * x)

def seg(t, a, b):
    return sm((t - a) / max(1e-6, b - a))

def win(t, a, b, fi=0.6, fo=0.6):
    return min(seg(t, a, a + fi), 1 - seg(t, b - fo, b))

@functools.lru_cache(None)
def F(name, size, wght=None):
    path = os.path.join(FD, name)
    f = ImageFont.truetype(path, size)
    if wght is not None:
        try:
            axes = f.get_variation_axes()
            vals = [wght if a.get("name", b"") in (b"Weight", "Weight") else a["default"] for a in axes]
            if len(axes) == 1:
                vals = [wght]
            f.set_variation_by_axes(vals)
        except Exception:
            pass
    return f

def SERIF(s, w=700): return F("Playfair.ttf", s, w)
def SERIF_I(s, w=500): return F("PlayfairItalic.ttf", s, w)
def NOTO(s, w=500): return F("NotoSerif.ttf", s, w)
def SANS(s): return F("BeVietnamPro-Regular.ttf", s)
def SANS_M(s): return F("BeVietnamPro-Medium.ttf", s)
def SANS_B(s): return F("BeVietnamPro-Bold.ttf", s)
def OLD(s): return F("OldStandard-Regular.ttf", s)
def OLD_B(s): return F("OldStandard-Bold.ttf", s)
def MONO(s): return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", s)
def DEJ(s): return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", s)

_dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
_tl_cache = {}

def text_layer(text, font, fill=WHITE, spacing=None, align="center", stroke=0, stroke_fill=(0, 0, 0), pad=6, glow=0, glow_color=None):
    key = (text, id(font), fill, spacing, align, stroke, stroke_fill, glow, glow_color)
    if key in _tl_cache:
        return _tl_cache[key]
    spacing = spacing if spacing is not None else int(font.size * 0.35)
    pad = pad + glow * 3
    bb = _dummy.multiline_textbbox((0, 0), text, font=font, spacing=spacing, align=align, stroke_width=stroke)
    bb = [int(math.floor(bb[0])), int(math.floor(bb[1])), int(math.ceil(bb[2])), int(math.ceil(bb[3]))]
    w, h = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.multiline_text((pad - bb[0], pad - bb[1]), text, font=font, fill=fill, spacing=spacing, align=align,
                     stroke_width=stroke, stroke_fill=stroke_fill)
    if glow:
        g = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        gc = glow_color or fill
        gd.multiline_text((pad - bb[0], pad - bb[1]), text, font=font, fill=gc, spacing=spacing, align=align, stroke_width=stroke + 2)
        g = g.filter(ImageFilter.GaussianBlur(glow))
        g2 = Image.alpha_composite(g, g)
        lay = Image.alpha_composite(g2, lay)
    _tl_cache[key] = lay
    return lay

def with_alpha(layer, a):
    if a >= 0.999:
        return layer
    arr = np.array(layer)
    arr[..., 3] = (arr[..., 3].astype(np.float32) * a).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")

def put(canvas, layer, xy, anchor="mm", a=1.0, scale=1.0):
    if a <= 0.003:
        return
    if scale != 1.0:
        layer = layer.resize((max(1, int(layer.width * scale)), max(1, int(layer.height * scale))), Image.BICUBIC)
    x, y = xy
    if anchor[0] == "m": x -= layer.width / 2
    elif anchor[0] == "r": x -= layer.width
    if anchor[1] == "m": y -= layer.height / 2
    elif anchor[1] == "b": y -= layer.height
    x, y = int(round(x)), int(round(y))
    lay = with_alpha(layer, a)
    # cắt phần nằm ngoài khung
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(canvas.width, x + lay.width), min(canvas.height, y + lay.height)
    if x1 <= x0 or y1 <= y0:
        return
    lay = lay.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    canvas.alpha_composite(lay, (x0, y0))

def text(canvas, s, xy, font, fill=WHITE, anchor="mm", a=1.0, glow=0, glow_color=None, align="center", spacing=None, stroke=0, stroke_fill=(0, 0, 0), scale=1.0):
    put(canvas, text_layer(s, font, fill, spacing, align, stroke, stroke_fill, glow=glow, glow_color=glow_color), xy, anchor, a, scale)

def rgba(c, a=255):
    return (c[0], c[1], c[2], int(a))

def new_canvas(color=(0, 0, 0)):
    return Image.new("RGBA", (W, H), color + (255,))

def overlay(canvas):
    lay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    return lay, ImageDraw.Draw(lay)

def lerp(a, b, x):
    return a + (b - a) * x

def blend(a, b, x):
    if x <= 0: return a
    if x >= 1: return b
    return Image.blend(a.convert("RGB"), b.convert("RGB"), x).convert("RGBA")

def find_asset(name):
    for ext in ("jpg", "jpeg", "png", "JPG", "JPEG", "PNG", "webp"):
        p = os.path.join(ASSETS, f"{name}.{ext}")
        if os.path.exists(p):
            return p
    return None

# ---------------------------------------------------------- shared textures
@functools.lru_cache(None)
def grid_xy():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    return xx, yy

@functools.lru_cache(None)
def vignette(strength=0.75):
    xx, yy = grid_xy()
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    return np.clip(1 - strength * (r / 1.42) ** 2.2, 0, 1)[..., None].astype(np.float32)

@functools.lru_cache(None)
def grain_bank():
    rng = np.random.default_rng(7)
    out = []
    for _ in range(10):
        g = rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32)
        g = np.array(Image.fromarray(((g * 40) + 128).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32) - 128
        out.append(g[..., None])
    return out

def archival(img, t, strength=1.0, tint=(1.06, 0.97, 0.80), fi=0):
    """Hiệu ứng phim tư liệu cũ: đơn sắc sepia, hạt nhiễu, nháy sáng, vết xước, rung khung."""
    arr = np.asarray(img.convert("RGB"), np.float32)
    gray = arr @ np.array([0.299, 0.587, 0.114], np.float32)
    gray = gray[..., None]
    sep = gray * np.array(tint, np.float32)
    out = arr * (1 - strength) + sep * strength
    frame = int(t * FPS)
    rnd = np.random.default_rng(frame * 31 + fi)
    flick = 1 + 0.035 * strength * math.sin(t * 23.0) * math.sin(t * 7.3) + 0.02 * strength * (rnd.random() - 0.5)
    out = out * flick
    out = out + grain_bank()[frame % 10] * (0.38 * strength)
    out = out * vignette(0.85)
    img2 = Image.fromarray(out.clip(0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img2)
    if strength > 0.3:
        for _ in range(rnd.integers(0, 3)):
            x = int(rnd.random() * W)
            c = int(150 + rnd.random() * 80)
            d.line([(x, 0), (x + rnd.integers(-6, 6), H)], fill=(c, c - 10, c - 30), width=1)
        if rnd.random() < 0.15:
            x, y = rnd.random() * W, rnd.random() * H
            r = rnd.random() * 3 + 1
            d.ellipse([x - r, y - r, x + r, y + r], fill=(20, 15, 10))
        if rnd.random() < 0.06:  # rung khung nhẹ
            img2 = img2.transform(img2.size, Image.AFFINE, (1, 0, 0, 0, 1, rnd.integers(-3, 3)))
    return img2.convert("RGBA")

@functools.lru_cache(None)
def paper_texture(w=W, h=H, base=PAPER, seed=3, dark_edges=True):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, (h // 8, w // 8)).astype(np.float32)
    n = np.array(Image.fromarray(((n * 30) + 128).clip(0, 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) - 128
    fine = rng.normal(0, 6, (h, w)).astype(np.float32)
    arr = np.array(base, np.float32)[None, None, :] + (n * 0.35 + fine)[..., None]
    if dark_edges:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
        arr *= np.clip(1.08 - 0.32 * r ** 2, 0.5, 1.1)[..., None]
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")

@functools.lru_cache(None)
def gradient_bg(top, bottom, w=W, h=H):
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    arr = np.array(top, np.float32) * (1 - t) + np.array(bottom, np.float32) * t
    arr = np.repeat(arr, w, axis=1)
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")

@functools.lru_cache(None)
def radial_glow(r, color, power=2.0):
    s = 2 * r
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    d = np.sqrt((xx - r) ** 2 + (yy - r) ** 2) / r
    a = np.clip(1 - d, 0, 1) ** power
    arr = np.zeros((s, s, 4), np.uint8)
    arr[..., :3] = color
    arr[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")

def zoom(img, z, cx=0.5, cy=0.5):
    """Ken Burns: phóng to z lần quanh tâm (cx,cy) tỷ lệ."""
    if z <= 1.0005:
        return img
    w, h = img.size
    cw, ch = w / z, h / z
    x0 = clamp(cx * w - cw / 2, 0, w - cw)
    y0 = clamp(cy * h - ch / 2, 0, h - ch)
    return img.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))

def tag(canvas, s="HÌNH ẢNH TÁI HIỆN", a=1.0):
    text(canvas, s, (W - 60, 52), SANS_M(20), (235, 225, 200), anchor="rm", a=0.75 * a)

def date_card(canvas, big, small, a, x=150, y=820):
    if a <= 0: return
    lay, d = overlay(canvas)
    d.line([(x, y - 70), (x + 520 * a, y - 70)], fill=rgba(GOLD, 220 * a), width=3)
    canvas.alpha_composite(lay)
    text(canvas, big, (x, y - 50), SERIF(64, 700), GOLD2, anchor="lt", a=a, glow=4, glow_color=(0, 0, 0))
    text(canvas, small, (x, y + 34), NOTO(34, 500), WHITE, anchor="lt", a=a, glow=4, glow_color=(0, 0, 0))

def chapter(canvas, t, roman, name, start=0.5, end=5.0):
    a = win(t, start, end, 0.8, 0.8)
    if a <= 0: return
    lay, d = overlay(canvas)
    x, y = 80, 70
    d.rectangle([x, y, x + 6, y + 92], fill=rgba(GOLD, 230 * a))
    canvas.alpha_composite(lay)
    text(canvas, f"PHẦN {roman}", (x + 26, y + 2), SANS_B(26), GOLD2, anchor="lt", a=a, glow=3, glow_color=(0, 0, 0))
    text(canvas, name.upper(), (x + 26, y + 40), SANS_B(40), WHITE, anchor="lt", a=a, glow=4, glow_color=(0, 0, 0))

# ----------------------------------------------------------- digital stuff
@functools.lru_cache(None)
def digital_bg():
    base = gradient_bg((4, 14, 34), (2, 6, 16))
    lay, d = overlay(base)
    for x in range(0, W, 80):
        d.line([(x, 0), (x, H)], fill=(40, 120, 200, 22))
    for y in range(0, H, 80):
        d.line([(0, y), (W, y)], fill=(40, 120, 200, 22))
    out = Image.alpha_composite(base, lay)
    g = radial_glow(700, (20, 90, 160), 2.2)
    out.alpha_composite(with_alpha(g, 0.45), (W // 2 - 700, H // 2 - 700))
    return out

@functools.lru_cache(None)
def particles(n=260, seed=5):
    rng = np.random.default_rng(seed)
    return rng.random((n, 4))

def draw_particles(canvas, t, color=CYAN, n=200, speed=0.02, size=3, alpha=180, seed=5, up=False):
    P = particles(n, seed)
    lay, d = overlay(canvas)
    for i in range(n):
        x = (P[i, 0] + (0 if up else speed * t * (P[i, 2] - 0.5))) % 1 * W
        y = (P[i, 1] - (speed * t * (0.5 + P[i, 2]) if up else 0.0)) % 1 * H
        tw = 0.5 + 0.5 * math.sin(t * (1 + 2 * P[i, 3]) + i)
        r = size * (0.4 + P[i, 2])
        d.ellipse([x - r, y - r, x + r, y + r], fill=rgba(color, alpha * tw))
    canvas.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.8)))

@functools.lru_cache(None)
def sphere_points(n=1400):
    i = np.arange(n) + 0.5
    phi = np.arccos(1 - 2 * i / n)
    th = math.pi * (1 + 5 ** 0.5) * i
    return np.stack([np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)], 1).astype(np.float32)

def globe_proj(t, cx, cy, R, n=1400):
    P = sphere_points(n)
    a = t * 0.25
    ca, sa = math.cos(a), math.sin(a)
    x = P[:, 0] * ca + P[:, 2] * sa
    z = -P[:, 0] * sa + P[:, 2] * ca
    y = P[:, 1]
    tilt = 0.35
    y2 = y * math.cos(tilt) - z * math.sin(tilt)
    z2 = y * math.sin(tilt) + z * math.cos(tilt)
    return cx + x * R, cy - y2 * R, z2

def draw_globe(canvas, t, cx=W // 2, cy=H // 2, R=330, a=1.0, arcs=True):
    if a <= 0: return
    X, Y, Z = globe_proj(t, cx, cy, R)
    lay, d = overlay(canvas)
    g = radial_glow(int(R * 1.5), (30, 140, 230), 2.0)
    lay.alpha_composite(with_alpha(g, 0.5 * a), (int(cx - R * 1.5), int(cy - R * 1.5)))
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=rgba(CYAN, 70 * a), width=2)
    for x, y, z in zip(X, Y, Z):
        if z < -0.2:
            continue
        b = (z + 0.2) / 1.2
        r = 1.2 + 1.6 * b
        d.ellipse([x - r, y - r, x + r, y + r], fill=rgba(CYAN, (60 + 190 * b) * a))
    if arcs:
        idx = [(3, 400), (77, 900), (150, 1200), (600, 1000), (250, 700), (1300, 520), (820, 40)]
        P = sphere_points()
        for k, (i, j) in enumerate(idx):
            pts = []
            for s in np.linspace(0, 1, 40):
                v = P[i] * (1 - s) + P[j] * s
                v = v / np.linalg.norm(v) * (1 + 0.35 * math.sin(math.pi * s))
                pts.append(v)
            pts = np.array(pts)
            aa = t * 0.25
            ca, sa = math.cos(aa), math.sin(aa)
            x = pts[:, 0] * ca + pts[:, 2] * sa
            z = -pts[:, 0] * sa + pts[:, 2] * ca
            y = pts[:, 1]
            y2 = y * math.cos(0.35) - z * math.sin(0.35)
            z2 = y * math.sin(0.35) + z * math.cos(0.35)
            sx, sy = cx + x * R, cy - y2 * R
            ph = (t * 0.45 + k * 0.17) % 1.0
            for q in range(39):
                if z2[q] < 0: continue
                head = 1 - min(1, abs(q / 39 - ph) * 6)
                col = (255, 210, 120) if head > 0.2 else CYAN
                d.line([(sx[q], sy[q]), (sx[q + 1], sy[q + 1])], fill=rgba(col, (90 + 160 * head) * a), width=2 if head < 0.2 else 4)
    canvas.alpha_composite(lay)

def hud_box(canvas, x, y, w, h, a=1.0, title=None, color=CYAN):
    lay, d = overlay(canvas)
    d.rounded_rectangle([x, y, x + w, y + h], 14, fill=(8, 30, 60, int(170 * a)), outline=rgba(color, 200 * a), width=2)
    c = 22
    for (px, py, sx, sy) in [(x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)]:
        d.line([(px, py + sy * c), (px, py), (px + sx * c, py)], fill=rgba(color, 255 * a), width=4)
    canvas.alpha_composite(lay)
    if title:
        text(canvas, title, (x + 26, y + 22), SANS_B(28), color, anchor="lt", a=a)

def chip(canvas, s, xy, a=1.0, color=CYAN, font=None, anchor="mm"):
    font = font or SANS_M(30)
    tl = text_layer(s, font, WHITE)
    w, h = tl.width + 40, tl.height + 16
    x, y = xy
    if anchor == "mm": x, y = x - w / 2, y - h / 2
    lay, d = overlay(canvas)
    d.rounded_rectangle([x, y, x + w, y + h], h // 2, fill=(10, 40, 80, int(200 * a)), outline=rgba(color, 230 * a), width=2)
    canvas.alpha_composite(lay)
    put(canvas, tl, (x + w / 2, y + h / 2), "mm", a)

def neural_net(canvas, t, box, a=1.0):
    x0, y0, x1, y1 = box
    layers = [4, 7, 7, 5, 2]
    pos = []
    for i, n in enumerate(layers):
        x = x0 + (x1 - x0) * i / (len(layers) - 1)
        pos.append([(x, y0 + (y1 - y0) * (j + 0.5) / n) for j in range(n)])
    lay, d = overlay(canvas)
    for i in range(len(layers) - 1):
        for p in pos[i]:
            for q in pos[i + 1]:
                d.line([p, q], fill=rgba(CYAN, 45 * a), width=1)
    rng = np.random.default_rng(1)
    for k in range(60):
        i = k % (len(layers) - 1)
        p = pos[i][rng.integers(len(pos[i]))]; q = pos[i + 1][rng.integers(len(pos[i + 1]))]
        ph = (t * 0.8 + rng.random()) % 1.0
        x, y = lerp(p[0], q[0], ph), lerp(p[1], q[1], ph)
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=rgba(GOLD2, 230 * a))
    for i, col in enumerate(pos):
        for j, (x, y) in enumerate(col):
            pulse = 0.5 + 0.5 * math.sin(t * 3 + i + j)
            r = 13
            d.ellipse([x - r - 6, y - r - 6, x + r + 6, y + r + 6], fill=rgba(CYAN, 40 * pulse * a))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(10, 40, 80, int(255 * a)), outline=rgba(CYAN, 255 * a), width=3)
    canvas.alpha_composite(lay)

# ------------------------------------------------------------ archival plates
@functools.lru_cache(None)
def book_page_plate():
    """Trang sách/vở cũ đầy chữ (dùng cho cảnh đèn dầu và hiệu ứng tan thành điểm ảnh)."""
    img = paper_texture(W, H, (222, 204, 168), seed=11)
    d = ImageDraw.Draw(img)
    d.line([(W // 2, 60), (W // 2, H - 60)], fill=(120, 95, 60), width=3)
    lines_l = ["Học hỏi là một việc phải", "tiếp tục suốt đời.", "", "Học ở trường, học ở sách vở,",
               "học lẫn nhau và học nhân dân.", "", "la liberté — tự do", "l'égalité — bình đẳng",
               "le peuple — nhân dân", "la patrie — Tổ quốc", "le savoir — tri thức"]
    lines_r = ["apprendre — học", "lire — đọc", "écrire — viết", "corriger — sửa chữa",
               "travailler — làm việc", "", "Je lis chaque soir.", "J'écris des mots nouveaux.",
               "Je corrige mes fautes.", "J'apprends toujours.", ""]
    f = SERIF_I(50, 500)
    for i, s in enumerate(lines_l):
        d.text((150, 150 + i * 76), s, font=f, fill=(48, 34, 22))
    for i, s in enumerate(lines_r):
        d.text((W // 2 + 110, 150 + i * 76), s, font=f, fill=(48, 34, 22))
    return img

@functools.lru_cache(None)
def page_points(kind="book", n=5000):
    img = book_page_plate() if kind == "book" else paria_plate()
    g = np.asarray(img.convert("L"), np.float32)
    ys, xs = np.nonzero(g < 95)
    rng = np.random.default_rng(2)
    sel = rng.choice(len(xs), min(n, len(xs)), replace=False)
    return xs[sel].astype(np.float32), ys[sel].astype(np.float32)

def dissolve_to_globe(t, t0, kind="book", R=330):
    """Trang giấy tan thành điểm sáng bay về quả cầu số. t0 = thời điểm bắt đầu tan."""
    p = seg(t, t0, t0 + 3.6)
    plate = book_page_plate() if kind == "book" else paria_plate()
    bg = blend(archival(plate, t, 0.9), digital_bg(), sm(p * 1.4))
    if p <= 0:
        return bg
    xs, ys = page_points(kind)
    n = len(xs)
    X, Y, Z = globe_proj(t, W / 2, H / 2, R, n=n)
    rng = np.random.default_rng(9)
    delay = rng.random(n) * 0.35
    q = np.clip((p - delay) / 0.65, 0, 1)
    q = q * q * (3 - 2 * q)
    # bay theo đường cong
    mx, my = (xs + X) / 2 + (rng.random(n) - 0.5) * 300, (ys + Y) / 2 - 150
    px = (1 - q) ** 2 * xs + 2 * (1 - q) * q * mx + q ** 2 * X
    py = (1 - q) ** 2 * ys + 2 * (1 - q) * q * my + q ** 2 * Y
    arr = np.asarray(bg.convert("RGB"), np.float32).copy()
    col = (np.array([40, 30, 20], np.float32)[None] * (1 - q[:, None]) + np.array(CYAN, np.float32)[None] * q[:, None])
    vis = (Z > -0.2) | (q < 0.98)
    for dx in (0, 1):
        for dy in (0, 1):
            xi = np.clip(px.astype(int) + dx, 0, W - 1); yi = np.clip(py.astype(int) + dy, 0, H - 1)
            arr[yi[vis], xi[vis]] = col[vis]
    out = Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")
    if p > 0.85:
        draw_globe(out, t, R=R, a=seg(p, 0.85, 1.0))
    return out

@functools.lru_cache(None)
def lamp_book_plate():
    img = gradient_bg((40, 26, 14), (12, 8, 4)).copy()
    d = ImageDraw.Draw(img)
    # mặt bàn gỗ
    d.polygon([(0, 700), (W, 640), (W, H), (0, H)], fill=(70, 42, 20))
    for i in range(14):
        y = 660 + i * 30
        d.line([(0, y + 40), (W, y)], fill=(60, 36, 16), width=2)
    # sách mở
    pg = book_page_plate().resize((900, 506), Image.BICUBIC)
    book = Image.new("RGBA", (900, 506), (0, 0, 0, 0))
    book.paste(pg, (0, 0))
    book = book.transform((900, 506), Image.PERSPECTIVE, (1.05, 0.12, -40, 0, 1.25, -40, 0, 0.00022, 1), Image.BICUBIC)
    img.alpha_composite(book, (760, 560))
    return img

def lamp_scene(t, z=1.0):
    img = lamp_book_plate().copy()
    cx, cy = 520, 560
    fl = 1 + 0.06 * math.sin(t * 17) + 0.04 * math.sin(t * 29 + 1)
    g = radial_glow(620, (255, 170, 70), 1.6)
    img.alpha_composite(with_alpha(g, 0.55 * fl), (cx - 620, cy - 620 - 60))
    lay, d = overlay(img)
    # đế đèn
    d.ellipse([cx - 120, cy + 120, cx + 120, cy + 170], fill=(120, 85, 35, 255))
    d.polygon([(cx - 95, cy + 140), (cx + 95, cy + 140), (cx + 70, cy + 40), (cx - 70, cy + 40)], fill=(150, 105, 40, 255))
    d.ellipse([cx - 80, cy + 10, cx + 80, cy + 70], fill=(170, 125, 50, 255))
    # bóng thủy tinh
    d.ellipse([cx - 75, cy - 150, cx + 75, cy + 30], fill=(255, 240, 210, 50), outline=(255, 240, 220, 120), width=3)
    d.rectangle([cx - 35, cy - 260, cx + 35, cy - 120], fill=(255, 240, 210, 40), outline=(255, 240, 220, 110), width=3)
    # ngọn lửa
    sway = 6 * math.sin(t * 5.3) + 3 * math.sin(t * 11)
    hgt = 95 * fl
    d.polygon([(cx - 20, cy - 40), (cx + sway * 0.5, cy - 40 - hgt * 0.55), (cx + sway, cy - 40 - hgt), (cx + 20, cy - 40 - hgt * 0.4), (cx + 18, cy - 40)], fill=(255, 190, 70, 235))
    d.polygon([(cx - 9, cy - 42), (cx + sway * 0.6, cy - 40 - hgt * 0.65), (cx + 9, cy - 42)], fill=(255, 245, 200, 255))
    img.alpha_composite(lay)
    g2 = radial_glow(120, (255, 220, 140), 1.3)
    img.alpha_composite(with_alpha(g2, 0.8 * fl), (cx - 120, int(cy - 40 - hgt * 0.6 - 120)))
    return zoom(img, z, 0.5, 0.55)

def load_photo(name):
    p = find_asset(name)
    return Image.open(p).convert("RGB") if p else None

@functools.lru_cache(None)
def portrait_plate():
    """Chân dung Bác: dùng ảnh tư liệu nếu có; nếu không, thẻ tưởng niệm trang trọng."""
    ph = load_photo("bac_ho_chan_dung")
    img = paper_texture(W, H, (205, 186, 150), seed=21).copy()
    if ph is not None:
        ph = ImageOps.contain(ph, (int(W * 0.5), int(H * 0.86)))
        x, y = (W - ph.width) // 2, (H - ph.height) // 2
        d = ImageDraw.Draw(img)
        d.rectangle([x - 18, y - 18, x + ph.width + 18, y + ph.height + 18], fill=(60, 45, 30))
        img.paste(ph, (x, y))
        return img, True
    d = ImageDraw.Draw(img)
    d.rectangle([140, 90, W - 140, H - 90], outline=(110, 80, 40), width=4)
    d.rectangle([160, 110, W - 160, H - 110], outline=(110, 80, 40), width=1)
    # ngôi sao
    cx, cy, r = W // 2, 250, 70
    pts = []
    for k in range(10):
        ang = -math.pi / 2 + k * math.pi / 5
        rr = r if k % 2 == 0 else r * 0.4
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    d.polygon(pts, fill=(120, 60, 30))
    for s, y, f in [("CHỦ TỊCH HỒ CHÍ MINH", 430, SERIF(96, 800)), ("1890 – 1969", 540, NOTO(46, 500)),
                    ("“Học hỏi là một việc phải tiếp tục suốt đời.”", 700, SERIF_I(62, 500)),
                    ("— Hồ Chí Minh", 800, NOTO(40, 500))]:
        d.text((W // 2, y), s, font=f, fill=(55, 38, 24), anchor="mm")
    return img, False

@functools.lru_cache(None)
def nguyen_ai_quoc_photo():
    return load_photo("nguyen_ai_quoc")

@functools.lru_cache(None)
def harbor_plate():
    img = gradient_bg((200, 200, 195), (150, 150, 145)).copy()
    d = ImageDraw.Draw(img)
    # bờ xa
    d.polygon([(0, 600), (300, 585), (520, 595), (700, 580), (W, 600), (W, 620), (0, 620)], fill=(110, 110, 105))
    # bến cảng bên trái (gợi tòa nhà Nhà Rồng)
    d.rectangle([0, 470, 360, 640], fill=(85, 85, 80))
    d.polygon([(-20, 480), (180, 400), (380, 480)], fill=(70, 70, 66))
    for i in range(6):
        d.rectangle([20 + i * 55, 520, 50 + i * 55, 570], fill=(150, 150, 140))
    d.rectangle([150, 360, 210, 410], fill=(80, 80, 75))
    # mặt nước
    d.rectangle([0, 620, W, H], fill=(120, 122, 120))
    return img

def ship_scene(t, L):
    img = harbor_plate().copy()
    lay, d = overlay(img)
    for i in range(30):
        y = 640 + i * 16
        off = (t * 30 * (1 + i * 0.05)) % 120
        for x in range(-120, W + 120, 120):
            d.arc([x + off, y, x + off + 80, y + 10], 200, 340, fill=(90 + i * 2, 92 + i * 2, 90 + i * 2, 160), width=2)
    img.alpha_composite(lay)
    lay, d = overlay(img)
    sx = 560 + t * 22
    sy = 655 + 4 * math.sin(t * 1.3)
    k = 1.0
    hull = [(sx - 330, sy - 60), (sx + 380, sy - 60), (sx + 330, sy + 20), (sx - 300, sy + 20)]
    d.polygon(hull, fill=(30, 30, 30, 255))
    d.rectangle([sx - 220, sy - 110, sx + 210, sy - 60], fill=(220, 220, 212, 255))
    d.rectangle([sx - 140, sy - 145, sx + 90, sy - 110], fill=(205, 205, 198, 255))
    for i in range(12):
        d.ellipse([sx - 200 + i * 34, sy - 95, sx - 190 + i * 34, sy - 85], fill=(60, 60, 60, 255))
    d.rectangle([sx - 40, sy - 235, sx + 20, sy - 145], fill=(40, 40, 40, 255))
    d.line([(sx - 260, sy - 60), (sx - 250, sy - 330)], fill=(40, 40, 40, 255), width=6)
    d.line([(sx + 250, sy - 60), (sx + 240, sy - 310)], fill=(40, 40, 40, 255), width=6)
    d.line([(sx - 250, sy - 330), (sx + 240, sy - 310)], fill=(40, 40, 40, 200), width=2)
    d.line([(sx - 250, sy - 330), (sx - 330, sy - 60)], fill=(40, 40, 40, 200), width=2)
    d.line([(sx + 240, sy - 310), (sx + 380, sy - 60)], fill=(40, 40, 40, 200), width=2)
    img.alpha_composite(lay)
    # khói
    lay, d = overlay(img)
    for i in range(14):
        age = (t * 0.35 + i / 14) % 1
        x = sx - 10 - age * 420
        y = sy - 250 - age * 160
        r = 25 + age * 90
        d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=(70, 70, 70, int(120 * (1 - age))))
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(10)))
    img = zoom(img, 1.0 + 0.01 * t, 0.5, 0.6)
    img = archival(img, t, 1.0, tint=(1.0, 0.98, 0.92))
    tag(img)
    date_card(img, "05 · 6 · 1911", "Bến Nhà Rồng – Sài Gòn", win(t, 1.5, L[1] - 0.6, 1.0, 0.8))
    return img

@functools.lru_cache(None)
def land_polys():
    gj = json.load(open(os.path.join(ASSETS, "ne_110m_land.geojson")))
    polys = []
    for f in gj["features"]:
        g = f["geometry"]
        rings = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for poly in rings:
            polys.append(poly[0])
    return polys

LON0, LON1, LAT0, LAT1 = -12.0, 118.0, -8.0, 56.0
def geo(lon, lat):
    x = 60 + (lon - LON0) / (LON1 - LON0) * (W - 120)
    y = 60 + (LAT1 - lat) / (LAT1 - LAT0) * (H - 120)
    return x, y

ROUTE = [(106.7, 10.8), (107.5, 6.5), (104.5, 1.5), (103.8, 1.25), (99.0, 5.0), (95.0, 6.0), (85.0, 5.5), (79.85, 6.9),
         (65.0, 11.0), (51.0, 12.0), (45.0, 12.6), (43.4, 12.8), (38.5, 20.0), (34.5, 27.0), (32.55, 29.9), (32.3, 31.25),
         (25.0, 34.0), (15.5, 37.0), (11.0, 38.5), (9.0, 41.0), (5.37, 43.3)]
PORTS = [("Sài Gòn", (106.7, 10.8), (20, 30)), ("Singapore", (103.8, 1.25), (-10, 40)), ("Colombo", (79.85, 6.9), (0, 40)),
         ("Port Said", (32.3, 31.25), (90, -10)), ("Marseille", (5.37, 43.3), (0, -42))]

@functools.lru_cache(None)
def map_plate():
    img = paper_texture(W, H, (214, 196, 160), seed=4).copy()
    lay, d = overlay(img)
    for lon in range(-10, 120, 10):
        d.line([geo(lon, LAT0), geo(lon, LAT1)], fill=(120, 95, 60, 70), width=1)
    for lat in range(-10, 60, 10):
        d.line([geo(LON0, lat), geo(LON1, lat)], fill=(120, 95, 60, 70), width=1)
    for ring in land_polys():
        pts = [geo(lo, la) for lo, la in ring]
        if len(pts) > 2:
            d.polygon(pts, fill=(160, 135, 95, 255), outline=(95, 70, 40, 255))
    img.alpha_composite(lay)
    return img

def map_scene(t, a0, a1):
    img = map_plate().copy()
    p = seg(t, a0 + 0.4, a1 - 0.6)
    pts = [geo(*c) for c in ROUTE]
    seglen = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    total = sum(seglen)
    target = p * total
    lay, d = overlay(img)
    acc = 0.0; head = pts[0]
    for i in range(len(pts) - 1):
        if acc >= target: break
        s = min(1.0, (target - acc) / seglen[i])
        e = (lerp(pts[i][0], pts[i + 1][0], s), lerp(pts[i][1], pts[i + 1][1], s))
        d.line([pts[i], e], fill=(150, 30, 25, 255), width=6)
        head = e; acc += seglen[i]
    for name, c, off in PORTS:
        x, y = geo(*c)
        # cảng hiện khi tàu đi qua
        dmin = min(math.dist((x, y), pts[k]) for k in range(len(pts)))
        reached = True
        idx = min(range(len(pts)), key=lambda k: math.dist((x, y), pts[k]))
        reached = sum(seglen[:idx]) <= target + 1
        if reached:
            d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=(150, 30, 25, 255), outline=(250, 240, 220, 255), width=3)
    d.ellipse([head[0] - 14, head[1] - 14, head[0] + 14, head[1] + 14], fill=(255, 240, 200, 255), outline=(150, 30, 25, 255), width=4)
    img.alpha_composite(lay)
    for name, c, off in PORTS:
        x, y = geo(*c)
        idx = min(range(len(pts)), key=lambda k: math.dist((x, y), pts[k]))
        if sum(seglen[:idx]) <= target + 1:
            text(img, name, (x + off[0], y + off[1]), OLD_B(40), (60, 35, 20), a=1.0, glow=3, glow_color=(230, 215, 180))
    img = zoom(img, 1.03 + 0.04 * seg(t, a0, a1), 0.45, 0.45)
    img = archival(img, t, 0.55, tint=(1.05, 0.96, 0.82))
    tag(img)
    date_card(img, "06 · 7 · 1911", "Cập cảng Marseille – nước Pháp", win(t, a1 - 4.5, a1 + 0.5, 0.8, 0.6), x=640, y=830)
    return img

@functools.lru_cache(None)
def notebook_plate():
    img = paper_texture(W, H, (236, 226, 200), seed=8).copy()
    d = ImageDraw.Draw(img)
    for y in range(180, H, 68):
        d.line([(0, y), (W, y)], fill=(120, 150, 190), width=2)
    d.line([(260, 0), (260, H)], fill=(190, 80, 70), width=3)
    return img

def write_lines(img, lines, t0, t1, t, x=320, y0=176, step=136, font=None, color=(30, 40, 90), pen=True):
    """Hiệu ứng viết tay: hiện dần từng dòng từ trái sang phải."""
    font = font or SERIF_I(64, 500)
    n = len(lines)
    total_chars = sum(max(1, len(s)) for s in lines)
    p = clamp((t - t0) / max(0.1, t1 - t0)) * total_chars
    acc = 0
    penpos = None
    for i, s in enumerate(lines):
        L = max(1, len(s))
        q = clamp((p - acc) / L)
        acc += L
        if q <= 0:
            break
        tl = text_layer(s, font, color, pad=4)
        w = int(tl.width * q)
        if w <= 0: continue
        crop = tl.crop((0, 0, w, tl.height))
        y = y0 + i * step
        img.alpha_composite(crop, (x, y - tl.height + 18))
        penpos = (x + w, y)
        if q < 1:
            break
    if pen and penpos and p < total_chars:
        lay, d = overlay(img)
        px, py = penpos
        d.polygon([(px, py), (px + 22, py - 60), (px + 160, py - 230), (px + 190, py - 205), (px + 52, py - 36)], fill=(30, 25, 20, 230))
        d.polygon([(px, py), (px + 10, py - 26), (px + 26, py - 14)], fill=(170, 150, 90, 255))
        img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.6)))

def lamp_light(img, t, cx=1700, cy=150, a=0.6):
    fl = 1 + 0.06 * math.sin(t * 17) + 0.04 * math.sin(t * 29 + 1)
    g = radial_glow(900, (255, 170, 80), 1.4)
    img.alpha_composite(with_alpha(g, a * fl), (cx - 900, cy - 900))
    return img

def notebook_scene(t, lines, t0, t1, z=1.0, warm=True):
    img = notebook_plate().copy()
    write_lines(img, lines, t0, t1, t)
    if warm:
        dark = Image.new("RGBA", (W, H), (20, 10, 0, 80))
        img.alpha_composite(dark)
        lamp_light(img, t)
    img = zoom(img, z, 0.4, 0.4)
    img = archival(img, t, 0.45, tint=(1.08, 0.96, 0.78))
    tag(img)
    return img

def flashcards(t, a0, a1):
    img = paper_texture(W, H, (70, 52, 34), seed=13, dark_edges=True).copy()
    lamp_light(img, t, 300, 200, 0.5)
    cards = [("la mer", "biển"), ("le bateau", "con tàu"), ("le pain", "bánh mì"), ("la lampe", "cây đèn")]
    n = len(cards)
    for i, (fr, vi) in enumerate(cards):
        ts = a0 + 0.3 + i * (a1 - a0 - 0.8) / n
        a = seg(t, ts, ts + 0.5)
        if a <= 0: continue
        x = 300 + i * 440; y = 540 + (1 - a) * 60
        lay, d = overlay(img)
        ang = (-4, 3, -2, 5)[i]
        card = Image.new("RGBA", (380, 300), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        cd.rounded_rectangle([0, 0, 379, 299], 12, fill=(240, 230, 205, 255), outline=(120, 90, 50, 255), width=3)
        cd.text((190, 110), fr, font=SERIF_I(52, 600), fill=(30, 40, 90), anchor="mm")
        cd.line([(60, 170), (320, 170)], fill=(150, 120, 80), width=2)
        cd.text((190, 225), vi, font=NOTO(46, 600), fill=(120, 30, 25), anchor="mm")
        card = card.rotate(ang, Image.BICUBIC, expand=True)
        put(img, card, (x, y), "mm", a)
    img = archival(img, t, 0.4, tint=(1.08, 0.96, 0.78))
    tag(img)
    return img

def values_card(t, items, t0, base):
    img = base.copy()
    img.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, 195)))
    for i, s in enumerate(items):
        a = seg(t, t0 + i * 1.2, t0 + i * 1.2 + 0.7)
        text(img, s, (W // 2, 330 + i * 190), SERIF(78, 700), GOLD2, a=a, glow=6, glow_color=(0, 0, 0), scale=lerp(1.08, 1.0, a))
    return img

# -------------------------------------------------------- scene 3 plates
@functools.lru_cache(None)
def books_plate():
    img = gradient_bg((60, 44, 30), (20, 14, 8)).copy()
    d = ImageDraw.Draw(img)
    d.rectangle([0, 820, W, H], fill=(80, 55, 30))
    titles = ["Lịch sử", "Triết học", "Kinh tế", "Văn học Pháp", "Báo chí", "Ngôn ngữ", "Chính trị", "Khoa học", "Địa lý", "Từ điển Pháp – Việt", "Lịch sử thế giới"]
    x = 120
    rng = np.random.default_rng(4)
    for i, s in enumerate(titles):
        w = int(90 + rng.random() * 60); h = int(480 + rng.random() * 220)
        c = tuple(int(v) for v in (rng.random(3) * 70 + np.array([70, 45, 30])))
        d.rectangle([x, 820 - h, x + w, 820], fill=c, outline=(30, 20, 10), width=3)
        d.line([(x, 820 - h + 40), (x + w, 820 - h + 40)], fill=(200, 170, 100), width=3)
        d.line([(x, 780), (x + w, 780)], fill=(200, 170, 100), width=3)
        tl = Image.new("RGBA", (h - 120, w), (0, 0, 0, 0))
        ImageDraw.Draw(tl).text(((h - 120) / 2, w / 2), s, font=OLD_B(38), fill=(230, 210, 160), anchor="mm")
        tl = tl.rotate(90, expand=True)
        img.alpha_composite(tl, (x, 820 - h + 60))
        x += w + 12
    # chồng báo bên phải
    for k in range(8):
        y = 800 - k * 26
        d.polygon([(x + 80 + k * 4, y), (W - 120 - k * 3, y - 10), (W - 110 - k * 3, y + 22), (x + 90 + k * 4, y + 30)], fill=(200 - k * 4, 190 - k * 4, 165 - k * 4), outline=(90, 80, 60))
    d.text(((x + W) / 2 + 20, 560), "JOURNAL", font=OLD_B(80), fill=(40, 30, 20), anchor="mm")
    return img

MS_LINES = [
    ("Les peuple des colonies", "Les peuples des colonies"),
    ("veut la justice et la liberté.", "veulent la justice et la liberté."),
    ("Nous devon apprendre", "Nous devons apprendre"),
    ("chaque jour, sans peur de les fautes.", "chaque jour, sans peur des fautes."),
]
# vị trí lỗi: (dòng, từ sai, từ đúng)
MS_FIX = [(0, "peuple", "peuples"), (1, "veut", "veulent"), (2, "devon", "devons"), (3, "de les", "des")]

@functools.lru_cache(None)
def manuscript_plate():
    img = paper_texture(W, H, (232, 222, 196), seed=17).copy()
    d = ImageDraw.Draw(img)
    d.text((W // 2, 120), "— Bản thảo —", font=OLD_B(44), fill=(70, 55, 40), anchor="mm")
    return img

def manuscript_scene(t, a0, a1):
    img = manuscript_plate().copy()
    f = MONO(58)
    d = ImageDraw.Draw(img)
    x0, y0, step = 230, 300, 170
    nfix = len(MS_FIX)
    for i, (bad, good) in enumerate(MS_LINES):
        y = y0 + i * step
        d.text((x0, y), bad, font=f, fill=(35, 30, 25))
    lay, ld = overlay(img)
    for k, (li, wrong, right) in enumerate(MS_FIX):
        ts = a0 + 1.0 + k * (a1 - a0 - 2.0) / nfix
        a = seg(t, ts, ts + 0.6)
        if a <= 0: continue
        line = MS_LINES[li][0]
        pre = line[: line.index(wrong)]
        xs = x0 + d.textlength(pre, font=f)
        xe = xs + d.textlength(wrong, font=f)
        y = y0 + li * step + 34
        ld.line([(xs - 4, y), (xs - 4 + (xe - xs + 8) * a, y)], fill=(200, 30, 30, 255), width=6)
        if a > 0.5:
            tl = text_layer(right, SERIF_I(56, 600), (200, 30, 30))
            put(lay, tl, ((xs + xe) / 2, y - 85), "mm", seg(t, ts + 0.3, ts + 0.8))
            ld.line([((xs + xe) / 2, y - 50), ((xs + xe) / 2, y - 8)], fill=(200, 30, 30, int(255 * a)), width=3)
    img.alpha_composite(lay)
    img = zoom(img, 1.02 + 0.03 * seg(t, a0, a1), 0.45, 0.5)
    img = archival(img, t, 0.5, tint=(1.06, 0.97, 0.82))
    tag(img, "HÌNH ẢNH MINH HỌA")
    return img

@functools.lru_cache(None)
def paria_plate():
    img = paper_texture(W, H, (224, 214, 190), seed=23).copy()
    d = ImageDraw.Draw(img)
    pw = 1300; x0 = (W - pw) // 2
    d.rectangle([x0 - 30, 30, x0 + pw + 30, H + 40], fill=(232, 224, 202))
    d.text((W // 2, 150), "LE PARIA", font=OLD_B(170), fill=(25, 20, 15), anchor="mm")
    d.line([(x0, 250), (x0 + pw, 250)], fill=(25, 20, 15), width=5)
    d.text((W // 2, 285), "TRIBUNE DU PROLÉTARIAT COLONIAL", font=OLD_B(40), fill=(25, 20, 15), anchor="mm")
    d.line([(x0, 318), (x0 + pw, 318)], fill=(25, 20, 15), width=2)
    d.text((x0, 345), "Nº 1", font=OLD(32), fill=(25, 20, 15))
    d.text((W // 2, 360), "PARIS — 1er AVRIL 1922", font=OLD(32), fill=(25, 20, 15), anchor="mm")
    d.text((x0 + pw, 345), "Prix : 0 fr. 25", font=OLD(32), fill=(25, 20, 15), anchor="ra")
    d.line([(x0, 395), (x0 + pw, 395)], fill=(25, 20, 15), width=2)
    d.text((W // 2, 450), "AUX LECTEURS", font=OLD_B(60), fill=(25, 20, 15), anchor="mm")
    rng = np.random.default_rng(5)
    cols = 4; cw = (pw - 60) / cols
    for c in range(cols):
        cx = x0 + c * (cw + 20)
        y = 520
        while y < H - 20:
            if rng.random() < 0.08:
                d.rectangle([cx, y, cx + cw * 0.7, y + 18], fill=(40, 32, 24)); y += 40; continue
            ln = cw * (0.75 + 0.25 * rng.random())
            xx = cx
            while xx < cx + ln - 20:
                wl = rng.integers(20, 90)
                d.rectangle([xx, y, min(xx + wl, cx + ln), y + 9], fill=(70, 60, 50))
                xx += wl + 12
            y += 26
        if c < cols - 1:
            d.line([(cx + cw + 10, 500), (cx + cw + 10, H)], fill=(60, 50, 40), width=1)
    return img

def paria_scene(t, a0, a1):
    img = zoom(paria_plate(), 1.05 + 0.10 * seg(t, a0, a1), 0.5, 0.25 + 0.1 * seg(t, a0, a1))
    img = archival(img, t, 0.8, tint=(1.04, 0.98, 0.86))
    ph = nguyen_ai_quoc_photo()
    if ph is not None:
        p = ImageOps.contain(ph, (420, 560)).convert("RGBA")
        p = archival(p.resize((p.width, p.height)), t, 0.9) if False else p
        g = ImageOps.grayscale(p).convert("RGBA")
        lay, d = overlay(img)
        d.rectangle([90, 220, 90 + g.width + 24, 220 + g.height + 24], fill=(240, 232, 210, 255))
        img.alpha_composite(lay)
        img.alpha_composite(g, (102, 232))
    tag(img)
    a = win(t, a0 + 1.5, a1 + 1.0, 0.8, 0.6)
    lay, d = overlay(img)
    d.rectangle([0, 600, W, 860], fill=(0, 0, 0, int(150 * a)))
    img.alpha_composite(lay)
    text(img, "Báo LE PARIA (Người cùng khổ) – Paris, 1922", (W // 2, 650), NOTO(44, 700), GOLD2, a=a)
    text(img, "Nguyễn Ái Quốc – chủ nhiệm kiêm chủ bút", (W // 2, 708), NOTO(36, 500), WHITE, a=a)
    sub = seg(t, a0 + 3.0, a0 + 3.8) * a
    for i, s in enumerate(["Tiếng Pháp", "Tiếng Ả Rập", "Chữ Hán"]):
        x = W // 2 + (i - 1) * 300
        lay, d = overlay(img)
        d.rounded_rectangle([x - 130, 765, x + 130, 820], 26, outline=rgba(GOLD, 255 * sub), width=2, fill=(30, 20, 10, int(160 * sub)))
        img.alpha_composite(lay)
        text(img, s, (x, 792), SANS_M(30), WHITE, a=sub)
    return img

def transform_scene(t, a0, a1):
    img = paper_texture(W, H, (60, 45, 30), seed=29).copy()
    lamp_light(img, t, W // 2, 100, 0.35)
    a = seg(t, a0 + 0.3, a0 + 1.2)
    text(img, "Chưa thành thạo\ntiếng Pháp", (360, 520), SERIF(70, 700), (210, 195, 170), a=a, glow=4, glow_color=(0, 0, 0))
    b = seg(t, a0 + 1.6, a0 + 3.2)
    lay, d = overlay(img)
    x0, x1 = 760, 760 + 380 * b
    d.line([(x0, 520), (x1, 520)], fill=rgba(GOLD, 255 * b), width=8)
    if b > 0.05:
        d.polygon([(x1 + 30, 520), (x1 - 10, 495), (x1 - 10, 545)], fill=rgba(GOLD, 255 * b))
    img.alpha_composite(lay)
    text(img, "Ý chí + phương pháp tự học khoa học", (950, 590), NOTO(30, 500), WHITE, a=b)
    items = ["Làm chủ ngôn ngữ", "Làm chủ tri thức", "Làm chủ công việc"]
    for i, s in enumerate(items):
        c = seg(t, a0 + 3.0 + i * 1.0, a0 + 3.8 + i * 1.0)
        text(img, s, (1480, 390 + i * 130), SERIF(64, 700), GOLD2, a=c, glow=6, glow_color=(80, 40, 0))
    return img

def big_text_scene(t, s, a0, base=None, color=GOLD2, sub=None):
    img = base.copy() if base is not None else paper_texture(W, H, (40, 28, 18), seed=31).copy()
    lamp_light(img, t, W // 2, H // 2, 0.4)
    a = seg(t, a0 + 0.2, a0 + 1.4)
    text(img, s, (W // 2, H // 2 - 30), SERIF(96, 800), color, a=a, glow=10, glow_color=(120, 60, 0), scale=lerp(0.94, 1.0, a))
    if sub:
        text(img, sub, (W // 2, H // 2 + 90), NOTO(40, 500), WHITE, a=seg(t, a0 + 1.0, a0 + 2.0))
    return img

# ------------------------------------------------------------ scene 5
@functools.lru_cache(None)
def prosecutor_photo():
    p = find_asset("kiem_sat_vien")
    if p:
        return Image.open(p).convert("RGB"), True
    ph = gradient_bg((60, 70, 90), (25, 30, 40), 720, 900).copy()
    d = ImageDraw.Draw(ph)
    d.ellipse([260, 170, 460, 400], outline=(160, 180, 210), width=6)
    d.arc([140, 420, 580, 900], 180, 360, fill=(160, 180, 210), width=6)
    d.text((360, 640), "ẢNH KIỂM SÁT VIÊN", font=SANS_B(44), fill=(220, 230, 245), anchor="mm")
    d.text((360, 700), "(đặt tệp assets/kiem_sat_vien.jpg)", font=SANS(28), fill=(180, 190, 210), anchor="mm")
    return ph.convert("RGB"), False

@functools.lru_cache(None)
def prosecutor_panel():
    """Khung ảnh Kiểm sát viên: ảnh giữ nguyên tỉ lệ, không cắt, không chỉnh sửa khuôn mặt/trang phục."""
    ph, real = prosecutor_photo()
    box_w, box_h = 880, 587
    fit = ImageOps.contain(ph, (box_w, box_h), Image.LANCZOS)
    bg = ImageOps.fit(ph, (box_w, box_h)).filter(ImageFilter.GaussianBlur(30))
    bg = Image.blend(bg, Image.new("RGB", bg.size, (5, 20, 40)), 0.55)
    bg.paste(fit, ((box_w - fit.width) // 2, (box_h - fit.height) // 2))
    return bg.convert("RGBA")

def scene5_frame(t, L, E):
    img = digital_bg().copy()
    draw_particles(img, t, CYAN, 120, 0.01, 2.2, 120, seed=8)
    panel = prosecutor_panel()
    a_in = seg(t, 0.3, 1.5)
    z = 1.0 + 0.04 * seg(t, 0, E)
    pw, ph = int(panel.width * z), int(panel.height * z)
    pan = panel.resize((pw, ph), Image.LANCZOS)
    px, py = 70 + (880 - pw) // 2, 250 + (587 - ph) // 2
    lay, d = overlay(img)
    g = radial_glow(560, (30, 140, 230), 2.0)
    lay.alpha_composite(with_alpha(g, 0.6 * a_in), (510 - 560, 543 - 560))
    img.alpha_composite(lay)
    img.alpha_composite(with_alpha(pan, a_in), (px, py))
    lay, d = overlay(img)
    d.rectangle([px - 4, py - 4, px + pw + 4, py + ph + 4], outline=rgba(GOLD, 230 * a_in), width=4)
    # đường quét sáng chạy viền khung (không phủ lên mặt)
    per = 2 * (pw + ph); s = (t * 600) % per
    def edge_pt(s):
        if s < pw: return (px + s, py)
        s -= pw
        if s < ph: return (px + pw, py + s)
        s -= ph
        if s < pw: return (px + pw - s, py + ph)
        s -= pw; return (px, py + ph - s)
    for k in range(18):
        x, y = edge_pt((s - k * 8) % per)
        d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=rgba(CYAN, 255 * (1 - k / 18) * a_in))
    img.alpha_composite(lay)
    # tiêu đề
    text(img, "NGƯỜI CÁN BỘ KIỂM SÁT", (1000, 135), SANS_B(54), WHITE, anchor="lm", a=a_in, glow=5, glow_color=(0, 60, 120))
    text(img, "TRONG KỶ NGUYÊN SỐ", (1000, 200), SANS_B(54), GOLD2, anchor="lm", a=a_in, glow=5, glow_color=(80, 50, 0))
    # bảng thông tin theo từng câu thuyết minh
    bx, by, bw, bh = 1000, 265, 800, 640
    def card(i):
        return win(t, L[i] + 0.1, (L[i + 1] if i + 1 < len(L) else E + 2) + 0.3, 0.6, 0.5)
    a = card(0)
    if a > 0:
        hud_box(img, bx, by, bw, bh, a, "CHUYỂN ĐỔI SỐ NGÀNH KIỂM SÁT")
        for k, s in enumerate(["Nhiệm vụ mới", "Đòi hỏi mới", "Mỗi cán bộ, Kiểm sát viên"]):
            c = seg(t, L[0] + 1 + k * 1.3, L[0] + 1.6 + k * 1.3) * a
            chip(img, s, (bx + bw // 2, by + 180 + k * 140), c, font=SANS_M(38))
    a = card(1)
    if a > 0:
        hud_box(img, bx, by, bw, bh, a, "TỰ HỌC – NÂNG CAO CHUYÊN MÔN")
        items = ["Cập nhật kiến thức pháp luật", "Rèn luyện chuyên môn nghiệp vụ", "Nâng cao kỹ năng ứng dụng công nghệ"]
        for k, s in enumerate(items):
            c = seg(t, L[1] + 2 + k * 2.6, L[1] + 2.6 + k * 2.6) * a
            y = by + 150 + k * 150
            lay, d = overlay(img)
            d.rounded_rectangle([bx + 40, y - 34, bx + 108, y + 34], 10, outline=rgba(CYAN, 255 * a), width=3)
            if c > 0:
                d.line([(bx + 52, y), (bx + 70, y + 20), (bx + 98, y - 22)], fill=rgba(GOLD2, 255 * c), width=7)
            img.alpha_composite(lay)
            text(img, s, (bx + 135, y), SANS_M(33), WHITE, anchor="lm", a=a * (0.45 + 0.55 * c))
    a = card(2)
    if a > 0:
        hud_box(img, bx, by, bw, bh, a, "LÀM CHỦ CÔNG CỤ SỐ")
        items = [("Phần mềm nghiệp vụ của ngành", 0.92), ("Hồ sơ điện tử – dữ liệu số", 0.78), ("Nền tảng số & trí tuệ nhân tạo hỗ trợ", 0.65)]
        for k, (s, v) in enumerate(items):
            y = by + 140 + k * 160
            c = seg(t, L[2] + 1.5 + k * 2.5, L[2] + 4 + k * 2.5)
            text(img, s, (bx + 50, y), SANS_M(36), WHITE, anchor="lm", a=a)
            lay, d = overlay(img)
            d.rounded_rectangle([bx + 50, y + 40, bx + bw - 50, y + 62], 11, fill=(20, 60, 100, int(255 * a)))
            d.rounded_rectangle([bx + 50, y + 40, bx + 50 + (bw - 100) * v * c, y + 62], 11, fill=rgba(CYAN, 255 * a))
            img.alpha_composite(lay)
    a = card(3)
    if a > 0:
        hud_box(img, bx, by, bw, bh, a, "NGUYÊN TẮC KHI ỨNG DỤNG CÔNG NGHỆ", color=GOLD)
        # khiên + ổ khóa
        lay, d = overlay(img)
        sx, sy = bx + 150, by + 330
        d.polygon([(sx, sy - 130), (sx + 105, sy - 90), (sx + 95, sy + 40), (sx, sy + 130), (sx - 95, sy + 40), (sx - 105, sy - 90)], outline=rgba(GOLD2, 255 * a), fill=(40, 30, 10, int(160 * a)), width=5)
        d.rounded_rectangle([sx - 42, sy - 10, sx + 42, sy + 60], 8, fill=rgba(GOLD2, 255 * a))
        d.arc([sx - 30, sy - 60, sx + 30, sy + 10], 180, 360, fill=rgba(GOLD2, 255 * a), width=9)
        img.alpha_composite(lay)
        items = ["Bảo mật thông tin", "Bảo vệ bí mật công tác", "Kiểm chứng tính chính xác dữ liệu", "Trách nhiệm người tiến hành tố tụng"]
        for k, s in enumerate(items):
            c = seg(t, L[3] + 2 + k * 2.4, L[3] + 2.6 + k * 2.4) * a
            text(img, "◆  " + s, (bx + 265, by + 160 + k * 110), SANS_M(30), WHITE, anchor="lm", a=c)
    a = card(4)
    if a > 0:
        hud_box(img, bx, by, bw, bh, a, "TỪ TỰ HỌC ĐẾN LAN TỎA")
        steps = ["Việc\nchưa thạo", "Tự học,\nrèn luyện", "Làm chủ\ncông việc", "Hướng dẫn\nđồng nghiệp"]
        for k, s in enumerate(steps):
            c = seg(t, L[4] + 1 + k * 2.6, L[4] + 1.7 + k * 2.6) * a
            x = bx + 45 + k * 185; y = by + bh - 110 - k * 105
            lay, d = overlay(img)
            d.rectangle([x, y, x + 170, by + bh - 40], fill=(20, 80, 140, int(200 * c)), outline=rgba(CYAN, 255 * c), width=2)
            img.alpha_composite(lay)
            text(img, s, (x + 85, y - 50), SANS_B(28), GOLD2 if k == 3 else WHITE, anchor="mm", a=c)
    a = card(5)
    if a > 0:
        hud_box(img, bx, by, bw, bh, a, "PHẨM CHẤT NGƯỜI CÁN BỘ KIỂM SÁT", color=GOLD)
        lay, d = overlay(img)
        cx, cy = bx + bw // 2, by + 250
        col = rgba(GOLD2, 255 * a)
        d.line([(cx, cy - 110), (cx, cy + 110)], fill=col, width=7)
        d.line([(cx - 200, cy - 70), (cx + 200, cy - 70)], fill=col, width=7)
        d.rectangle([cx - 70, cy + 105, cx + 70, cy + 122], fill=col)
        for sx in (cx - 200, cx + 200):
            d.line([(sx, cy - 70), (sx - 60, cy + 20)], fill=col, width=3)
            d.line([(sx, cy - 70), (sx + 60, cy + 20)], fill=col, width=3)
            d.chord([sx - 70, cy - 20, sx + 70, cy + 60], 0, 180, fill=col)
        d.ellipse([cx - 16, cy - 128, cx + 16, cy - 96], fill=col)
        img.alpha_composite(lay)
        for k, s in enumerate(["Trách nhiệm", "Tự trọng", "Phụng sự nhân dân"]):
            c = seg(t, L[5] + 1.5 + k * 1.8, L[5] + 2.2 + k * 1.8) * a
            text(img, s, (bx + bw // 2, by + 435 + k * 62), SERIF(42, 700), GOLD2, a=c, glow=4, glow_color=(0, 0, 0))
    return img

# ------------------------------------------------------------ scene 6
VN_RED = (218, 37, 29)
VN_YEL = (255, 255, 0)

@functools.lru_cache(None)
def flag_flat(w=1500, h=1000):
    img = Image.new("RGB", (w, h), VN_RED)
    d = ImageDraw.Draw(img)
    cx, cy, r = w / 2, h / 2, h * 0.3
    pts = []
    for k in range(10):
        ang = -math.pi / 2 + k * math.pi / 5
        rr = r if k % 2 == 0 else r * 0.382
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    d.polygon(pts, fill=VN_YEL)
    return np.asarray(img, np.float32)

def flag_scene(t, dim=0.0):
    base = gradient_bg((90, 140, 200), (190, 210, 230)).copy()
    arr = np.asarray(base.convert("RGB"), np.float32).copy()
    fl = flag_flat()
    fh, fw = fl.shape[:2]
    x0, y0 = 260, 60
    xs = np.arange(fw, dtype=np.float32)
    amp = 38 * (xs / fw)
    phase = xs / fw * 2 * math.pi * 1.3 - t * 3.2
    dy = amp * np.sin(phase)
    shade = 1 + 0.22 * np.cos(phase) * (xs / fw + 0.2)
    ys = np.arange(fh)
    yy = (ys[:, None] - dy[None, :]).round().astype(int)
    valid = (yy >= 0) & (yy < fh)
    yy = np.clip(yy, 0, fh - 1)
    xx = np.broadcast_to(np.arange(fw)[None, :], (fh, fw))
    samp = fl[yy, xx] * shade[None, :, None]
    region = arr[y0:y0 + fh, x0:x0 + fw]
    region[valid] = samp[valid]
    arr[y0:y0 + fh, x0:x0 + fw] = region
    # cột cờ
    arr[30:H, x0 - 22:x0 - 6] = (190, 180, 160)
    out = Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")
    if dim > 0:
        out.alpha_composite(Image.new("RGBA", (W, H), (20, 0, 0, int(200 * dim))))
    return out

def portrait_scene(t, a0, a1):
    img, real = portrait_plate()
    img = zoom(img, 1.02 + 0.05 * seg(t, a0, a1), 0.5, 0.45)
    img = archival(img, t, 0.7, tint=(1.05, 0.98, 0.86))
    if real:
        tag(img, "ẢNH TƯ LIỆU")
    return img

def triad_scene(t, a0):
    img = digital_bg().copy()
    draw_globe(img, t, W // 2, H // 2, 300, 0.35, arcs=True)
    rows = [("Tinh thần tự học", "Hành động cụ thể"), ("Tri thức", "Năng lực"), ("Công nghệ", "Công cụ phục vụ công việc")]
    for i, (a_, b_) in enumerate(rows):
        c = seg(t, a0 + 0.5 + i * 2.6, a0 + 1.2 + i * 2.6)
        y = 330 + i * 190
        chip(img, a_, (560, y), c, font=SANS_B(44))
        lay, d = overlay(img)
        d.line([(800, y), (800 + 260 * c, y)], fill=rgba(GOLD2, 255 * c), width=6)
        d.polygon([(1080, y), (1050, y - 18), (1050, y + 18)], fill=rgba(GOLD2, 255 * c))
        img.alpha_composite(lay)
        chip(img, b_, (1400, y), seg(t, a0 + 1.0 + i * 2.6, a0 + 1.7 + i * 2.6), color=GOLD, font=SANS_B(44))
    text(img, "Xây dựng ngành Kiểm sát nhân dân chuyên nghiệp – hiện đại", (W // 2, 880), NOTO(42, 600), GOLD2,
         a=seg(t, a0 + 9, a0 + 10), glow=4, glow_color=(0, 0, 0))
    return img

def slogan_scene(t, a0):
    img = flag_scene(t, dim=0.68)
    items = ["Học tập theo gương Bác", "Làm chủ tri thức", "Làm chủ công nghệ", "Tận tụy phụng sự Tổ quốc, phục vụ nhân dân!"]
    for i, s in enumerate(items):
        c = seg(t, a0 + 0.2 + i * 1.5, a0 + 0.9 + i * 1.5)
        text(img, s, (W // 2, 270 + i * 150), SERIF(76 if i < 3 else 66, 800), VN_YEL if i < 3 else WHITE, a=c, glow=6, glow_color=(60, 0, 0))
    return img

@functools.lru_cache(None)
def group_photo():
    """Ảnh tập thể đơn vị cho cảnh kết (giữ nguyên ảnh, không cắt khi dừng hình)."""
    p = find_asset("tap_the")
    if not p:
        return None
    ph = Image.open(p).convert("RGB")
    return ImageOps.pad(ph, (W, H), Image.LANCZOS, color=(0, 0, 0)).convert("RGBA")


@functools.lru_cache(None)
def top_shade():
    a = np.zeros((H, W), np.float32)
    ys = np.arange(H, dtype=np.float32)
    a[:] = np.clip(1 - ys / 340.0, 0, 1)[:, None] ** 1.3 * 215
    arr = np.zeros((H, W, 4), np.uint8); arr[..., 3] = a.astype(np.uint8)
    arr[..., 0] = 20; arr[..., 1] = 4; arr[..., 2] = 4
    return Image.fromarray(arr, "RGBA")


def end_card(t, a0):
    gp = group_photo()
    if gp is None:
        img = gradient_bg((110, 14, 14), (30, 4, 6)).copy()
        draw_particles(img, t, GOLD2, 160, 0.03, 2.6, 170, seed=12, up=True)
    else:
        # thu nhỏ chậm từ 1.05 về 1.0 → các khung cuối hiển thị trọn vẹn bức ảnh
        z = 1.05 - 0.05 * sm((t - a0) / 7.0)
        img = zoom(gp, z, 0.5, 0.55).copy()
    a = seg(t, a0 + 0.8, a0 + 2.0)
    if gp is not None:
        img.alpha_composite(with_alpha(top_shade(), a))
    lay, d = overlay(img)
    d.line([(W // 2 - 600 * a, 148), (W // 2 + 600 * a, 148)], fill=rgba(GOLD, 255 * a), width=3)
    img.alpha_composite(lay)
    text(img, UNIT, (W // 2, 92), SANS_B(58), GOLD2, a=a, glow=6, glow_color=(40, 0, 0))
    b = seg(t, a0 + 2.0, a0 + 3.2)
    text(img, CLOSING + ".", (W // 2, 210), SERIF(52, 800), WHITE, a=b, glow=6, glow_color=(40, 0, 0))
    return img

# ------------------------------------------------------------- scene logic
def stitch(t, segs, xf=0.8):
    """segs: [(start, end, fn)] liền kề; chuyển cảnh hòa tan quanh ranh giới."""
    for i, (a, b, fn) in enumerate(segs):
        if a <= t < b or (i == len(segs) - 1 and t >= a):
            cur = fn(t)
            if i + 1 < len(segs) and t > b - xf / 2:
                x = (t - (b - xf / 2)) / xf
                return blend(cur, segs[i + 1][2](t), sm(x))
            if i > 0 and t < a + xf / 2:
                x = (t - (a - xf / 2)) / xf
                return blend(segs[i - 1][2](t), cur, sm(x))
            return cur
    return segs[-1][2](t)

def title_card(t):
    img = gradient_bg((22, 14, 8), (0, 0, 0)).copy()
    draw_particles(img, t, GOLD2, 180, 0.02, 2.4, 160, seed=3, up=True)
    a = win(t, 0.8, 6.0, 1.4, 1.0)
    text(img, TITLE, (W // 2, 470), SERIF(104, 800), GOLD2, a=a, glow=10, glow_color=(120, 60, 0), scale=lerp(1.04, 1.0, a))
    lay, d = overlay(img)
    d.line([(W // 2 - 450 * a, 560), (W // 2 + 450 * a, 560)], fill=rgba(GOLD, 220 * a), width=2)
    img.alpha_composite(lay)
    text(img, SUBTITLE, (W // 2, 630), SERIF_I(50, 500), WHITE, a=seg(t, 1.6, 2.8) * a)
    return img

def scene_fn(sid, S):
    L, E, D = S["L"], S["E"], S["D"]
    if sid == 1:
        segs = [(0, L[0] + 1.6, title_card),
                (L[0] + 1.6, L[1] + 0.2, lambda t: lamp_scene(t, 1.0 + 0.10 * seg(t, L[0], L[1]))),
                (L[1] + 0.2, L[2] + 0.2, lambda t: portrait_scene(t, L[1], L[2])),
                (L[2] + 0.2, D, lambda t: s1_digital(t, L[2] + 2.0))]
        return lambda t: stitch(t, segs)
    if sid == 2:
        nb1 = ["a  b  c  d  e  ...", "le livre — quyển sách", "la table — cái bàn", "le travail — công việc", "la liberté — tự do"]
        nb2 = ["Mots nouveaux — Từ mới", "apprendre — học", "écrire — viết", "Je lis. J'écris.", "J'apprends chaque soir."]
        nb3 = ["la liberté", "Je veux la liberté.", "Je veux la liberté pour mon peuple,",
               "et le savoir pour tous les hommes.", "Chaque soir, j'apprends et je corrige."]
        segs = [(0, L[1], lambda t: ship_scene(t, L)),
                (L[1], L[2], lambda t: map_scene(t, L[1], L[2])),
                (L[2], L[4], lambda t: notebook_scene(t, nb1, L[2] + 0.8, L[4] - 1.0, 1.0 + 0.04 * seg(t, L[2], L[4]))),
                (L[4], L[5], lambda t: flashcards(t, L[4], L[5])),
                (L[5], L[6], lambda t: notebook_scene(t, nb2, L[5] + 0.5, L[6] - 0.5, 1.06)),
                (L[6], L[7], lambda t: notebook_scene(t, nb3, L[6] + 0.3, L[7] - 0.4, 1.0)),
                (L[7], D, lambda t: values_card(t, ["Không ngại sai", "Không sợ khó", "Kiên trì sửa chữa để tiến bộ"], L[7] + 2.5,
                                                 notebook_scene(t, nb3, 0, 1, 1.0)))]
        return lambda t: stitch(t, segs)
    if sid == 3:
        segs = [(0, L[1], lambda t: big_text_scene(t, "Học để hành động", 0.4, sub="học để phụng sự lý tưởng cao đẹp")),
                (L[1], L[2], lambda t: archival(zoom(books_plate(), 1.02 + 0.06 * seg(t, L[1], L[2]), 0.4, 0.6), t, 0.6)),
                (L[2], L[4], lambda t: manuscript_scene(t, L[2], L[4])),
                (L[4], L[5], lambda t: paria_scene(t, L[4], L[5])),
                (L[5], L[6], lambda t: transform_scene(t, L[5], L[6])),
                (L[6], D, lambda t: big_text_scene(t, "SỨC MẠNH CỦA TINH THẦN TỰ HỌC", L[6]))]
        return lambda t: stitch(t, segs)
    if sid == 4:
        segs = [(0, L[1], lambda t: s4_intro(t, L)),
                (L[1], L[2], lambda t: s4_ai(t, L[1])),
                (L[2], L[3], lambda t: s4_split(t, L[2], L[3])),
                (L[3], L[4], lambda t: s4_human(t, L[3])),
                (L[4], D, lambda t: s4_pillars(t, L[4]))]
        return lambda t: stitch(t, segs)
    if sid == 5:
        return lambda t: scene5_frame(t, L, E)
    if sid == 6:
        segs = [(0, L[1], lambda t: s6_open(t, L[0], L[1])),
                (L[1], L[2], lambda t: s6_flag(t, L[1])),
                (L[2], L[3], lambda t: triad_scene(t, L[2])),
                (L[3], E + 1.0, lambda t: slogan_scene(t, L[3])),
                (E + 1.0, D, lambda t: end_card(t, E + 1.0))]
        return lambda t: stitch(t, segs)

def s1_digital(t, t0):
    img = dissolve_to_globe(t, t0, "book")
    p = seg(t, t0 + 3.4, t0 + 4.4)
    if p > 0:
        labels = [("TRÍ TUỆ NHÂN TẠO", (430, 300)), ("DỮ LIỆU SỐ", (1500, 330)), ("INTERNET", (420, 780)), ("CHUYỂN ĐỔI SỐ", (1500, 760))]
        for i, (s, xy) in enumerate(labels):
            c = seg(t, t0 + 3.6 + i * 0.6, t0 + 4.2 + i * 0.6)
            chip(img, s, xy, c, font=SANS_B(34))
    return img

def s4_intro(t, L):
    img = dissolve_to_globe(t, 0.6, "paria", R=300)
    a = seg(t, 4.0, 5.2)
    text(img, "KỶ NGUYÊN SỐ", (W // 2, 100), SANS_B(80), WHITE, a=a, glow=8, glow_color=(0, 120, 220))
    if a > 0:
        draw_particles(img, t, CYAN, 120, 0.02, 2.2, 140 * a, seed=21)
    return img

def s4_ai(t, a0):
    img = digital_bg().copy()
    draw_particles(img, t, CYAN, 100, 0.02, 2.0, 120, seed=31)
    neural_net(img, t, (560, 230, 1360, 850))
    labels = [("Khoa học công nghệ", (300, 260)), ("Chuyển đổi số", (300, 820)), ("Trí tuệ nhân tạo", (1620, 260)), ("Dữ liệu lớn · Điện toán đám mây", (1580, 820))]
    for i, (s, xy) in enumerate(labels):
        chip(img, s, xy, seg(t, a0 + 0.5 + i * 0.9, a0 + 1.1 + i * 0.9), font=SANS_B(34))
    text(img, "Cơ hội chưa từng có cho học tập – nghiên cứu – công việc", (W // 2, 900), NOTO(40, 600), GOLD2, a=seg(t, a0 + 5, a0 + 6))
    return img

def s4_split(t, a0, a1):
    left = archival(lamp_scene(t, 1.15), t, 0.9)
    right = digital_bg().copy()
    draw_globe(right, t, int(W * 0.75), H // 2, 280, 1.0)
    p = sm(seg(t, a0 + 0.2, a0 + 1.5))
    mid = int(W * lerp(1.0, 0.5, p))
    img = left.copy()
    img.paste(right.crop((mid, 0, W, H)), (mid, 0))
    lay, d = overlay(img)
    d.line([(mid, 0), (mid, H)], fill=rgba(GOLD2, 255), width=4)
    img.alpha_composite(lay)
    text(img, "Chắt chiu từng trang sách", (W * 0.25, 140), NOTO(46, 700), (240, 225, 190), a=seg(t, a0 + 0.8, a0 + 1.6), glow=4, glow_color=(0, 0, 0))
    text(img, "Tri thức kết nối toàn cầu", (W * 0.75, 140), NOTO(46, 700), CYAN, a=seg(t, a0 + 4, a0 + 5), glow=4, glow_color=(0, 0, 0))
    return img

def s4_human(t, a0):
    img = digital_bg().copy()
    cx, cy = W // 2, 560
    lay, d = overlay(img)
    g = radial_glow(380, (255, 200, 110), 1.8)
    lay.alpha_composite(with_alpha(g, 0.6), (cx - 380, cy - 380))
    d.ellipse([cx - 70, cy - 230, cx + 70, cy - 90], fill=(255, 225, 160, 255))
    d.chord([cx - 190, cy - 70, cx + 190, cy + 290], 180, 360, fill=(255, 225, 160, 255))
    for k in range(6):
        ang = t * 0.5 + k * math.pi / 3
        x, y = cx + 360 * math.cos(ang), cy - 40 + 200 * math.sin(ang)
        d.ellipse([x - 24, y - 24, x + 24, y + 24], outline=rgba(CYAN, 230), width=4)
        d.line([(x, y), (cx, cy - 80)], fill=rgba(CYAN, 60), width=1)
    img.alpha_composite(lay)
    for i, s in enumerate(["Ý chí học tập", "Tinh thần trách nhiệm", "Sự nỗ lực"]):
        c = seg(t, a0 + 2 + i * 1.6, a0 + 2.7 + i * 1.6)
        text(img, s, (W // 2 + (i - 1) * 520, 870), SERIF(54, 700), GOLD2, a=c, glow=5, glow_color=(0, 0, 0))
    text(img, "Con người là trung tâm", (W // 2, 140), SANS_B(60), WHITE, a=seg(t, a0 + 0.3, a0 + 1.3), glow=6, glow_color=(0, 80, 160))
    return img

def s4_pillars(t, a0):
    img = digital_bg().copy()
    draw_particles(img, t, CYAN, 100, 0.02, 2.0, 120, seed=41)
    items = [("KIẾN THỨC", "nền tảng"), ("BẢN LĨNH", "vững vàng"), ("VẬN DỤNG", "đúng đắn vào thực tiễn")]
    for i, (a_, b_) in enumerate(items):
        c = seg(t, a0 + 1.0 + i * 1.6, a0 + 1.8 + i * 1.6)
        x = W // 2 + (i - 1) * 520
        hgt = 420 * c
        lay, d = overlay(img)
        d.rounded_rectangle([x - 200, 820 - hgt, x + 200, 820], 16, fill=(12, 50, 100, int(220 * c)), outline=rgba(CYAN, 255 * c), width=3)
        img.alpha_composite(lay)
        text(img, a_, (x, 820 - hgt + 100), SANS_B(56), GOLD2, a=c)
        text(img, b_, (x, 820 - hgt + 180), NOTO(34, 500), WHITE, a=c)
    text(img, "Công nghệ chỉ phát huy giá trị khi con người làm chủ", (W // 2, 200), NOTO(48, 700), WHITE, a=seg(t, a0 + 0.2, a0 + 1.2), glow=5, glow_color=(0, 60, 120))
    lay, d = overlay(img)
    d.line([(260, 830), (W - 260, 830)], fill=rgba(GOLD, 200), width=4)
    img.alpha_composite(lay)
    return img

def s6_open(t, a0, a1):
    img, real = portrait_plate()
    img = zoom(img, 1.04 + 0.05 * seg(t, 0, a1), 0.5, 0.45)
    img = archival(img, t, 0.6, tint=(1.05, 0.98, 0.86))
    text(img, "1911 — 2026", (W // 2, 905), SERIF(64, 800), (255, 230, 170), a=seg(t, a0 + 1, a0 + 2), glow=6, glow_color=(0, 0, 0))
    return img

def s6_flag(t, a0):
    img = flag_scene(t)
    return img

# ------------------------------------------------------------ driver
def load_timing():
    tm = json.load(open(os.path.join(BUILD, "timing.json")))
    out = []
    start = 0.0
    for sc in SCENES:
        k = str(sc["id"])
        li = sc["lead_in"]
        L = [li + ln["phrases"][0]["start"] for ln in tm[k]["lines"]]
        E = li + tm[k]["duration"]
        D = E + sc["tail"]
        out.append({"id": sc["id"], "L": L, "E": E, "D": D, "start": start, "lead_in": li})
        start += D
    return out

def global_fade(img, t, S, sid):
    fi = 1.5 if sid == 1 else 0.45
    fo = 2.0 if sid == 6 else 0.45
    a = min(seg(t, 0, fi), 1 - seg(t, S["D"] - fo, S["D"]))
    if a >= 0.999:
        return img
    arr = np.asarray(img.convert("RGB"), np.float32) * a
    return Image.fromarray(arr.astype(np.uint8), "RGB")

def frame(sid, t, S, fn):
    img = fn(t)
    if sid >= 2:
        names = {2: ("I", "Hành trình tự học"), 3: ("II", "Thành quả của sự kiên trì"), 4: ("III", "Kỷ nguyên số"),
                 5: ("IV", "Người cán bộ Kiểm sát"), 6: ("V", "Tiếp bước theo gương Bác")}
        if sid != 5:
            img = img.convert("RGBA")
            chapter(img, t, *names[sid])
    return global_fade(img, t, S, sid).convert("RGB")

def render_chunk(args):
    sid, f0, f1, out = args
    timing = load_timing()
    S = timing[sid - 1]
    fn = scene_fn(sid, S)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(f0, f1):
        t = f / FPS
        p.stdin.write(frame(sid, t, S, fn).tobytes())
    p.stdin.close(); p.wait()
    return out

if __name__ == "__main__":
    from multiprocessing import Pool
    timing = load_timing()
    if len(sys.argv) > 1 and sys.argv[1] == "preview":
        # xuất ảnh xem thử: python render.py preview <scene> <t> [<t>...]
        sid = int(sys.argv[2])
        S = timing[sid - 1]; fn = scene_fn(sid, S)
        os.makedirs(os.path.join(BUILD, "preview"), exist_ok=True)
        for ts in sys.argv[3:]:
            frame(sid, float(ts), S, fn).save(os.path.join(BUILD, "preview", f"s{sid}_{float(ts):06.2f}.jpg"), quality=85)
        sys.exit(0)
    jobs = []
    CH = 300
    only = {int(x) for x in os.environ.get("ONLY", "").split(",") if x}
    for S in timing:
        nf = int(round(S["D"] * FPS))
        for f0 in range(0, nf, CH):
            jobs.append((S["id"], f0, min(nf, f0 + CH), os.path.join(BUILD, f"chunk_{S['id']}_{f0:05d}.mp4")))
    todo = [j for j in jobs if not only or j[0] in only]
    with Pool(int(os.environ.get("JOBS", os.cpu_count()))) as pool:
        for i, o in enumerate(pool.imap(render_chunk, todo)):
            print(f"[{i + 1}/{len(todo)}] {os.path.basename(o)}", flush=True)
    with open(os.path.join(BUILD, "chunks.txt"), "w") as f:
        for j in jobs:
            f.write(f"file '{os.path.basename(j[3])}'\n")
    print("total duration", round(sum(S["D"] for S in timing), 2))

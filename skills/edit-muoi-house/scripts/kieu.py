"""Kiểu chữ Muối House: chữ tròn đậm (Baloo 2 ExtraBold), viền trắng dày, bóng mờ,
nghiêng nhẹ; xanh ngọc + cam (giống mẫu "BÌNH GẤU 29K"). Dùng chung cho dung.py và anh_bia.py."""
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(GOC, "assets", "fonts", "Baloo2-800.ttf")
EMO = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"

MAU = {"xanh": (28, 104, 108), "cam": (244, 112, 30), "trang": (255, 255, 255),
       "vang": (255, 216, 74), "do": (232, 48, 48), "den": (20, 20, 20)}


def mau(x):
    if isinstance(x, (list, tuple)):
        return tuple(x)
    if isinstance(x, str) and x.startswith("#"):
        return tuple(int(x[i:i + 2], 16) for i in (1, 3, 5))
    return MAU[x]


_fc = {}


def font(s):
    if s not in _fc:
        _fc[s] = ImageFont.truetype(FONT, s)
    return _fc[s]


_ef = None


def emoji(ch, size):
    """Emoji màu Noto (font chỉ có cỡ 109, vẽ rồi phóng)."""
    global _ef
    if _ef is None:
        _ef = ImageFont.truetype(EMO, 109, layout_engine=ImageFont.Layout.BASIC)
    im = Image.new("RGBA", (160 * max(1, len(ch)), 160))
    ImageDraw.Draw(im).text((10, 10), ch, font=_ef, embedded_color=True)
    im = im.crop(im.getbbox())
    return im.resize((size, max(1, int(size * im.height / im.width))), Image.LANCZOS)


def chu(text, co, mau_chu="xanh", vien="trang", day=None, bong=True, nghieng=0):
    """Một cụm chữ: viền dày + bóng đen mờ. nghieng: độ, dương = ngược kim đồng hồ."""
    f = font(co)
    fill, stroke = mau(mau_chu), mau(vien)
    sw = day or max(4, co // 9)
    bb = f.getbbox(text, stroke_width=sw)
    pad = sw * 3 + 30
    w, h = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
    im = Image.new("RGBA", (w, h))
    x, y = pad - bb[0], pad - bb[1]
    if bong:
        sh = Image.new("RGBA", (w, h))
        ImageDraw.Draw(sh).text((x + co // 18, y + co // 12), text, font=f, fill=(0, 0, 0, 150),
                                stroke_width=sw, stroke_fill=(0, 0, 0, 150))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(co // 22)))
    ImageDraw.Draw(im).text((x, y), text, font=f, fill=fill, stroke_width=sw, stroke_fill=stroke)
    im = im.crop(im.getbbox())
    if nghieng:
        im = im.rotate(nghieng, resample=Image.BICUBIC, expand=True)
    return im


def hang(parts, gap=10):
    w = sum(i.width for i in parts) + gap * (len(parts) - 1)
    h = max(i.height for i in parts)
    out = Image.new("RGBA", (w, h))
    x = 0
    for i in parts:
        out.alpha_composite(i, (x, (h - i.height) // 2))
        x += i.width + gap
    return out


def cot(parts, gap=-20):
    w = max(i.width for i in parts)
    h = sum(i.height for i in parts) + gap * (len(parts) - 1)
    out = Image.new("RGBA", (w, h))
    y = 0
    for i in parts:
        out.alpha_composite(i, ((w - i.width) // 2, y))
        y += i.height + gap
    return out


def phu_de(text, nhan=(), co=70, rong=900):
    """Phụ đề: chữ trắng viền đen, từ có trong `nhan` tô vàng. Tự chia 2 dòng đều nhau."""
    ims = []
    for t in text.split(" "):
        c = "vang" if any(n.lower() == t.lower().strip(",.!?:") for n in nhan) else "trang"
        ims.append(chu(t, co, c, vien="den", day=8))
    tot = sum(i.width for i in ims)
    if tot <= rong or len(ims) == 1:
        lines = [ims]
    else:
        k = min(range(1, len(ims)), key=lambda k: abs(tot - 2 * sum(i.width for i in ims[:k])))
        lines = [ims[:k], ims[k:]]
    return cot([hang(l, gap=-6) for l in lines], gap=-26)


def the(spec):
    """Dựng ảnh một thẻ chữ từ JSON.
    spec = {"dong":[ {"chu":"3","co":230,"mau":"cam","nghieng":-6}, {"emoji":"😱","co":130} ],
            "hang":true}   # hang=true: xếp ngang; mặc định xếp dọc
    Mỗi phần tử có thể là {"chu":..} hoặc {"emoji":..}; "nghieng_ca" xoay cả khối."""
    parts = []
    for d in spec["dong"]:
        if "emoji" in d:
            parts.append(emoji(d["emoji"], d.get("co", 120)))
        else:
            parts.append(chu(d["chu"], d.get("co", 110), d.get("mau", "xanh"), d.get("vien", "trang"),
                             d.get("day"), True, d.get("nghieng", 0)))
    im = hang(parts, spec.get("gap", 8)) if spec.get("hang") else (
        parts[0] if len(parts) == 1 else cot(parts, spec.get("gap", -20)))
    if spec.get("nghieng_ca"):
        im = im.rotate(spec["nghieng_ca"], resample=Image.BICUBIC, expand=True)
    return im

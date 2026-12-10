# Giọng: lọc ồn nền, giảm ù/chói, de-ess, ấm nhẹ, nén nhẹ cho đều
# Dựng video tư vấn: cắt lặng, zoom chậm, thẻ chữ nhấn trên đầu, phụ đề trắng + từ vàng/đỏ, SFX, giọng -11 LUFS
import json, subprocess, sys, os, math, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
TOC = 1.1  # tốc độ phát (chị muốn nhanh hơn chút)
SRC = 'dl/IMG_1110.mov'
OUT = sys.argv[1] if len(sys.argv) > 1 else 'out/TuVan_vien_moi_xem_thu.mp4'
ONLY = sys.argv[2:]  # optional: list of output seconds -> only render stills
FONT = 'fonts/M.ttf'
VANG, DO, TRANG, VIEN = (255, 216, 74), (255, 59, 59), (255, 255, 255), (233, 199, 102)

# ---------- 1. CẮT (giây video thô) ----------
KEEP = [(3.08, 8.30), (10.05, 15.00), (15.00, 20.08), (20.72, 25.64),
        (26.45, 34.22), (34.36, 40.30), (40.98, 44.98), (46.40, 47.34)]
OFFS = []; acc = 0
for a, b in KEEP:
    OFFS.append(acc); acc += b - a
DUR = acc
def doi(t):  # raw -> out
    for (a, b), o in zip(KEEP, OFFS):
        if t < a: return o
        if t <= b: return o + t - a
    return DUR

# ---------- 2. PHỤ ĐỀ ----------
loi = json.load(open('loi.json'))
words = [w for s in loi for w in s['w']]
SUA = {(16.40, 'nhò'): 'nhồi', (16.64, 'nhát'): 'nhét', (18.62, 'nhò'): 'nhồi', (18.86, 'nhát'): 'nhét',
       (32.26, 'thử'): 'sắc', (32.44, 'thăm'): 'thâm', (41.42, 'nào'): 'nãy', (41.78, 'thì'): 'giờ',
       (42.10, 'tìm'): 'tư', (42.26, 'vấn'): 'vấn', (46.48, 'Ok'): 'Ok'}
ws = []
for a, b, t in words:
    t = t.strip(); core = t.rstrip(',.')
    k = (round(a, 2), core)
    if k in SUA: t = SUA[k] + t[len(core):]
    ws.append([a, b, t])
CHUNKS = ["Cảm giác sẽ tối hơn", "hình mẫu một chút xíu", "nhưng mà lòng môi của chị", "sẽ đẹp như vậy luôn",
 "Đối với cái viền môi", "của chị thì cái phần này", "nó tối lắm", "cho nên là em đi làm sao", "nó sáng nhẹ lên thôi",
 "Chứ em sẽ không cố", "nhồi nhét mực vào phần này", "môi của chị mà", "nhồi nhét mực vào cái phần này", "là nó sẽ bị",
 "đóng khung lại liền", "Đóng khung lại liền", "đối với khung môi của chị", "nếu mà đóng khung lại", "nó sẽ bị dày",
 "Cho nên em sẽ đi làm sao nè", "lòng môi em đi cho đậm", "cho tươi, cho đẹp", "nhưng mà cái viền", "thì em chỉ mix cái sắc thâm",
 "cho nó ửng ửng nhẹ lên thôi", "Môi của chị nó dừng lại ở đó", "là kết quả đẹp xuất sắc nhất", "chứ không thể nào đòi hỏi",
 "mà cái viền nó đẹp", "giống như cái lòng được", "Dạ, nãy giờ em tư vấn kỹ", "để chị có thể hình dung",
 "được cái kết quả của mình luôn á", "Ok nha"]
fixed = []; k = 0
for c in CHUNKS:
    n = len(c.split()); fixed.append((c, ws[k:k + n])); k += n
assert k == len(ws), (k, len(ws))
NHAN_VANG = ['tối hơn', 'lòng môi', 'đẹp', 'viền môi', 'sáng nhẹ', 'đậm', 'tươi', 'ửng', 'nhẹ lên',
             'xuất sắc nhất', 'kết quả', 'tư vấn kỹ', 'hình dung', 'khung môi']
NHAN_DO = ['nhồi nhét mực', 'đóng khung', 'dày', 'thâm']
PD = []
for txt, l in fixed:
    a = doi(l[0][0]); b = doi(l[-1][1]) + 0.12
    if txt == 'nó tối lắm': txt = 'nó tối'
    txt = {'Cảm giác sẽ tối hơn': 'Cảm giác chị sẽ tối hơn', 'hình mẫu một chút xíu': 'cái hình mẫu một chút xíu'}.get(txt, txt)  # chị dặn: chỉ để chữ "tối"
    PD.append({'a': round(a, 2), 'b': round(b, 2), 't': txt})
for i in range(len(PD) - 1):
    PD[i]['b'] = min(PD[i]['b'], PD[i + 1]['a'])
    if PD[i + 1]['a'] - PD[i]['b'] < 0.25: PD[i]['b'] = PD[i + 1]['a']
json.dump(PD, open('out/phu_de.json', 'w'), ensure_ascii=False, indent=1)

# ---------- font / vẽ ----------
_fc = {}
def font(sz, wt='Bold'):
    k = (sz, wt)
    if k not in _fc:
        f = ImageFont.truetype(FONT, sz); f.set_variation_by_name(wt); _fc[k] = f
    return _fc[k]

def bac(img_mask, box):  # tô bạc chuyển dọc
    x0, y0, x1, y1 = box
    g = np.linspace(0, 1, y1 - y0)[:, None]
    c1, c2, c3 = np.array([255, 255, 255]), np.array([200, 205, 214]), np.array([248, 248, 250])
    col = np.where(g < .55, c1 + (c2 - c1) * (g / .55), c2 + (c3 - c2) * ((g - .55) / .45))
    arr = np.repeat(col[:, :, None], 1, 2).transpose(0, 2, 1)
    return np.broadcast_to(col[:, None, :], (y1 - y0, x1 - x0, 3))

def ve_dong(doan, sz, wt='Bold', bong=True, gian=0, max_w=980, box=False):
    """doan: [(chữ, màu)] -> RGBA ảnh 1 dòng (tự thu nhỏ cho vừa)."""
    while True:
        f = font(sz, wt)
        ws_ = [f.getlength(t) + gian * len(t) for t, _ in doan]
        tw = sum(ws_)
        if tw <= max_w or sz < 30: break
        sz = int(sz * 0.94)
    asc, desc = f.getmetrics()
    pad = int(sz * 0.35)
    im = Image.new('RGBA', (int(tw) + pad * 2, asc + desc + pad * 2), (0, 0, 0, 0))
    color = Image.new('RGBA', im.size, (0, 0, 0, 0))
    mask_all = Image.new('L', im.size, 0)
    x = pad
    for (t, c), wd in zip(doan, ws_):
        m = Image.new('L', im.size, 0); d = ImageDraw.Draw(m)
        if gian:
            xx = x
            for ch in t: d.text((xx, pad), ch, font=f, fill=255); xx += f.getlength(ch) + gian
        else: d.text((x, pad), t, font=f, fill=255)
        if c == 'bac':
            fill = Image.fromarray(bac(None, (0, 0, im.size[0], im.size[1])).astype(np.uint8)).convert('RGBA')
        elif c == 'vang_dac':
            fill = Image.new('RGBA', im.size, VANG + (255,))
        else:
            fill = Image.new('RGBA', im.size, {'trang': TRANG, 'vang': VANG, 'do': DO, 'den': (20, 20, 20)}[c] + (255,))
        color.paste(fill, (0, 0), m); mask_all = Image.fromarray(np.maximum(np.array(mask_all), np.array(m)))
        x += wd
    if bong:
        sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
        sm = mask_all.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(sz * 0.08))
        sh.putalpha(sm.point(lambda v: min(255, int(v * 0.95))))
        im = Image.alpha_composite(im, sh)
        sh2 = Image.new('RGBA', im.size, (0, 0, 0, 0)); sh2.putalpha(mask_all.filter(ImageFilter.GaussianBlur(sz * 0.12)).point(lambda v: int(v * .6)))
        im2 = Image.new('RGBA', im.size, (0, 0, 0, 0)); im2.paste(sh2, (3, 5)); im = Image.alpha_composite(im2, im)
    im = Image.alpha_composite(im, color)
    if box:  # ô vàng chữ đen
        bb = mask_all.getbbox(); bx = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(bx)
        d.rounded_rectangle((bb[0] - 22, bb[1] - 14, bb[2] + 22, bb[3] + 14), 16, fill=VANG + (255,))
        txt = Image.new('RGBA', im.size, (20, 20, 20, 255)); bx.paste(txt, (0, 0), mask_all)
        im = bx
    return im

def nhan(t, dau, mau, sz=40):  # nhãn ✕/✓ trong ô màu
    f = font(sz, 'ExtraBold'); tw = f.getlength(t)
    r = int(sz * 0.62); padx = int(sz * .5); h = int(sz * 1.6)
    im = Image.new('RGBA', (int(tw + padx * 3 + r * 2), h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    col = DO if mau == 'do' else (46, 190, 110) if mau == 'xanh' else VANG
    d.rounded_rectangle((0, 0, im.size[0] - 1, h - 1), h // 2, fill=col + (255,))
    cx, cy = padx + r, h // 2
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, 255))
    lw = max(4, sz // 9); k = r * 0.45
    if dau == 'x':
        d.line((cx - k, cy - k, cx + k, cy + k), fill=col + (255,), width=lw); d.line((cx - k, cy + k, cx + k, cy - k), fill=col + (255,), width=lw)
    else:
        d.line((cx - k, cy, cx - k * .2, cy + k * .8, cx + k * 1.1, cy - k * .8), fill=col + (255,), width=lw, joint='curve')
    tc = (20, 20, 20) if mau == 'vang' else (255, 255, 255)
    d.text((cx + r + padx * .8, cy), t, font=f, fill=tc + (255,), anchor='lm')
    return im

# ---------- 3. THẺ CHỮ TRÊN ĐẦU (y 140–560: vùng tường, không che mặt) ----------
# mỗi thẻ: at/b theo giây ĐÃ CẮT; phần tử: (ảnh, y, vào sau bao lâu)
def the(at, b, items, panel=True, fade=True):
    return {'at': at, 'b': b, 'items': items, 'panel': panel, 'fade': fade}

THE = []
# HOOK
THE.append(the(0.0, 4.6, [
    (ve_dong([('TƯ VẤN THẬT CHO KHÁCH', 'vang_dac')], 32, 'SemiBold', gian=6), 175, 0.05),
    (ve_dong([('Viền môi ', 'trang'), ('tối màu', 'do')], 64, 'SemiBold'), 228, 0.15),
    (ve_dong([('phun sao cho ', 'bac'), ('ĐẸP?', 'vang')], 92, 'Black'), 312, 0.3),
]))
# Viền môi tối -> sáng nhẹ
t0 = doi(11.55)
THE.append(the(t0, doi(14.98), [
    (ve_dong([('VIỀN MÔI CỦA CHỊ', 'vang_dac')], 32, 'SemiBold', gian=6), 190, 0.0),
    (nhan('TỐI', 'x', 'do', 44), 255, 0.25),
    (ve_dong([('→ làm ', 'trang'), ('SÁNG NHẸ', 'vang'), (' lên', 'trang')], 66, 'ExtraBold'), 352, doi(14.08) - t0),
]))
# Sai lầm: nhồi nhét mực -> đóng khung, dày
t0 = doi(16.0)
THE.append(the(t0, doi(19.45), [
    (ve_dong([('EM KHÔNG LÀM', 'vang_dac')], 32, 'SemiBold', gian=6), 190, 0.0),
    (ve_dong([('Nhồi nhét mực', 'bac')], 86, 'Black'), 240, 0.15),
    (nhan('ĐÓNG KHUNG · DÀY MÔI', 'x', 'do', 42), 385, 0.9),
]))
# Đóng khung (nhắc lại) -> dày
t0 = doi(21.2)
THE.append(the(t0, doi(25.6), [
    (ve_dong([('NẾU ĐÓNG KHUNG', 'vang_dac')], 32, 'SemiBold', gian=6), 190, 0.0),
    (ve_dong([('môi sẽ bị ', 'trang'), ('DÀY', 'do')], 86, 'Black'), 240, doi(25.26) - t0 - 0.35),
]))
# Cách em làm: lòng môi đậm tươi đẹp + viền ửng nhẹ
t0 = doi(28.15)
THE.append(the(t0, doi(34.15), [
    (ve_dong([('CÁCH EM LÀM', 'vang_dac')], 32, 'SemiBold', gian=6), 175, 0.0),
    (ve_dong([('Lòng môi', 'trang')], 50, 'Bold'), 222, 0.1),
    (nhan('ĐẬM', 'v', 'vang', 38), 312, doi(29.28) - t0),
    (nhan('TƯƠI', 'v', 'vang', 38), 312, doi(29.76) - t0),
    (nhan('ĐẸP', 'v', 'vang', 38), 312, doi(30.22) - t0),
    (ve_dong([('Viền: ', 'trang'), ('ửng nhẹ', 'vang'), (' thôi', 'trang')], 56, 'ExtraBold'), 400, doi(32.94) - t0),
]))
# Kết quả
t0 = doi(35.9)
THE.append(the(t0, doi(39.2), [
    (ve_dong([('KẾT QUẢ', 'vang_dac')], 34, 'SemiBold', gian=8), 190, 0.0),
    (ve_dong([('ĐẸP XUẤT SẮC NHẤT', 'den')], 74, 'Black', box=True), 250, 0.4),
]))
# Kết: tư vấn kỹ
t0 = doi(42.1)
THE.append(the(t0, DUR, [
    (ve_dong([('Tư vấn kỹ', 'bac')], 86, 'Black'), 200, 0.0),
    (ve_dong([('để chị ', 'trang'), ('hình dung rõ kết quả', 'vang')], 52, 'Bold'), 330, doi(43.18) - t0),
], fade=False))

# tự xếp dòng: cắt sát chữ, xếp từ trên xuống (các item cùng y gốc = cùng hàng, xếp ngang)
def crop(im):
    bb = im.getchannel('A').point(lambda v: 255 if v > 8 else 0).getbbox()
    return im.crop((max(0, bb[0] - 6), max(0, bb[1] - 6), min(im.size[0], bb[2] + 6), min(im.size[1], bb[3] + 6)))
Y0, GAP = 128, 12
for c in THE:
    items = [(crop(im), y, v) for im, y, v in c['items']]
    rows = []
    for i, (im, y, v) in enumerate(items):
        if rows and rows[-1][0] == y: rows[-1][1].append(i)
        else: rows.append((y, [i]))
    ys = [0] * len(items); xs = [0] * len(items); cy = Y0
    for _, idx in rows:
        h = max(items[i][0].size[1] for i in idx); tot = sum(items[i][0].size[0] for i in idx) + 20 * (len(idx) - 1)
        x = (W - tot) // 2
        for i in idx:
            ys[i] = cy + (h - items[i][0].size[1]) // 2; xs[i] = x; x += items[i][0].size[0] + 20
        cy += h + GAP
    c['items'] = [(im, ys[i], v) for i, (im, y, v) in enumerate(items)]; c['xs'] = xs
    c['bot'] = cy

def ease(x): x = max(0., min(1., x)); return 1 - (1 - x) ** 3

def ve_the(c, t):
    lt = t - c['at']; out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    a_all = 1.0
    if c['fade'] and t > c['b'] - 0.25: a_all = max(0, (c['b'] - t) / 0.25)
    if c['panel']:
        vis = [(x, y, im) for (im, y, v), x in zip(c['items'], c['xs'])]
        x0 = min(x for x, y, im in vis) - 40; x1 = max(x + im.size[0] for x, y, im in vis) + 40
        y0 = Y0 - 22; y1 = c['bot'] + 8
        x0 = max(40, min(x0, 140)); x1 = min(W - 40, max(x1, W - 140))
        p = ease(lt / 0.3)
        pn = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(pn)
        d.rounded_rectangle((x0, y0, x1, y1), 34, fill=(12, 10, 10, int(150 * p)), outline=VIEN + (int(255 * p),), width=4)
        out = Image.alpha_composite(out, pn)
    for (im, y, v), x in zip(c['items'], c['xs']):
        p = ease((lt - v) / 0.32)
        if p <= 0: continue
        layer = im.copy()
        if p < 1: layer.putalpha(layer.getchannel('A').point(lambda q: int(q * p)))
        out.alpha_composite(layer, (int(x), int(y + 24 * (1 - p))))
    if a_all < 1: out.putalpha(out.getchannel('A').point(lambda q: int(q * a_all)))
    return out

# phụ đề: từ vàng/đỏ theo cụm
def to_mau(txt):
    low = txt.lower(); marks = [None] * len(txt)
    for lst, col in ((NHAN_VANG, 'vang'), (NHAN_DO, 'do')):
        for k in lst:
            i = low.find(k)
            while i >= 0:
                ok = (i == 0 or not low[i - 1].isalpha()) and (i + len(k) == len(low) or not low[i + len(k)].isalpha())
                if ok:
                    for j in range(i, i + len(k)): marks[j] = col
                i = low.find(k, i + 1)
    i = low.find("tối") if low == "nó tối" else -1  # tô đỏ chữ "tối"
    while i >= 0:
        for j in range(i, i + 3): marks[j] = "do"
        i = -1
    doan = []
    for ch, m in zip(txt, marks):
        m = m or 'trang'
        if doan and doan[-1][1] == m: doan[-1][0] += ch
        else: doan.append([ch, m])
    return [tuple(d) for d in doan]
PD_IM = [ve_dong(to_mau(p['t']), 64, 'Bold', max_w=960) for p in PD]
for p in PD: p['mau'] = [d for d in to_mau(p['t']) if d[1] != 'trang']

def ve_pd(t):
    for p, im in zip(PD, PD_IM):
        if p['a'] <= t < p['b']:
            lt = t - p['a']; pr = ease(lt / 0.12); sc = 0.92 + 0.08 * pr
            im2 = im.resize((int(im.size[0] * sc), int(im.size[1] * sc)), Image.LANCZOS)
            return im2, (W - im2.size[0]) // 2, 1500 - im2.size[1] // 2
    return None

# ---------- 4. ZOOM CHẬM (giây đã cắt) ----------
ZOOM = [(doi(16.0), 1.12, 2.4), (doi(28.2), 1.10, 2.6), (doi(35.9), 1.12, 2.2), (doi(41.1), 1.12, 'het')]
CEN = (0.5, 0.56)
def zoom_at(t):
    z = 1.0
    for at, m, giu in ZOOM:
        if t < at: continue
        lt = t - at
        if giu == 'het': return 1 + (m - 1) * ease(lt / 0.8)
        if lt < 0.6: z = 1 + (m - 1) * ease(lt / 0.6)
        elif lt < 0.6 + giu: z = m
        elif lt < 1.3 + giu: z = 1 + (m - 1) * (1 - ease((lt - 0.6 - giu) / 0.7))
    return z

def ve_overlay(t):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    for c in THE:
        if c['at'] <= t < c['b'] + (0 if c['fade'] else 1): ov = Image.alpha_composite(ov, ve_the(c, t))
    r = ve_pd(t)
    if r: ov.alpha_composite(r[0], (r[1], r[2]))
    return ov

def xu_ly(frame, t):
    z = zoom_at(t)
    if z > 1.001:
        cw, ch = W / z, H / z; cx, cy = W * CEN[0], H * CEN[1]
        x0 = min(max(cx - cw / 2, 0), W - cw); y0 = min(max(cy - ch / 2, 0), H - ch)
        frame = frame.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))
    fr = frame.convert('RGBA'); fr.alpha_composite(ve_overlay(t))
    return fr.convert('RGB')

# ---------- 5. VIDEO CẮT ----------
os.makedirs('out', exist_ok=True)
VF = "scale=1080:1920:flags=lanczos,unsharp=5:5:0.6:5:5:0.0,eq=contrast=1.03:saturation=1.03"
if not os.path.exists('work_cut.mp4'):
    if not os.path.exists('work_1080.mp4'):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', SRC, '-an', '-vf', VF + ',fps=30', '-c:v', 'libx264', '-crf', '12', '-preset', 'fast', '-pix_fmt', 'yuv420p', '-threads', '2', 'work_1080.mp4'], check=True)
    parts = ''.join(f"[0:v]trim={a}:{b},setpts=PTS-STARTPTS[v{i}];" for i, (a, b) in enumerate(KEEP))
    fc = "[0:v]split=%d" % len(KEEP) + ''.join(f"[s{i}]" for i in range(len(KEEP))) + ";" + parts.replace('[0:v]trim', 'TRIM')
    fc = "[0:v]split=%d" % len(KEEP) + ''.join(f"[s{i}]" for i in range(len(KEEP))) + ";" + ''.join(f"[s{i}]trim={a}:{b},setpts=PTS-STARTPTS[v{i}];" for i, (a, b) in enumerate(KEEP))
    fc += ''.join(f"[v{i}]" for i in range(len(KEEP))) + f"concat=n={len(KEEP)}:v=1:a=0[v]"
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', 'work_1080.mp4', '-filter_complex', fc, '-map', '[v]', '-c:v', 'libx264', '-crf', '13', '-preset', 'fast', '-pix_fmt', 'yuv420p', 'work_cut.mp4'], check=True)

def doc_khung(t):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', 'work_cut.mp4', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True)
    return Image.frombytes('RGB', (W, H), p.stdout)

if ONLY:
    for s in ONLY:
        xu_ly(doc_khung(float(s)), float(s)).resize((540, 960)).save(f'out/khung_{s}.jpg', quality=88)
    sys.exit()

# ---------- 6. ÂM ----------
SR = 48000
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', SRC, '-vn', '-ac', '1', '-ar', str(SR), 'work_a48.wav'], check=True)
subprocess.run([sys.executable, 'loc_on.py', 'work_a48.wav', 'work_a48_sach.wav', '2.0'], check=True)  # lọc ồn theo mẫu ồn thật
wv = wave.open('work_a48_sach.wav'); A = np.frombuffer(wv.readframes(wv.getnframes()), np.int16).astype(np.float32) / 32768
voice = []; F = int(0.012 * SR)
for a, b in KEEP:
    s = A[int(a * SR):int(b * SR)].copy(); r = np.linspace(0, 1, F)
    s[:F] *= r; s[-F:] *= r[::-1]; voice.append(s)
voice = np.concatenate(voice)
n = int(DUR * SR); voice = np.pad(voice, (0, max(0, n - len(voice))))[:n]

def sfx_ting():
    t = np.arange(int(0.9 * SR)) / SR
    return (np.sin(2 * np.pi * 1760 * t) * .6 + np.sin(2 * np.pi * 2640 * t) * .3 + np.sin(2 * np.pi * 3520 * t) * .15) * np.exp(-t * 6)
def sfx_whoosh():
    L = int(0.45 * SR); rng = np.random.default_rng(1); x = rng.standard_normal(L)
    out = np.zeros(L); y = 0; t = np.arange(L) / L
    a = 0.02 + 0.25 * np.sin(np.pi * t) ** 2
    for i in range(L): y += a[i] * (x[i] - y); out[i] = y
    return out * np.sin(np.pi * t) ** 1.5 * 3
def sfx_pop():
    t = np.arange(int(0.18 * SR)) / SR; f = 900 - 500 * t / 0.18
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 28)
def sfx_ketqua():
    t = np.arange(int(1.4 * SR)) / SR; s = np.zeros_like(t)
    for i, fq in enumerate([1046.5, 1318.5, 1568, 2093]):
        d = i * 0.07; m = t >= d; tt = t[m] - d
        s[m] += np.sin(2 * np.pi * fq * tt) * np.exp(-tt * 4) * .4
    return s
fx = np.zeros(n)
def dat(sig, at):
    i = int(max(0, at) * SR); j = min(n, i + len(sig)); fx[i:j] += sig[:j - i]
dat(sfx_ting(), 0.0)
for c in THE[1:-1]:
    dat(sfx_whoosh(), c['at'] - 0.08)
dat(sfx_ketqua(), THE[5]['at'] + 0.35)  # thẻ kết quả: chuông
dat(sfx_whoosh(), THE[-1]['at'] - 0.08)

def wav_ghi(path, x):
    x = np.clip(x, -1, 1); w = wave.open(path, 'w'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((x * 32767).astype(np.int16).tobytes()); w.close()
def lufs(path):
    p = subprocess.run(['ffmpeg', '-hide_banner', '-i', path, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True)
    line = [l for l in p.stderr.splitlines() if l.strip().startswith('I:')][-1]
    return float(line.split()[1])
wav_ghi('work_voice.wav', voice / max(1e-6, np.abs(voice).max()) * 0.5)
wav_ghi('work_fx.wav', fx / max(1e-6, np.abs(fx).max()) * 0.5)
# giọng -11 LUFS (loudnorm 2 lượt), SFX thấp hơn giọng 22 dB
p = subprocess.run(['ffmpeg', '-hide_banner', '-i', 'work_voice.wav', '-af', 'highpass=f=100,highpass=f=100,equalizer=f=250:t=q:w=1.2:g=-4,equalizer=f=500:t=q:w=1.5:g=-2,equalizer=f=1200:t=q:w=4:g=4,equalizer=f=2000:t=q:w=1.2:g=2.5,aexciter=amount=1.5:drive=4:blend=0:freq=2500:ceil=12000,deesser=i=0.4,acompressor=threshold=0.125:ratio=2:attack=25:release=300:knee=8,loudnorm=I=-11:TP=-1:LRA=9:print_format=json', '-f', 'null', '-'], capture_output=True, text=True)
js = json.loads(p.stderr[p.stderr.rfind('{'):])
lv = f"highpass=f=100,highpass=f=100,equalizer=f=250:t=q:w=1.2:g=-4,equalizer=f=500:t=q:w=1.5:g=-2,equalizer=f=1200:t=q:w=4:g=4,equalizer=f=2000:t=q:w=1.2:g=2.5,aexciter=amount=1.5:drive=4:blend=0:freq=2500:ceil=12000,deesser=i=0.4,acompressor=threshold=0.125:ratio=2:attack=25:release=300:knee=8,loudnorm=I=-11:TP=-1:LRA=9:measured_I={js['input_i']}:measured_TP={js['input_tp']}:measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true"
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', 'work_voice.wav', '-af', lv + ',aresample=48000', 'work_voice_n.wav'], check=True)
gfx = -33 - lufs('work_fx.wav')
gm = -35 - lufs('nhac_nen.wav')  # nhạc thấp hơn giọng 24 dB
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', 'work_voice_n.wav', '-i', 'work_fx.wav', '-i', 'nhac_nen.wav', '-filter_complex',
                f"[1:a]volume={gfx}dB,aformat=channel_layouts=stereo[f];[2:a]lowpass=f=7000,volume={gm}dB,aformat=channel_layouts=stereo[m];"
                f"[0:a]aformat=channel_layouts=stereo[v];[v][f][m]amix=inputs=3:normalize=0[a]",
                '-map', '[a]', '-ar', '48000', 'work_mix0.wav'], check=True)
p = subprocess.run(['ffmpeg', '-hide_banner', '-i', 'work_mix0.wav', '-af', 'loudnorm=I=-11:TP=-1:LRA=9:print_format=json', '-f', 'null', '-'], capture_output=True, text=True)
js = json.loads(p.stderr[p.stderr.rfind('{'):])
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', 'work_mix0.wav', '-af',
                f"loudnorm=I=-11:TP=-1:LRA=9:measured_I={js['input_i']}:measured_TP={js['input_tp']}:measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true,aresample=48000",
                'work_mix.wav'], check=True)

# ---------- 7. DỰNG ----------
NF = int(round(DUR * FPS))
dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', 'work_cut.mp4', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                        '-i', 'work_mix.wav', '-filter_complex', f'[0:v]setpts=PTS/{TOC},fps=30[v];[1:a]atempo={TOC}[a]', '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium',
                        '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '256k', '-shortest', '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
for i in range(NF):
    raw = dec.stdout.read(W * H * 3)
    if len(raw) < W * H * 3: break
    enc.stdin.write(xu_ly(Image.frombytes('RGB', (W, H), raw), i / FPS).tobytes())
    if i % 150 == 0: print('khung', i, '/', NF, flush=True)
enc.stdin.close(); enc.wait(); dec.terminate()
print('XONG', OUT, 'dài', round(DUR, 2), 's | SFX gain', round(gfx, 1), 'dB | LUFS ra', lufs(OUT))

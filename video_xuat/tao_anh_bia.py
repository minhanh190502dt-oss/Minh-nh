import subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
src = open('build_v2.py').read(); exec(src[:src.index('# ---------- 3.')])
p = subprocess.run(['ffmpeg','-v','error','-ss','7.0','-i','work_1080.mp4','-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True,check=True)
im = Image.frombytes('RGB',(W,H),p.stdout)
z=1.18; cw,ch=W/z,H/z; x0=(W-cw)*0.35; y0=(H-ch)*0.95
im = im.resize((W,H),Image.LANCZOS,box=(x0,y0,x0+cw,y0+ch))
im = ImageEnhance.Brightness(im).enhance(1.04)
im = im.convert('RGBA')
# dải tối phía dưới cho chữ dễ đọc
g = np.zeros((H,W),np.uint8); yy=np.arange(H)
a = np.clip((yy-1150)/400,0,1)**1.3*215; g[:]=a[:,None].astype(np.uint8)
sh = Image.new('RGBA',(W,H),(8,6,6,0)); sh.putalpha(Image.fromarray(g)); im = Image.alpha_composite(im,sh)
def dat(layer, y):
    im.alpha_composite(layer, ((W-layer.size[0])//2, y)); return y + layer.size[1]
def crop(l):
    bb=l.getchannel('A').point(lambda v:255 if v>8 else 0).getbbox(); return l.crop((max(0,bb[0]-6),max(0,bb[1]-6),bb[2]+6,bb[3]+6))
y = 1290
y = dat(crop(ve_dong([('TƯ VẤN THẬT CHO KHÁCH','vang_dac')],38,'SemiBold',gian=7)), y) + 18
y = dat(crop(ve_dong([('VIỀN MÔI ','bac'),('THÂM','do')],138,'Black',max_w=1000)), y) + 16
y = dat(crop(ve_dong([('phun sao cho ĐẸP?','den')],86,'Black',box=True,max_w=980)), y) + 30
y = dat(crop(ve_dong([('Lòng môi ','trang'),('đậm · tươi','vang'),(' – viền ','trang'),('ửng nhẹ','vang')],48,'Bold',max_w=980)), y)
# viền vàng mảnh quanh ảnh
d = ImageDraw.Draw(im); d.rounded_rectangle((24,24,W-25,H-25),40,outline=VIEN+(255,),width=5)
im.convert('RGB').save('out/anh_bia.jpg',quality=95); print('ok', y)

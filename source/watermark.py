"""Mika 自拍照片浮水印（2026-11-28 Mika 定案）
用法：python3 watermark.py 原圖.jpg [輸出.jpg]
樣式：右下角白色「MIKA CHECK-IN」（Noto Sans CJK Bold、字距加寬）＋下方萊姆綠 #C7F000 短線＋淡陰影。
大小依照片寬度等比例（以寬 1448 為基準：字 30px、右邊距 40px、下邊距 44px）。
商家提供的照片不加這個浮水印，改用網站上的「照片提供：○○」小字。
"""
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"

def watermark(im):
    im = im.convert("RGB"); W, H = im.size; s = W / 1448
    f = ImageFont.truetype(FONT, max(10, int(30 * s)), index=0)
    txt = "MIKA CHECK-IN"; sp = int(5 * s)
    widths = [f.getbbox(c)[2] - f.getbbox(c)[0] if c != " " else int(10 * s) for c in txt]
    tw = sum(widths) + sp * (len(txt) - 1); th = int(30 * s)
    x0 = W - tw - int(40 * s); y0 = H - th - int(44 * s)
    bar = (x0, y0 + th + int(12 * s), x0 + int(36 * s), y0 + th + int(17 * s))
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    x = x0
    for c, w in zip(txt, widths):
        ds.text((x, y0), c, font=f, fill=(0, 0, 0, 150)); d.text((x, y0), c, font=f, fill=(255, 255, 255, 235)); x += w + sp
    ds.rectangle(bar, fill=(0, 0, 0, 150)); d.rectangle(bar, fill=(199, 240, 0, 255))
    sh = sh.filter(ImageFilter.GaussianBlur(4 * s))
    return Image.alpha_composite(Image.alpha_composite(im.convert("RGBA"), sh), lay).convert("RGB")

if __name__ == "__main__":
    src = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else src.rsplit(".", 1)[0] + "_浮水印.jpg"
    watermark(Image.open(src)).save(out, quality=92); print(out)

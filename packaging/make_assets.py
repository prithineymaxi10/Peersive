"""Builds every logo file from the one master drawing, branding/peersive-logo.svg."""
import io
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
SVG = ROOT / "branding" / "peersive-logo.svg"
INDIGO, TEAL, NAVY = (79, 70, 229), (20, 160, 170), (11, 15, 26)


def font(size: int, bold=True):
    for name in (["DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"] if bold else ["DejaVuSans.ttf", "arial.ttf", "Arial.ttf"]):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def gradient(w, h, a, b):
    im = Image.new("RGB", (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            t = (x / w * 0.55 + y / h * 0.45)
            px[x, y] = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return im


def leaf(d, base, tip, width, fill):
    """A pointed leaf from base to tip, drawn as a smooth lens."""
    import math
    (x0, y0), (x1, y1) = base, tip
    L = math.hypot(x1 - x0, y1 - y0)
    nx, ny = -(y1 - y0) / L, (x1 - x0) / L
    pts = []
    for i in range(0, 41):
        t = i / 40
        w = math.sin(math.pi * t) ** 0.8 * width
        pts.append((x0 + (x1 - x0) * t + nx * w, y0 + (y1 - y0) * t + ny * w))
    for i in range(40, -1, -1):
        t = i / 40
        w = math.sin(math.pi * t) ** 0.8 * width
        pts.append((x0 + (x1 - x0) * t - nx * w, y0 + (y1 - y0) * t - ny * w))
    d.polygon(pts, fill=fill)


def sprout(d: ImageDraw.ImageDraw, cx, cy, s, fill=(255, 255, 255)):
    """A small seedling: a stem and two leaves."""
    d.line([(cx, cy + s * 0.5), (cx, cy + s * 0.02)], fill=fill, width=max(2, int(s * 0.09)))
    leaf(d, (cx, cy + s * 0.08), (cx - s * 0.58, cy - s * 0.34), s * 0.17, fill)
    leaf(d, (cx, cy + s * 0.02), (cx + s * 0.55, cy - s * 0.5), s * 0.19, fill)


def icon(size=512):
    """The logo (a shield with a time ring and a growing leaf) on a transparent background."""
    import cairosvg
    png = cairosvg.svg2png(url=str(SVG), output_width=size * 2, output_height=size * 2)
    return Image.open(io.BytesIO(png)).convert("RGBA").resize((size, size), Image.LANCZOS)


def wizard_images():
    """The two pictures the Windows installer shows (BMP, as Inno Setup wants): a tall side panel and a small corner logo."""
    big = gradient(164, 314, (30, 27, 92), (15, 120, 140))
    ic = icon(112)
    big = big.convert("RGBA"); big.alpha_composite(ic, (26, 40))
    d = ImageDraw.Draw(big)
    d.text((82, 175), "Peersive", font=font(21), fill=(255, 255, 255), anchor="mm")
    d.text((82, 200), "Your time,\nkept private.", font=font(11, False), fill=(205, 214, 240), anchor="mm", align="center")
    big.convert("RGB").save(OUT / "wizard_large.bmp")
    small = Image.new("RGBA", (55, 55), (255, 255, 255, 255)); small.alpha_composite(icon(48), (4, 4))
    small.convert("RGB").save(OUT / "wizard_small.bmp")


def splash(w=520, h=320):
    S = 2
    im = Image.new("RGB", (w * S, h * S), NAVY)
    g = gradient(w * S, h * S, (30, 27, 92), (9, 12, 24))
    im.paste(g, (0, 0))
    glow = Image.new("RGB", im.size, (0, 0, 0))
    ImageDraw.Draw(glow).ellipse([w * S * 0.55, -h * S * 0.5, w * S * 1.3, h * S * 0.55], fill=(60, 160, 190))
    im = Image.blend(im, glow.filter(ImageFilter.GaussianBlur(70 * S)), 0.35)
    ic = icon(96 * S)
    im.paste(ic, ((w * S - ic.width) // 2, 52 * S), ic)
    d = ImageDraw.Draw(im)
    f = font(34 * S)
    d.text((w * S / 2, 176 * S), "Peersive", font=f, fill=(255, 255, 255), anchor="mm")
    d.text((w * S / 2, 206 * S), "Your time, kept private.", font=font(13 * S, False), fill=(170, 180, 215), anchor="mm")
    d.text((w * S / 2, 268 * S), "Starting up. The first start can take a few seconds.", font=font(11 * S, False), fill=(120, 132, 175), anchor="mm")
    return im.resize((w, h), Image.LANCZOS)


if __name__ == "__main__":
    ic = icon(512)
    ic.save(OUT / "peersive.png")
    ic.save(OUT / "peersive.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    splash().save(OUT / "splash.png")
    wizard_images()
    (ROOT / "browser-bridge" / "icons").mkdir(exist_ok=True)
    for n in (16, 32, 48, 128):
        icon(n if n > 16 else 64).resize((n, n), Image.LANCZOS).save(ROOT / "browser-bridge" / "icons" / f"icon{n}.png")
    shutil.copy(SVG, ROOT / "web-src" / "public" / "favicon.svg")
    print("written:", *(p.name for p in sorted(OUT.glob("*.p*g")) + sorted(OUT.glob("*.ico"))))

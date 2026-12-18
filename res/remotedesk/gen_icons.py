"""RemoteDesk icon generator (AzriaSolutions).

Derives every app icon from the real AzriaSolutions leaf mark. Nothing is drawn:
the leaf is cut out of the official logo image and placed on a white background.

  python res/remotedesk/gen_icons.py extract <logo-icon.png>   # refresh leaf-source.png
  python res/remotedesk/gen_icons.py                            # regenerate all icons

Requires Pillow. Run from the repository root.
"""
import base64
import io
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
LEAF = HERE / "leaf-source.png"
WHITE = (255, 255, 255, 255)


def extract(src):
    """Cut the leaf out of the 1536px official logo (leaf above the wordmark)."""
    im = Image.open(src).convert("RGB").crop((440, 250, 1100, 1082))
    px = im.load()
    w, h = im.size
    out = Image.new("RGBA", (w, h))
    op = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            mx, mn = max(r, g, b), min(r, g, b)
            sat = mx - mn                       # grey drop shadow has ~0 saturation
            dark = 255 - mn                     # distance from the white page
            a = max(0, min(255, int((dark - 18) * 6))) if sat > 14 else 0
            op[x, y] = (r, g, b, a)
    out = out.crop(out.getbbox())
    out.save(LEAF)
    print("leaf", out.size)


def leaf_on(size, leaf_h_ratio, bg=WHITE, mask=None):
    """Square canvas with the leaf centred, leaf height = ratio * size."""
    leaf = Image.open(LEAF).convert("RGBA")
    lh = round(size * leaf_h_ratio)
    lw = round(leaf.width * lh / leaf.height)
    leaf = leaf.resize((lw, lh), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), bg)
    canvas.alpha_composite(leaf, ((size - lw) // 2, (size - lh) // 2))
    if mask == "round":
        m = Image.new("L", (size * 4, size * 4), 0)
        ImageDraw.Draw(m).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
        canvas.putalpha(m.resize((size, size), Image.LANCZOS))
    elif mask == "squircle":
        m = Image.new("L", (size * 4, size * 4), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, size * 4 - 1, size * 4 - 1), radius=size * 4 * 0.2, fill=255)
        canvas.putalpha(m.resize((size, size), Image.LANCZOS))
    return canvas


def silhouette(size, ratio=0.92):
    """White leaf silhouette on transparent (Android status-bar icon)."""
    rgba = leaf_on(size, ratio, bg=(0, 0, 0, 0))
    a = rgba.getchannel("A")
    return Image.merge("LA", (Image.new("L", (size, size), 255), a))


def save(img, rel):
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    img.save(p)
    print("wrote", rel)


def ico(rel, sizes):
    base = leaf_on(256, 0.84)
    p = ROOT / rel
    base.save(p, format="ICO", sizes=[(s, s) for s in sizes])
    print("wrote", rel)


def wordmark(font_path):
    """In-app logo (max 300x60 logical px, rendered 3x): leaf + RemoteDesk / by AzriaSolutions."""
    for name, fg, sub in (("logo_light.png", (15, 60, 60, 255), (107, 114, 128, 255)),
                          ("logo_dark.png", (255, 255, 255, 255), (200, 206, 214, 255)),
                          ("logo.png", (15, 60, 60, 255), (107, 114, 128, 255))):
        H = 180
        leaf = Image.open(LEAF).convert("RGBA")
        lw = round(leaf.width * H / leaf.height)
        leaf = leaf.resize((lw, H), Image.LANCZOS)
        big = ImageFont.truetype(font_path, 96)
        small = ImageFont.truetype(font_path, 42)
        try:
            big.set_variation_by_axes([700]); small.set_variation_by_axes([400])
        except Exception:
            pass
        tw = max(big.getbbox("RemoteDesk")[2], small.getbbox("by AzriaSolutions")[2])
        img = Image.new("RGBA", (lw + 36 + tw + 6, H), (0, 0, 0, 0))
        img.alpha_composite(leaf, (0, 0))
        d = ImageDraw.Draw(img)
        d.text((lw + 36, 4), "RemoteDesk", font=big, fill=fg)
        d.text((lw + 38, 118), "by AzriaSolutions", font=small, fill=sub)
        save(img, f"flutter/assets/{name}")


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "extract":
        return extract(sys.argv[2])
    res = "flutter/android/app/src/main/res"
    for dpi, launcher, fg, stat in (("mdpi", 48, 108, 24), ("hdpi", 72, 162, 36), ("xhdpi", 96, 216, 48),
                                    ("xxhdpi", 144, 324, 72), ("xxxhdpi", 192, 432, 96)):
        save(leaf_on(launcher, 0.72, mask="squircle"), f"{res}/mipmap-{dpi}/ic_launcher.png")
        save(leaf_on(launcher, 0.68, mask="round"), f"{res}/mipmap-{dpi}/ic_launcher_round.png")
        # adaptive foreground: safe zone is the centre 66/108, keep the leaf inside it
        save(leaf_on(fg, 0.50, bg=(0, 0, 0, 0)), f"{res}/mipmap-{dpi}/ic_launcher_foreground.png")
        save(silhouette(stat), f"{res}/mipmap-{dpi}/ic_stat_logo.png")
    # Android floating window button (replaces the upstream vector logo)
    save(leaf_on(128, 0.70, mask="round"), f"{res}/drawable/floating_window.png")
    # in-app icon + desktop/tray resources
    save(leaf_on(512, 0.84), "flutter/assets/icon.png")
    buf = io.BytesIO(); leaf_on(256, 0.84).save(buf, format="PNG")
    (ROOT / "flutter/assets/icon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="256" height="256" viewBox="0 0 256 256">'
        '<image width="256" height="256" xlink:href="data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode() + '"/></svg>\n',
        encoding="utf-8")
    print("wrote flutter/assets/icon.svg")
    save(leaf_on(1024, 0.80), "res/icon.png")
    for s, rel in ((32, "res/32x32.png"), (64, "res/64x64.png"), (128, "res/128x128.png"), (256, "res/128x128@2x.png")):
        save(leaf_on(s, 0.86), rel)
    ico("res/icon.ico", [16, 24, 32, 48, 64, 128, 256])
    ico("res/tray-icon.ico", [16, 24, 32, 48])
    ico("flutter/windows/runner/resources/app_icon.ico", [16, 24, 32, 48, 64, 128, 256])
    if len(sys.argv) > 2 and sys.argv[1] == "wordmark":
        wordmark(sys.argv[2])


if __name__ == "__main__":
    main()

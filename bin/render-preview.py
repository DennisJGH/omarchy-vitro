"""Build the Vitro theme preview (preview.png) from four window screenshots.

The windows are captured with `omarchy agent look app` while Vitro is the
current theme, then laid out 2 x 2 on a Vitro wallpaper with Vitro's window
look: rounded corners, a soft shadow, a thin light edge and a little glass.

Usage: python3 -I render-preview.py <captures-dir> <bar.png> <out.png>
The captures dir holds pv-about.png, pv-btop.png, pv-nvim.png, pv-files.png.
"""
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 2560, 1440
TOP, MARGIN, GAP, RADIUS = 30, 18, 14, 14
THEME = Path.home() / ".config/omarchy/themes/vitro"


def rounded(w, h, r, s=4):
    mask = Image.new("L", (w * s, h * s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * s - 1, h * s - 1), r * s, fill=255)
    return mask.resize((w, h), Image.LANCZOS)


def main(captures, bar_path, out):
    bg = Image.open(THEME / "backgrounds/1-dusk.jpg").convert("RGB").resize((W, H))
    canvas = bg.convert("RGBA")
    blurred = bg.filter(ImageFilter.GaussianBlur(28)).convert("RGBA")
    ww = (W - 2 * MARGIN - GAP) // 2
    wh = (H - TOP - 2 * MARGIN - GAP) // 2
    names = ["pv-about.png", "pv-btop.png", "pv-nvim.png", "pv-files.png"]
    for i, name in enumerate(names):
        x = MARGIN + (i % 2) * (ww + GAP)
        y = TOP + MARGIN + (i // 2) * (wh + GAP)
        win = Image.open(captures / name).convert("RGBA").resize((ww, wh), Image.LANCZOS)
        mask = rounded(ww, wh, RADIUS)
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        shadow_alpha = Image.new("L", (W, H), 0)
        shadow_alpha.paste(mask.point(lambda v: v * 0.42), (x, y + 12))
        shadow.putalpha(shadow_alpha.filter(ImageFilter.GaussianBlur(22)))
        canvas.alpha_composite(shadow)
        frame = Image.blend(blurred.crop((x, y, x + ww, y + wh)), win, 0.94)
        frame.putalpha(mask)
        canvas.alpha_composite(frame, (x, y))
        inner = Image.new("L", (ww, wh), 0)
        inner.paste(rounded(ww - 2, wh - 2, RADIUS - 1), (1, 1))
        # The focused window (top right) has the brighter edge.
        edge = Image.new("RGBA", (ww, wh), (255, 255, 255, 46 if i == 1 else 30))
        edge.putalpha(ImageChops.subtract(mask, inner))
        canvas.alpha_composite(edge, (x, y))
    # The bar is see-through: only its text and icons go over the wallpaper.
    bar = Image.open(bar_path).convert("RGBA").resize((W, TOP))
    ink = bar.convert("L").point(lambda v: 255 if v > 60 else 0).filter(ImageFilter.MaxFilter(3))
    layer = Image.new("RGBA", (W, TOP), (0, 0, 0, 0))
    layer.paste(bar, (0, 0), ink)
    canvas.alpha_composite(layer, (0, 0))
    canvas.convert("RGB").save(out)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2], sys.argv[3])

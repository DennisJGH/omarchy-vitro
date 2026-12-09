"""Give every installed app a Vitro icon, made from the app's own icon.

This works like macOS: an icon that is already a full square tile is cut to
the Vitro squircle shape. Any other icon (a logo on a clear background, a
circle, a odd shape) is placed on a plain Vitro tile. Every result gets the
same shadow, light edge and gloss, so all apps look like one family.

Nothing is drawn by hand, so a newly installed app fits in after the next run.
Icons drawn by hand in the theme's icons/ folder win over generated ones.

Output: one <icon name>.svg per app in the "vitro" icon set folder, which
`vitro icons on` then links in place of the original icons.

Usage: python3 -I vitro-autoicons.py [--force]
"""
import base64
import configparser
import hashlib
import io
import json
import math
import re
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HOME = Path.home()
OUT = HOME / ".config/omarchy/icons/vitro"
HANDMADE = HOME / ".config/omarchy/themes/vitro/icons"
CACHE = HOME / ".cache/vitro-icons"
STYLE_FILE = HOME / ".local/state/vitro/icon-style"
THEME_COLORS = HOME / ".local/state/omarchy/current/theme/colors.toml"
STATE_ICONS = str(HOME / ".local/state/omarchy")

S = 512            # canvas
TILE = 412         # macOS grid: the tile is about 80% of the canvas
TX, TY = (S - TILE) // 2, 44
SS = 4             # supersampling for smooth edges

APP_DIRS = [
    Path("/usr/share/applications"),
    HOME / ".local/share/applications",
    Path("/var/lib/flatpak/exports/share/applications"),
    HOME / ".local/share/flatpak/exports/share/applications",
]
ICON_ROOTS = [
    HOME / ".local/share/icons/hicolor",
    HOME / ".local/share/flatpak/exports/share/icons/hicolor",
    Path("/var/lib/flatpak/exports/share/icons/hicolor"),
    Path("/usr/share/icons/hicolor"),
]
PIXMAPS = [Path("/usr/share/pixmaps")]
OTHER_THEMES = [Path("/usr/share/icons") / t for t in ("breeze", "Adwaita", "AdwaitaLegacy", "HighContrast")]


# ---------------------------------------------------------------- finding icons

TITLES = {}  # icon name -> app name, for monograms


def icon_names():
    names = set()
    for d in APP_DIRS:
        for f in sorted(d.glob("*.desktop")) if d.is_dir() else []:
            cp = configparser.RawConfigParser(strict=False, interpolation=None)
            try:
                cp.read(f, encoding="utf-8")
                icon = cp.get("Desktop Entry", "Icon", fallback="").strip()
            except Exception:
                continue
            # An entry already pointed at a Vitro icon (see adopt_paths) keeps
            # its own picture in X-Vitro-Icon.
            if icon.startswith(ADOPTED):
                original = cp.get("Desktop Entry", "X-Vitro-Icon", fallback="")
                if original and Path(original).exists():
                    EXTRA[icon] = Path(original)
            if icon and "/" not in icon:
                names.add(icon)
                TITLES.setdefault(icon, cp.get("Desktop Entry", "Name", fallback="").strip())
    return names | set(EXTRA)


ADOPTED = "vitro-app-"


def adopt_paths():
    """An entry that names its icon by a file path (Icon=/some/icon.png) can't
    be reached by an icon set. A copy of the entry in the user's applications
    folder gets an icon name instead, and keeps the path in X-Vitro-Icon."""
    local = HOME / ".local/share/applications"
    for d in APP_DIRS:
        for f in sorted(d.glob("*.desktop")) if d.is_dir() else []:
            try:
                lines = f.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            icon_at = next((i for i, l in enumerate(lines) if l.startswith("Icon=")), None)
            if icon_at is None:
                continue
            path = lines[icon_at][5:].strip()
            if not path.startswith("/") or not Path(path).exists():
                continue
            target = local / f.name
            if d != local and target.exists():
                continue  # the user's own copy wins
            name = ADOPTED + re.sub(r"[^A-Za-z0-9.-]+", "-", f.stem)
            lines[icon_at] = f"Icon={name}"
            # Only the main section holds the original path.
            lines.insert(icon_at + 1, f"X-Vitro-Icon={path}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("\n".join(lines) + "\n", encoding="utf-8")


# Apps whose entry names no icon at all, by desktop file name, and the Vitro
# icon to give them.
NAMELESS = {"synara.desktop": "synara"}


def adopt_nameless():
    """A copy of such an entry in the user's applications folder names the Vitro
    icon. It is written again from the system entry whenever that changes."""
    local = HOME / ".local/share/applications"
    for file, icon in NAMELESS.items():
        src = Path("/usr/share/applications") / file
        target = local / file
        if not src.exists():
            continue
        if target.exists() and "X-Vitro-Added=true" not in target.read_text(encoding="utf-8"):
            continue  # the user's own copy wins
        lines = src.read_text(encoding="utf-8").splitlines()
        if any(l.startswith("Icon=") for l in lines):
            continue
        at = lines.index("[Desktop Entry]") + 1 if "[Desktop Entry]" in lines else 0
        lines[at:at] = [f"Icon={icon}", "X-Vitro-Added=true"]
        text = "\n".join(lines) + "\n"
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")


def restore_paths():
    """Undo adopt_paths: put the original icon path back."""
    local = HOME / ".local/share/applications"
    for f in sorted(local.glob("*.desktop")) if local.is_dir() else []:
        text = f.read_text(encoding="utf-8")
        if "X-Vitro-Added=true" in text:
            f.unlink()
            continue
        m = re.search(r"^X-Vitro-Icon=(.*)$", text, re.M)
        if not m:
            continue
        text = re.sub(r"^Icon=vitro-app-.*$", "Icon=" + m.group(1), text, count=1, flags=re.M)
        text = re.sub(r"^X-Vitro-Icon=.*\n", "", text, flags=re.M)
        f.write_text(text, encoding="utf-8")


def is_ours(p):
    """A link made by an Omarchy icon set, not the app's own icon."""
    try:
        return p.is_symlink() and os.path.realpath(p).startswith(STATE_ICONS)
    except OSError:
        return True


# Icons the shell asks for that are not an app's own: the generic app icon
# for an app with no icon.
EXTRA = {
    "application-x-executable": Path("/usr/share/icons/Adwaita/scalable/mimetypes/application-x-executable.svg"),
    # Synara's desktop entry names no icon, so the dock looks it up by its
    # window class.
    # Synara's official macOS icon (MIT, see ../sources/LICENSE-synara.txt).
    "synara": HOME / ".config/omarchy/themes/vitro/sources/synara.png",
    "printer": Path("/usr/share/icons/Adwaita/scalable/devices/printer.svg"),
}


def find_source(name):
    """The app's own best icon: scalable first, then the largest bitmap."""
    if name in EXTRA and EXTRA[name].exists():
        return EXTRA[name]
    for root in ICON_ROOTS:
        svg = root / "scalable/apps" / f"{name}.svg"
        if svg.exists() and not is_ours(svg):
            return svg
    best, best_size = None, 0
    for root in ICON_ROOTS:
        if not root.is_dir():
            continue
        for size_dir in root.iterdir():
            try:
                size = int(size_dir.name.split("x")[0])
            except ValueError:
                continue
            png = size_dir / "apps" / f"{name}.png"
            if size > best_size and png.exists() and not is_ours(png):
                best, best_size = png, size
    if best:
        return best
    for d in PIXMAPS + [HOME / ".local/share/icons"]:
        for ext in ("svg", "png"):
            p = d / f"{name}.{ext}"
            if p.exists() and not is_ours(p):
                return p
    # Last, other icon themes: a scalable picture, else the largest bitmap.
    best, best_size = None, 0
    for theme in OTHER_THEMES:
        for p in theme.rglob(f"{name}.*") if theme.is_dir() else []:
            if p.suffix == ".svg" and "symbolic" not in p.parts:
                return p
            if p.suffix == ".png":
                size = max((int(x) for x in re.findall(r"\d+", str(p.relative_to(theme)))), default=0)
                if size > best_size:
                    best, best_size = p, size
    return best


def load(src, size=S * 2):
    if src.suffix == ".svg":
        png = subprocess.run(
            ["rsvg-convert", "-w", str(size), "-h", str(size), "-a", str(src)],
            capture_output=True, check=True,
        ).stdout
        img = Image.open(io.BytesIO(png))
    else:
        img = Image.open(src)
    img = img.convert("RGBA")
    if max(img.size) != size:
        img = img.resize((size, size) if img.size[0] == img.size[1] else
                         (round(img.size[0] * size / max(img.size)), round(img.size[1] * size / max(img.size))),
                         Image.LANCZOS)
    return img


# ---------------------------------------------------------------- drawing

def squircle_mask(w, h, n=5.0):
    """An antialiased continuous-corner squircle, as an L mask."""
    big = Image.new("L", (w * SS, h * SS), 0)
    rx, ry = w * SS / 2, h * SS / 2
    pts = []
    for i in range(720):
        t = 2 * math.pi * i / 720
        c, s = math.cos(t), math.sin(t)
        pts.append((rx + rx * math.copysign(abs(c) ** (2 / n), c),
                    ry + ry * math.copysign(abs(s) ** (2 / n), s)))
    ImageDraw.Draw(big).polygon(pts, fill=255)
    return big.resize((w, h), Image.LANCZOS)


MASK = squircle_mask(TILE, TILE)


def vertical(w, h, top, bottom):
    """A top-to-bottom gradient between two RGBA colors."""
    col = Image.new("RGBA", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        col.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    return col.resize((w, h))


def classify(img):
    """'tile' when the icon already fills a square, else 'glyph'."""
    alpha = img.getchannel("A")
    box = alpha.point(lambda a: 255 if a > 24 else 0).getbbox()
    if not box:
        return "glyph", None
    # The solid part decides, so an icon's own soft shadow does not count.
    solid = alpha.point(lambda a: 255 if a > 200 else 0).getbbox()
    if solid:
        box = solid
    w, h = box[2] - box[0], box[3] - box[1]
    crop = alpha.crop(box).point(lambda a: 255 if a > 200 else 0)
    cover = sum(crop.histogram()[255:]) / float(w * h)
    square = abs(w - h) / max(w, h) < 0.1
    # A rounded square covers about 0.9 of its box, a circle about 0.785.
    # The corners decide it: a tile is filled near its corners, a circle not.
    cx, cy = box[0] + w * 0.12, box[1] + h * 0.12
    corner = alpha.getpixel((int(cx), int(cy))) > 200
    if square and cover > 0.86 and corner and w > img.size[0] * 0.6:
        return "tile", box
    return "glyph", box


def luminance(img):
    """The average brightness (0-1) of the visible pixels."""
    small = img.resize((64, 64), Image.LANCZOS)
    total = weight = 0.0
    for r, g, b, a in (small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata()):
        if a > 40:
            total += (0.2126 * r + 0.7152 * g + 0.0722 * b) * a
            weight += a * 255
    return total / weight if weight else 0.5


# ---------------------------------------------------------------- monochrome

# Flat, like a monochrome app icon: light is a white tile with black art,
# dark a black tile with white art. The edge keeps each tile apart from a
# background of the same color.
MONO = {
    "light": {"tile": (255, 255, 255), "ink": (0, 0, 0), "edge": (0, 0, 0, 30)},
    "dark": {"tile": (0, 0, 0), "ink": (255, 255, 255), "edge": (255, 255, 255, 34)},
}


def lum(rgb):
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def otsu(values):
    """The split that best divides values (0-1) into two groups."""
    hist, edges = np.histogram(values, bins=64, range=(0, 1))
    w = hist.astype(np.float64)
    mids = (edges[:-1] + edges[1:]) / 2
    best, split = -1.0, 0.5
    for k in range(1, 64):
        w0, w1 = w[:k].sum(), w[k:].sum()
        if w0 == 0 or w1 == 0:
            continue
        m0, m1 = (w[:k] * mids[:k]).sum() / w0, (w[k:] * mids[k:]).sum() / w1
        between = w0 * w1 * (m0 - m1) ** 2
        if between > best:
            best, split = between, edges[k]
    return split


def solid(rgb, alpha):
    """One solid ink, no grays. When the art has two clearly different tones
    (the white ring in a colored logo, the dark waves on a green disc), the
    smaller tone becomes a cut-out, as in a one-color logo."""
    alpha = np.clip((alpha - 0.5) * 3 + 0.5, 0, 1)
    L = lum(rgb) / 255.0
    inside = alpha > 0.6
    if inside.sum() < 200:
        return alpha
    seen = L[inside]
    split = otsu(seen)
    low, high = seen[seen < split], seen[seen >= split]
    if low.size == 0 or high.size == 0 or high.mean() - low.mean() < 0.28:
        return alpha
    holes_are_light = high.size < low.size
    hole = L > split if holes_are_light else L < split
    # Tiny specks are noise, not shapes.
    frac = (hole & inside).sum() / inside.sum()
    if frac < 0.03 or frac > 0.48:
        return alpha
    soft = np.asarray(Image.fromarray((hole * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255
    return alpha * (1 - soft)


def tile_ink(face):
    """The artwork on an app's own tile, without the tile: every pixel that
    differs from the tile color of its row (so gradients drop out too)."""
    a = np.asarray(face, dtype=np.float32)
    rgb, n = a[..., :3], face.size[0]
    edge = np.concatenate([rgb[:, int(n * 0.08):int(n * 0.13)], rgb[:, int(n * 0.87):int(n * 0.92)]], axis=1)
    bg = np.median(edge, axis=1, keepdims=True)
    dist = np.sqrt(((rgb - bg) ** 2).sum(-1))
    ink = np.clip((dist - 22) / 70, 0, 1)
    # The art sits on the tile, so the tile's own corners and rim are no ink.
    m = np.asarray(MASK.filter(ImageFilter.MinFilter(9)), dtype=np.float32) / 255
    ink = ink * m
    # Light art on a dark tile or dark art on a light tile: both are ink.
    return ink


# A one-color version is too busy to read when its outline is this long for
# its area (a photo or a detailed painting). Such an app gets a monogram.
BUSY = 600
FONT = "/usr/share/fonts/inter/Inter.ttc"
FONT_SEMIBOLD = 12  # the SemiBold face in Inter.ttc


SPECKLE = 0.055


def too_busy(mask):
    """True for art that will not read in one color: a very long outline for
    its area, or many thin bits and specks (lost when opened by 7 pixels)."""
    bw = mask.point(lambda v: 255 if v > 127 else 0)
    a = np.asarray(bw) > 0
    area = a.sum() + 1
    edge = (a[1:, :] != a[:-1, :]).sum() + (a[:, 1:] != a[:, :-1]).sum()
    opened = np.asarray(bw.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(7))) > 0
    return edge * edge / area > BUSY or (a & ~opened).sum() / area > SPECKLE


def initials(title, icon):
    """'T3 Code' -> 'T3', 'Counter-Strike 2' -> 'CS', 'Ghostty' -> 'G'."""
    words = [w for w in re.split(r"[\s\-_.:]+", title or icon) if w]
    if not words:
        return "?"
    if len(words[0]) <= 3 and any(c.isdigit() for c in words[0]):
        return words[0].upper()
    if len(words) > 1 and words[1][:1].isalpha():
        return (words[0][0] + words[1][0]).upper()
    return words[0][0].upper()


def monogram(text):
    size = round(TILE * (0.50 if len(text) == 1 else 0.40 if len(text) == 2 else 0.32))
    try:
        font = ImageFont.truetype(FONT, size, index=FONT_SEMIBOLD)
    except OSError:
        font = ImageFont.load_default(size)
    mask = Image.new("L", (TILE, TILE), 0)
    d = ImageDraw.Draw(mask)
    l, t, r, b = d.textbbox((0, 0), text, font=font)
    d.text(((TILE - (r - l)) / 2 - l, (TILE - (b - t)) / 2 - t), text, font=font, fill=255)
    return mask


def mono_face(img, kind, box, mode, name=""):
    spec = MONO[mode]
    face = Image.new("RGBA", (TILE, TILE), spec["tile"] + (255,))
    if kind == "tile":
        card = img.crop(box)
        scale = TILE / min(card.size)
        card = card.resize((round(card.size[0] * scale), round(card.size[1] * scale)), Image.LANCZOS)
        left, top = (card.size[0] - TILE) // 2, (card.size[1] - TILE) // 2
        sq = card.crop((left, top, left + TILE, top + TILE))
        ink = solid(np.asarray(sq, dtype=np.float32)[..., :3], tile_ink(sq))
        # Center the art and give it the same size as a logo on a plain tile.
        mask = Image.fromarray((ink * 255).astype(np.uint8))
        b = mask.point(lambda v: 255 if v > 40 else 0).getbbox()
        if b:
            art = mask.crop(b)
            scale = min(TILE * 0.62 / max(art.size), 1.6)
            art = art.resize((max(1, round(art.size[0] * scale)), max(1, round(art.size[1] * scale))), Image.LANCZOS)
            mask = Image.new("L", (TILE, TILE), 0)
            mask.paste(art, ((TILE - art.size[0]) // 2, (TILE - art.size[1]) // 2))
    else:
        glyph = img.crop(box)
        scale = TILE * 0.64 / max(glyph.size)
        glyph = glyph.resize((max(1, round(glyph.size[0] * scale)), max(1, round(glyph.size[1] * scale))), Image.LANCZOS)
        g = np.asarray(glyph, dtype=np.float32)
        ink = solid(g[..., :3], g[..., 3] / 255.0)
        mask = Image.new("L", (TILE, TILE), 0)
        mask.paste(Image.fromarray((ink * 255).astype(np.uint8)), ((TILE - glyph.size[0]) // 2, (TILE - glyph.size[1]) // 2))
    if too_busy(mask):
        mask = monogram(initials(TITLES.get(name, ""), name))
    layer = Image.new("RGBA", (TILE, TILE), spec["ink"] + (255,))
    layer.putalpha(mask)
    face.alpha_composite(layer)
    return face


# Icons that carry their own frame around the real picture, as a fraction of
# the image: left, top, right, bottom. Only the picture is kept, so the icon
# is rounded and sized like the others instead of a frame inside a frame.
CROP = {
    "com.mitchellh.ghostty": (0.133, 0.133, 0.866, 0.804),
}


def inner_picture(img, box):
    """A tile that is a plain gray frame around the real picture (a bezel, a
    key cap) gives the picture's box, else None."""
    a = np.asarray(img.crop(box).convert("RGBA"), dtype=np.float32)
    h, w = a.shape[:2]
    rgb = a[..., :3]
    ring = np.concatenate([rgb[int(h * 0.03), int(w * 0.2):int(w * 0.8)],
                           rgb[int(h * 0.2):int(h * 0.8), int(w * 0.03)],
                           rgb[int(h * 0.2):int(h * 0.8), int(w * 0.97)]])
    frame = np.median(ring, axis=0)
    # A frame is one gray, the same all round.
    if np.ptp(frame) > 24 or np.abs(ring - frame).mean() > 14:
        return None
    differs = np.sqrt(((rgb - frame) ** 2).sum(-1)) > 60
    rows = np.where(differs.mean(1) > 0.6)[0]
    cols = np.where(differs.mean(0) > 0.6)[0]
    if rows.size == 0 or cols.size == 0:
        return None
    t, b, l, r = rows.min(), rows.max(), cols.min(), cols.max()
    share = (b - t) * (r - l) / float(w * h)
    if not 0.45 < share < 0.9:
        return None
    pad = round(min(w, h) * 0.01)
    return (box[0] + l + pad, box[1] + t + pad, box[0] + r - pad, box[1] + b - pad)


def flatten_corners(face):
    """An app's own tile has its own corner shape. Its clear corners and soft
    rim are filled with the colors next to them, and the picture is zoomed a
    little, so the Vitro mask alone decides the outline and every icon is
    rounded the same."""
    n = face.size[0]
    zoom = round(n * 1.06)
    off = (zoom - n) // 2
    face = face.resize((zoom, zoom), Image.LANCZOS).crop((off, off, off + n, off + n))
    a = np.asarray(face, dtype=np.float32) / 255.0
    rgb, al = a[..., :3], a[..., 3:4]
    # Colors spread out from the solid part, weighted by how solid each pixel is.
    small = 24
    pre = Image.fromarray((np.concatenate([rgb * al, al], -1) * 255).astype(np.uint8), "RGBA")
    pre = pre.resize((small, small), Image.BOX).resize((n, n), Image.BILINEAR).filter(ImageFilter.GaussianBlur(n / 30))
    p = np.asarray(pre, dtype=np.float32) / 255.0
    fill = p[..., :3] / np.maximum(p[..., 3:4], 1e-3)
    out = rgb * al + np.clip(fill, 0, 1) * (1 - al)
    return Image.fromarray((np.concatenate([out, np.ones_like(al)], -1) * 255).astype(np.uint8), "RGBA")


def compose(img, style="color", name=""):
    if name in CROP:
        w, h = img.size
        l, t, r, b = CROP[name]
        img = img.crop((round(l * w), round(t * h), round(r * w), round(b * h)))
        kind, box = "tile", (0, 0, img.size[0], img.size[1])
    else:
        kind, box = classify(img)
        if kind == "tile":
            inner = inner_picture(img, box)
            if inner:
                box = inner
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # The shadow: the tile shape, blurred, a little lower.
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    shadow_alpha = Image.new("L", (S, S), 0)
    shadow_alpha.paste(MASK.point(lambda a: a * (0.22 if style in MONO else 0.42)), (TX, TY + 10))
    shadow.putalpha(shadow_alpha.filter(ImageFilter.GaussianBlur(14)))
    canvas.alpha_composite(shadow)

    if style in MONO:
        face = mono_face(img, kind, box, style, name)
        face.putalpha(ImageChops.multiply(face.getchannel("A"), MASK))
        canvas.alpha_composite(face, (TX, TY))
        inner = squircle_mask(TILE - 4, TILE - 4)
        edge = Image.new("RGBA", (TILE, TILE), MONO[style]["edge"])
        edge.putalpha(ImageChops.multiply(edge.getchannel("A"), ImageChops.subtract(MASK, _pad(inner, TILE))))
        canvas.alpha_composite(edge, (TX, TY))
        return canvas, kind
    elif kind == "tile":
        # Fill the tile; a card a little wider than tall loses a thin edge.
        card = img.crop(box)
        scale = TILE / min(card.size)
        card = card.resize((round(card.size[0] * scale), round(card.size[1] * scale)), Image.LANCZOS)
        left, top = (card.size[0] - TILE) // 2, (card.size[1] - TILE) // 2
        face = flatten_corners(card.crop((left, top, left + TILE, top + TILE)))
    else:
        light = luminance(img) > 0.72
        top, bottom = ((58, 58, 62, 255), (28, 28, 31, 255)) if light else ((252, 252, 254, 255), (226, 228, 234, 255))
        face = vertical(TILE, TILE, top, bottom)
        glyph = img.crop(box)
        scale = TILE * 0.64 / max(glyph.size)
        glyph = glyph.resize((max(1, round(glyph.size[0] * scale)), max(1, round(glyph.size[1] * scale))), Image.LANCZOS)
        face.alpha_composite(glyph, ((TILE - glyph.size[0]) // 2, (TILE - glyph.size[1]) // 2))

    # Shade at the bottom, gloss at the top.
    shade = vertical(TILE, TILE, (0, 0, 0, 0), (0, 0, 0, 14 if style == "light" else 26))
    face.alpha_composite(shade)
    gloss = vertical(TILE, TILE // 2, (255, 255, 255, 46), (255, 255, 255, 0))
    face.alpha_composite(gloss, (0, 0))

    face.putalpha(ImageChops.multiply(face.getchannel("A"), MASK))
    canvas.alpha_composite(face, (TX, TY))

    # A thin light edge, brighter at the top.
    inner = squircle_mask(TILE - 6, TILE - 6)
    edge_alpha = ImageChops.subtract(MASK, _pad(inner, TILE))
    fade = vertical(TILE, TILE, (255, 255, 255, 70), (255, 255, 255, 18))
    fade.putalpha(ImageChops.multiply(fade.getchannel("A"), edge_alpha))
    canvas.alpha_composite(fade, (TX, TY))
    return canvas, kind


def _pad(mask, size):
    out = Image.new("L", (size, size), 0)
    out.paste(mask, ((size - mask.size[0]) // 2, (size - mask.size[1]) // 2))
    return out


def to_svg(img):
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    data = base64.b64encode(buf.getvalue()).decode()
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{S}" height="{S}" viewBox="0 0 {S} {S}">'
            f'<image width="{S}" height="{S}" xlink:href="data:image/png;base64,{data}"/></svg>\n')


# ---------------------------------------------------------------- main

def theme_mode():
    """'light' or 'dark', from the current theme's colors.toml."""
    try:
        text = THEME_COLORS.read_text()
    except OSError:
        return "dark"
    for line in text.splitlines():
        key, _, value = line.partition("=")
        if key.strip() == "mode":
            return "light" if "light" in value else "dark"
        if key.strip() == "background":
            hexv = value.strip().strip('"').lstrip("#")[:6]
            try:
                r, g, b = (int(hexv[k:k + 2], 16) for k in (0, 2, 4))
                fallback = "light" if (0.2126 * r + 0.7152 * g + 0.0722 * b) > 140 else "dark"
            except ValueError:
                fallback = "dark"
    return locals().get("fallback", "dark")


def current_style():
    """'color' (the default) keeps each app's own icon; 'mono' is one color
    that follows the theme's light or dark mode."""
    try:
        pref = STYLE_FILE.read_text().strip()
    except OSError:
        pref = "color"
    return theme_mode() if pref == "mono" else "color"


def apps_icon():
    """The dock's all-apps button: nine colored squares on a light tile."""
    n = 1024
    art = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    colors = [("#5ac8fa", "#0a84ff"), ("#7ee08a", "#30b94d"), ("#ffd25e", "#ff9f0a"),
              ("#ff8a80", "#ff3b30"), ("#d9a3ff", "#af52de"), ("#ff9ec4", "#ff2d72"),
              ("#a5a3ff", "#5856d6"), ("#7ff0e0", "#30c5b5"), ("#ffbf80", "#ff7a1a")]
    cell, gap = 260, 64
    x0 = (n - (cell * 3 + gap * 2)) // 2
    for i, (top, bottom) in enumerate(colors):
        hexrgb = lambda c: tuple(int(c[k:k + 2], 16) for k in (1, 3, 5)) + (255,)
        sq = vertical(cell, cell, hexrgb(top), hexrgb(bottom))
        m = Image.new("L", (cell * SS, cell * SS), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, cell * SS - 1, cell * SS - 1), radius=72 * SS, fill=255)
        sq.putalpha(m.resize((cell, cell), Image.LANCZOS))
        art.alpha_composite(sq, (x0 + (i % 3) * (cell + gap), x0 + (i // 3) * (cell + gap)))
    img, _ = compose(art, "color", "vitro-apps")
    return img


def main():
    force = "--force" in sys.argv
    if "--restore" in sys.argv:
        restore_paths()
        return
    adopt_paths()
    adopt_nameless()
    style = current_style()
    cache = CACHE / style
    cache.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = cache / ".generated.json"
    try:
        old = json.loads(manifest.read_text())
    except Exception:
        old = {}
    new, made, kept = {}, [], 0

    for name in sorted(icon_names()):
        file = f"{name}.svg"
        src = find_source(name)
        if not src:
            continue
        stat = src.stat()
        key = hashlib.sha1(f"{src}:{stat.st_size}:{stat.st_mtime}:{style}:v11".encode()).hexdigest()
        if not force and old.get(file) == key and (cache / file).exists():
            new[file] = key
            kept += 1
            continue
        try:
            img, kind = compose(load(src), style, name)
        except Exception as err:
            print(f"skip {name}: {err}", file=sys.stderr)
            continue
        (cache / file).write_text(to_svg(img))
        new[file] = key
        made.append(f"{name} ({kind})")
    for file in set(old) - set(new):
        (cache / file).unlink(missing_ok=True)
    manifest.write_text(json.dumps(new, indent=1, sort_keys=True))

    # The set folder gets this style's icons; icons drawn by hand win.
    wanted = {f: cache / f for f in new}
    if HANDMADE.is_dir():
        wanted.update({p.name: p for p in HANDMADE.glob("*.svg")})
    for f, path in wanted.items():
        target = OUT / f
        data = path.read_bytes()
        if not target.exists() or target.read_bytes() != data:
            target.write_bytes(data)
    for target in OUT.glob("*.svg"):
        if target.name not in wanted:
            target.unlink()
    (OUT / ".generated.json").unlink(missing_ok=True)
    apps = HOME / ".config/omarchy/themes/vitro/sources/vitro-apps.png"
    if force or not apps.exists():
        apps_icon().save(apps)
    print(f"{style}: made {len(made)}, unchanged {kept}")


if __name__ == "__main__":
    main()

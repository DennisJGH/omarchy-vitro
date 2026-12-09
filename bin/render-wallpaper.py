"""Vitro wallpaper renderer: lit silk ribbons on a deep background.

Usage: python3 -I render.py <preset> <width> <height> <out.png|jpg>
"""
import sys
import numpy as np
from PIL import Image, ImageFilter

TAU = np.pi * 2


def hex_rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def palette_at(stops, t):
    """stops: list of (pos, rgb_lin). t: array in [0,1]. Returns (..., 3)."""
    t = np.clip(t, 0, 1)
    out = np.zeros(t.shape + (3,))
    pos = np.array([p for p, _ in stops])
    cols = np.array([c for _, c in stops])
    idx = np.clip(np.searchsorted(pos, t, side="right") - 1, 0, len(stops) - 2)
    p0, p1 = pos[idx], pos[idx + 1]
    f = np.clip((t - p0) / np.maximum(p1 - p0, 1e-6), 0, 1)
    f = f * f * (3 - 2 * f)
    out = cols[idx] * (1 - f)[..., None] + cols[idx + 1] * f[..., None]
    return out


def _box(a, r, axis):
    """Box blur of radius r (pixels) along one axis, edges clamped."""
    if r < 1:
        return a
    pad = [(0, 0)] * a.ndim
    pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
    hi = np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis)
    lo = np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)
    return (hi - lo) / (2 * r + 1)


def blur(arr, radius):
    """Gaussian blur approximated by three box blurs per axis."""
    r = max(1, int(round(radius * 0.87)))
    out = arr.astype(np.float64)
    for axis in (0, 1):
        for _ in range(3):
            out = _box(out, r, axis)
    return out


PRESETS = {
    # Deep blue into violet into warm amber, like a Mac at dusk.
    "dusk": dict(
        bg_top="#040407", bg_bottom="#0a0912", glow="#3a2a6e",
        stops=["#1b3cff", "#5b3cf0", "#b04ee8", "#ff5e8a", "#ffae5c"],
        ribbons=[
            dict(base=0.70, amp=[0.10, 0.04, 0.015], freq=[0.55, 1.3, 2.7], phase=[0.3, 1.9, 0.7], width=0.085, twist=0.9, tphase=0.4, coff=0.00),
            dict(base=0.62, amp=[0.12, 0.05, 0.02], freq=[0.45, 1.1, 2.3], phase=[1.2, 0.4, 2.2], width=0.075, twist=1.2, tphase=1.7, coff=0.18),
            dict(base=0.78, amp=[0.09, 0.05, 0.02], freq=[0.6, 1.5, 3.1], phase=[2.4, 2.8, 0.1], width=0.07, twist=0.7, tphase=2.6, coff=0.35),
            dict(base=0.86, amp=[0.07, 0.03, 0.015], freq=[0.5, 1.7, 2.9], phase=[0.9, 1.1, 1.6], width=0.065, twist=1.1, tphase=0.9, coff=0.55),
        ],
        light=(-0.35, -0.75, 0.55), sheen=0.9,
    ),
    # Cool graphite and silver-blue, quiet and neutral.
    "graphite": dict(
        bg_top="#050608", bg_bottom="#0b0d11", glow="#1d2a3d",
        stops=["#2b3a55", "#5d7396", "#a9bad3", "#e8eef7", "#7f93b5"],
        ribbons=[
            dict(base=0.68, amp=[0.11, 0.035, 0.015], freq=[0.5, 1.2, 2.6], phase=[0.8, 0.2, 1.4], width=0.09, twist=0.8, tphase=1.1, coff=0.05),
            dict(base=0.77, amp=[0.09, 0.05, 0.02], freq=[0.62, 1.4, 2.9], phase=[2.1, 1.3, 0.5], width=0.075, twist=1.0, tphase=0.2, coff=0.3),
            dict(base=0.87, amp=[0.07, 0.03, 0.012], freq=[0.48, 1.6, 3.2], phase=[1.5, 2.5, 2.9], width=0.065, twist=1.3, tphase=2.2, coff=0.6),
        ],
        light=(-0.3, -0.8, 0.5), sheen=1.0,
    ),
    # Teal and green into deep blue, like northern lights.
    "aurora": dict(
        bg_top="#020507", bg_bottom="#05100f", glow="#0f3b3a",
        stops=["#0b3d91", "#0a84ff", "#30d1c8", "#3ee08a", "#c8f27a"],
        ribbons=[
            dict(base=0.66, amp=[0.12, 0.045, 0.02], freq=[0.5, 1.25, 2.4], phase=[2.0, 0.9, 0.3], width=0.085, twist=1.0, tphase=0.6, coff=0.02),
            dict(base=0.74, amp=[0.10, 0.04, 0.02], freq=[0.58, 1.45, 2.8], phase=[0.4, 2.3, 1.2], width=0.075, twist=0.8, tphase=1.9, coff=0.25),
            dict(base=0.83, amp=[0.08, 0.035, 0.015], freq=[0.52, 1.6, 3.0], phase=[1.3, 0.6, 2.6], width=0.068, twist=1.2, tphase=2.8, coff=0.5),
        ],
        light=(-0.4, -0.7, 0.6), sheen=0.85,
    ),
    # Light: pastel blue, lilac and peach on a soft white, like a Mac in daylight.
    "daylight": dict(
        bg_top="#f4f6fb", bg_bottom="#e6eaf2", glow="#c9d6ff",
        stops=["#5b8cff", "#8f7dff", "#c98cf0", "#ff9fb4", "#ffc996"],
        ribbons=[
            dict(base=0.70, amp=[0.10, 0.04, 0.015], freq=[0.55, 1.3, 2.7], phase=[0.3, 1.9, 0.7], width=0.085, twist=0.9, tphase=0.4, coff=0.00),
            dict(base=0.62, amp=[0.12, 0.05, 0.02], freq=[0.45, 1.1, 2.3], phase=[1.2, 0.4, 2.2], width=0.075, twist=1.2, tphase=1.7, coff=0.18),
            dict(base=0.78, amp=[0.09, 0.05, 0.02], freq=[0.6, 1.5, 3.1], phase=[2.4, 2.8, 0.1], width=0.07, twist=0.7, tphase=2.6, coff=0.35),
            dict(base=0.86, amp=[0.07, 0.03, 0.015], freq=[0.5, 1.7, 2.9], phase=[0.9, 1.1, 1.6], width=0.065, twist=1.1, tphase=0.9, coff=0.55),
        ],
        light=(-0.35, -0.75, 0.55), sheen=0.7,
    ),
    # Light: mint and sky blue on a cool white.
    "mist": dict(
        bg_top="#f3f7f8", bg_bottom="#e3ecee", glow="#c4ece6",
        stops=["#3f8cff", "#4fc3f7", "#5fe0c8", "#9ee89a", "#e8f5a0"],
        ribbons=[
            dict(base=0.66, amp=[0.12, 0.045, 0.02], freq=[0.5, 1.25, 2.4], phase=[2.0, 0.9, 0.3], width=0.085, twist=1.0, tphase=0.6, coff=0.02),
            dict(base=0.74, amp=[0.10, 0.04, 0.02], freq=[0.58, 1.45, 2.8], phase=[0.4, 2.3, 1.2], width=0.075, twist=0.8, tphase=1.9, coff=0.25),
            dict(base=0.83, amp=[0.08, 0.035, 0.015], freq=[0.52, 1.6, 3.0], phase=[1.3, 0.6, 2.6], width=0.068, twist=1.2, tphase=2.8, coff=0.5),
        ],
        light=(-0.4, -0.7, 0.6), sheen=0.7,
    ),
    # Warm ember: red, orange and gold.
    "ember": dict(
        bg_top="#060304", bg_bottom="#120807", glow="#4a1a10",
        stops=["#6b0f1a", "#d62c2c", "#ff6b2c", "#ffb347", "#ffe3a3"],
        ribbons=[
            dict(base=0.69, amp=[0.11, 0.04, 0.017], freq=[0.52, 1.35, 2.5], phase=[1.6, 0.5, 2.0], width=0.088, twist=0.95, tphase=2.0, coff=0.0),
            dict(base=0.76, amp=[0.10, 0.05, 0.02], freq=[0.6, 1.2, 2.9], phase=[0.2, 1.7, 0.9], width=0.074, twist=1.15, tphase=0.7, coff=0.22),
            dict(base=0.85, amp=[0.075, 0.03, 0.014], freq=[0.47, 1.55, 3.1], phase=[2.7, 2.2, 1.0], width=0.066, twist=0.85, tphase=1.4, coff=0.5),
        ],
        light=(-0.35, -0.75, 0.55), sheen=0.9,
    ),
}


def render(preset, W, H, seed=7):
    P = PRESETS[preset]
    rng = np.random.default_rng(seed)
    aspect = W / H
    u = (np.arange(W) + 0.5) / W              # 0..1 across
    v = (np.arange(H) + 0.5) / H              # 0..1 down
    V = v[:, None]

    # Background: vertical gradient plus a wide, faint glow where the ribbons sit.
    top, bot = srgb_to_lin(hex_rgb(P["bg_top"])), srgb_to_lin(hex_rgb(P["bg_bottom"]))
    canvas = top * (1 - V[..., None]) + bot * V[..., None]
    canvas = np.broadcast_to(canvas, (H, W, 3)).copy()
    gx, gy = (u[None, :] - 0.55) * aspect, (V - 0.78)
    glow = np.exp(-(gx ** 2 / 0.9 + gy ** 2 / 0.06))
    canvas += srgb_to_lin(hex_rgb(P["glow"])) * 0.35 * glow[..., None]

    stops = [(i / (len(P["stops"]) - 1), srgb_to_lin(hex_rgb(c))) for i, c in enumerate(P["stops"])]
    L = np.array(P["light"], dtype=float)
    L /= np.linalg.norm(L)
    Hh = L + np.array([0, 0, 1.0])
    Hh /= np.linalg.norm(Hh)

    emissive = np.zeros((H, W, 3))

    # Paint back to front: the last ribbon in the list is nearest.
    for k, R in enumerate(P["ribbons"]):
        c = np.full(W, R["base"] - 0.07)
        dc = np.zeros(W)
        for A, f, ph in zip(R["amp"], R["freq"], R["phase"]):
            c += 1.35 * A * np.sin(TAU * f * u + ph)
            dc += 1.35 * A * TAU * f * np.cos(TAU * f * u + ph)
        theta = TAU * R["twist"] * u + R["tphase"]
        cos_t = np.cos(theta)
        face = np.sign(cos_t) + (cos_t == 0)
        half = 2.3 * R["width"] * (0.05 + 0.95 * np.abs(cos_t)) / 2

        s = (V - c[None, :]) / half[None, :]          # -1..1 across the ribbon
        # Distance to the nearest edge in pixels, along the true normal of the curve.
        slope_px = dc * H / W
        edge_px = (1 - np.abs(s)) * half[None, :] * H / np.sqrt(1 + slope_px[None, :] ** 2)
        alpha = np.clip(edge_px + 0.5, 0, 1)
        inside = alpha > 0
        if not inside.any():
            continue

        # Soft shadow the ribbon casts on what is behind it.
        shadow = blur(np.clip(np.roll(alpha, int(0.012 * H), axis=0), 0, 1), radius=0.018 * H)
        canvas *= (1 - 0.55 * shadow)[..., None]

        # A gently curved sheet: the normal bends across the ribbon and with the
        # curve's slope; the back face is darker.
        bend = 0.5 * s * np.abs(s) ** 0.6
        ny = np.clip(bend - 0.35 * dc[None, :] * face[None, :], -0.98, 0.98)
        nx = np.broadcast_to(-0.25 * np.sin(theta)[None, :], ny.shape)
        nz = np.sqrt(np.clip(1 - ny ** 2 - nx ** 2, 0.02, 1))
        n_dot_l = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
        n_dot_h = np.clip(nx * Hh[0] + ny * Hh[1] + nz * Hh[2], 0, 1)

        t = np.clip(u[None, :] * 0.85 + R["coff"] + 0.08 * s, 0, 1)
        base = palette_at(stops, np.broadcast_to(t, s.shape))
        front = face[None, :] > 0
        tone = np.where(front, 1.0, 0.45)[..., None]
        diffuse = (0.18 + 0.95 * n_dot_l)[..., None]
        spec = (P["sheen"] * 0.8 * n_dot_h ** 28)[..., None]
        silk = (0.35 * n_dot_h ** 8)[..., None] * base
        occl = (0.72 + 0.28 * (1 - s ** 2).clip(0, 1))[..., None]
        color = base * diffuse * tone * occl + silk * tone + spec * np.where(front, 1.0, 0.35)[..., None]

        # A thin bright rim along the upper edge catches the light.
        rim = np.exp(-((s + 1) * half[None, :] * H / 1.4) ** 2)
        color += (rim * 0.35)[..., None] * (base * 0.6 + 0.4)

        a = alpha[..., None]
        canvas = canvas * (1 - a) + color * a
        emissive += color * a * (0.6 + 0.4 * n_dot_l[..., None])

    # Bloom: the bright parts glow softly into the dark around them.
    bright = np.clip(emissive - 0.25, 0, None)
    small = (W // 4, H // 4)
    def soft(img, r):
        im = np.stack([np.asarray(Image.fromarray(img[..., c].astype(np.float32), mode="F").resize(small, Image.BILINEAR)) for c in range(3)], -1)
        im = blur(im, r)
        return np.stack([np.asarray(Image.fromarray(im[..., c].astype(np.float32), mode="F").resize((W, H), Image.BICUBIC)) for c in range(3)], -1)
    canvas += 0.22 * soft(bright, 0.012 * H) + 0.18 * soft(bright, 0.05 * H)

    # Vignette keeps the eye in the middle and the menu bar area dark.
    vx = (u[None, :] - 0.5) * aspect
    vy = V - 0.55
    vign = 1 - 0.35 * np.clip((vx ** 2 / 3.2 + vy ** 2 / 0.7), 0, 1)
    canvas *= vign[..., None]

    # Tone map gently, then add fine grain and dither so gradients never band.
    canvas = canvas / (1 + 0.15 * canvas)
    out = lin_to_srgb(canvas)
    grain = rng.normal(0, 0.006, (H, W, 1))
    dither = (rng.random((H, W, 3)) - rng.random((H, W, 3))) / 255
    out = np.clip(out + grain + dither, 0, 1)
    return (out * 255 + 0.5).astype(np.uint8)


if __name__ == "__main__":
    preset, W, H, path = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    img = Image.fromarray(render(preset, W, H))
    if path.endswith(".jpg"):
        img.save(path, quality=95, subsampling=0, optimize=True)
    else:
        img.save(path)
    print(path)

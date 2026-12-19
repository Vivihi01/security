#!/usr/bin/env python3
"""Generate the Raye Shade branding pictures.

Raye Shade is the Cybersecurity Edition of Raye Linux.

The master mark is the supplied no-background logo, `rayelinixde.png`.
The output is committed under packages/raye-security-branding/assets/ so a
package build needs neither Pillow nor the Inter font files. Run this script
again only when the master artwork or a palette changes:

    python3 branding/generate.py

Requires Pillow and Inter (fonts-inter) in /usr/share/fonts/opentype/inter.
The words are drawn with Inter under the SIL Open Font License 1.1.
"""
from __future__ import annotations

import json
import math
import os
import shutil
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SRC = HERE / "rayelinixde.png"
ASSETS = REPO / "packages" / "raye-security-branding" / "assets"
FONT_DIR = Path("/usr/share/fonts/opentype/inter")

# Raye Shade cyan/blue palette, derived from the supplied master logo only.
INK = (240, 246, 255)
SUBTLE = (168, 184, 210)
CYAN = (103, 211, 255)
RING_TAIL = (34, 211, 238)
RING_HEAD = (59, 130, 246)
RING_GLOW = (59, 130, 246)
TOP = (7, 12, 24)
BOTTOM = (2, 6, 14)
GLOW_COOL = (28, 92, 170)
GLOW_TEAL = (14, 112, 128)
TEXT = (240, 246, 255)

LOCKUP_W, LOCKUP_H = 1100, 760
LOCKUP_MARK = 300
ICON_SIZES = (16, 22, 24, 32, 48, 64, 96, 128, 256, 512)
WALLPAPER_SIZES = ((1920, 1080), (3840, 2160))
RING_SIZES = (36, 48, 64, 96)
RING_FRAMES = 120
RING_COLS = 12
RING_SHORT = 12
RING_STRETCH = 270
RING_SPIN = 1.25
RING_STROKE = 0.105
RING_PAD = 0.2


def ensure(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / name), size)


def clean_logo() -> Image.Image:
    """Keep the four logo pieces and drop the noisy alpha fringes.

    The supplied PNG has no background, but its edge pixels carry faint
    compression halos. The mark is rebuilt from the opaque shape and a
    one-pixel anti-aliased fringe, then centred on a square transparent
    canvas with a small margin.
    """
    im = Image.open(SRC).convert("RGB")
    w, h = im.size
    px = im.load()
    mask = bytearray(w * h)
    for y in range(h):
        row = y * w
        for x in range(w):
            r, g, b = px[x, y]
            if r > 20 or g > 20 or b > 20:
                mask[row + x] = 1
    seen = bytearray(w * h)
    comps = []
    for idx in range(w * h):
        if not mask[idx] or seen[idx]:
            continue
        stack = [idx]
        seen[idx] = 1
        pixels = []
        while stack:
            p = stack.pop()
            pixels.append(p)
            x = p % w
            if x > 0 and mask[p - 1] and not seen[p - 1]:
                seen[p - 1] = 1
                stack.append(p - 1)
            if x < w - 1 and mask[p + 1] and not seen[p + 1]:
                seen[p + 1] = 1
                stack.append(p + 1)
            if p >= w and mask[p - w] and not seen[p - w]:
                seen[p - w] = 1
                stack.append(p - w)
            if p < w * (h - 1) and mask[p + w] and not seen[p + w]:
                seen[p + w] = 1
                stack.append(p + w)
        comps.append(pixels)
    comps.sort(key=len, reverse=True)
    keep = bytearray(w * h)
    for c in comps[:4]:
        for p in c:
            keep[p] = 1
    alpha = bytearray(w * h)
    for i, v in enumerate(keep):
        if v:
            alpha[i] = 255
    for p in range(w * h):
        if keep[p]:
            continue
        x = p % w
        y = p // w
        r, g, b = px[x, y]
        m = max(r, g, b)
        if m == 0:
            continue
        touch = False
        for dy in (-1, 0, 1):
            yy = y + dy
            if yy < 0 or yy >= h:
                continue
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                xx = x + dx
                if xx < 0 or xx >= w:
                    continue
                if keep[yy * w + xx]:
                    touch = True
                    break
            if touch:
                break
        if touch:
            alpha[p] = min(255, round(m / 20 * 255))
    rgba = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ap = rgba.load()
    for y in range(h):
        row = y * w
        for x in range(w):
            a = alpha[row + x]
            if a:
                r, g, b = px[x, y]
                ap[x, y] = (r, g, b, a)
    bbox = rgba.getbbox()
    if bbox is None:
        raise SystemExit(f"no logo shape found in {SRC}")
    crop = rgba.crop(bbox)
    side = max(crop.size)
    pad = round(side * 0.09)
    canvas = Image.new("RGBA", (side + 2 * pad, side + 2 * pad), (0, 0, 0, 0))
    canvas.paste(crop, ((canvas.width - crop.width) // 2, (canvas.height - crop.height) // 2))
    return canvas


def draw_centered(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont,
                  y: float, fill: tuple, width: int, spacing: float = 0) -> None:
    if spacing:
        widths = [draw.textlength(ch, font=fnt) for ch in text]
        total = sum(widths) + spacing * (len(text) - 1)
        x = (width - total) / 2
        for ch, cw in zip(text, widths):
            draw.text((x, y), ch, font=fnt, fill=fill)
            x += cw + spacing
        return
    bbox = draw.textbbox((0, 0), text, font=fnt)
    tw = bbox[2] - bbox[0]
    x = (width - tw) / 2 - bbox[0]
    draw.text((x, y - bbox[1]), text, font=fnt, fill=fill)


def fitted_font(name: str, size: int, text: str, max_width: int) -> ImageFont.FreeTypeFont:
    """Largest size no bigger than `size` whose line fits in max_width."""
    probe = Image.new("L", (1, 1))
    draw = ImageDraw.Draw(probe)
    while size > 16:
        fnt = font(name, size)
        bbox = draw.textbbox((0, 0), text, font=fnt)
        if bbox[2] - bbox[0] <= max_width:
            return fnt
        size -= 2
    return font(name, size)


def make_lockup(mark: Image.Image) -> Image.Image:
    W, H = LOCKUP_W, LOCKUP_H
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    m = mark.resize((LOCKUP_MARK, LOCKUP_MARK), Image.LANCZOS)
    img.alpha_composite(m, ((W - LOCKUP_MARK) // 2, 0))
    d = ImageDraw.Draw(img)
    brand = "Raye Shade"
    edition = "Cybersecurity Edition of Raye Linux"
    tagline = "The cybersecurity edition of Raye Linux"
    f_brand = fitted_font("Inter-Bold.otf", 150, brand, W - 100)
    f_sub = fitted_font("Inter-SemiBold.otf", 44, edition, W - 120)
    f_tag = fitted_font("Inter-Regular.otf", 28, tagline, W - 140)
    draw_centered(d, brand, f_brand, 304, INK + (255,), W)
    draw_centered(d, edition, f_sub, 482, CYAN + (255,), W, spacing=1)
    draw_centered(d, tagline, f_tag, 564, SUBTLE + (255,), W)
    # centre the visible lockup in its canvas: Plymouth and SDDM centre
    # the picture itself, and a lopsided transparent margin would put the
    # wordmark off the middle of the screen.
    content = img.crop(img.getchannel("A").getbbox())
    # Fill the 1100x760 canvas as far as the aspect ratio allows: the
    # Plymouth layout centres the picture's full height, so large empty
    # transparent margins would make the visible lockup sit off-centre.
    scale = min(W / content.width, H / content.height)
    resized = content.resize((round(content.width * scale),
                              round(content.height * scale)), Image.LANCZOS)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.alpha_composite(resized, ((W - resized.width) // 2, (H - resized.height) // 2))
    return out


def _gradient(W: int, H: int) -> Image.Image:
    col = Image.new("RGB", (1, H))
    col.putdata([
        tuple(round(a + (b - a) * y / max(1, H - 1)) for a, b in zip(TOP, BOTTOM))
        for y in range(H)
    ])
    return col.resize((W, H), Image.BILINEAR)


def _glow_layer(W: int, H: int, small_w: int = 480) -> Image.Image:
    """Two soft glows, computed at low resolution and upscaled smoothly."""
    small_h = max(1, round(small_w * H / W))
    glow = Image.new("RGB", (small_w, small_h), (0, 0, 0))
    gp = glow.load()
    reach = 0.75 * math.hypot(small_w, small_h)
    for y in range(small_h):
        for x in range(small_w):
            c = [0.0, 0.0, 0.0]
            for colour, alpha, (gx, gy) in (
                (GLOW_COOL, 0.30, (small_w * 0.5, small_h * 0.38)),
                (GLOW_TEAL, 0.16, (small_w * 0.86, small_h * 0.82)),
            ):
                dist = math.hypot(x - gx, y - gy) / reach
                k = alpha * max(0.0, 1 - dist) ** 2
                c = [p + q * k for p, q in zip(c, colour)]
            gp[x, y] = tuple(round(v) for v in c)
    return glow.resize((W, H), Image.BICUBIC)


def clean_background(W: int, H: int) -> Image.Image:
    base = _gradient(W, H)
    glow = _glow_layer(W, H)
    return ImageChops.add(base, glow)


def wallpaper(W: int, H: int, mark: Image.Image) -> Image.Image:
    img = clean_background(W, H).convert("RGBA")
    # Faint, large brand mark behind the desktop: present but never busy.
    side = round(min(W, H) * 0.42)
    m = mark.resize((side, side), Image.LANCZOS)
    alpha = m.getchannel("A").point(lambda v: round(v * 0.16))
    m.putalpha(alpha)
    img.alpha_composite(m, ((W - side) // 2, round(H * 0.5 - side / 2)))
    return img.convert("RGB")


def boot_background_small() -> Image.Image:
    return clean_background(480, 270)


def rounded_icon(mark: Image.Image, size: int, inset: float = 0.17) -> Image.Image:
    s = size * 4
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = round(s * 0.22)
    tile = Image.new("RGB", (s, s))
    tp = tile.load()
    for y in range(s):
        for x in range(s):
            t = (x * 0.25 + y * 0.75) / s
            hx = 0.72 + 0.28 * max(0.0, 1 - math.hypot((x / s - 0.3), (y / s - 0.22)) * 1.5)
            tp[x, y] = (
                round((10 + 8 * (1 - t)) * hx),
                round((20 + 16 * (1 - t)) * hx),
                round((40 + 28 * (1 - t)) * hx),
            )
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, s - 1, s - 1), radius=r, fill=255)
    img.paste(tile, (0, 0), mask)
    d.rounded_rectangle((1, 1, s - 2, s - 2), radius=r, outline=(72, 190, 240, 185), width=max(2, s // 128))
    inner = round(s * (1 - 2 * inset))
    m = mark.resize((inner, inner), Image.LANCZOS)
    img.alpha_composite(m, ((s - inner) // 2, (s - inner) // 2))
    return img.resize((size, size), Image.LANCZOS)


# ---- ring, field and bullet, after the Raye boot-screen art generator ----
def bezier(x1: float, y1: float, x2: float, y2: float):
    def at(a: float, b: float, t: float) -> float:
        return 3 * a * t * (1 - t) ** 2 + 3 * b * t * t * (1 - t) + t ** 3

    def f(x: float) -> float:
        if x <= 0:
            return 0.0
        if x >= 1:
            return 1.0
        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if at(x1, x2, mid) < x:
                lo = mid
            else:
                hi = mid
        return at(y1, y2, (lo + hi) / 2)
    return f


RING_EASE = bezier(0.6, 0.0, 0.3, 1.0)


def ring_arc(i: int) -> tuple[float, float]:
    u = i / RING_FRAMES
    turn = 360 * RING_SPIN * u
    head = turn + RING_SHORT + RING_STRETCH * RING_EASE(u / 0.6)
    tail = turn + RING_STRETCH * RING_EASE((u - 0.4) / 0.6)
    return tail, head


def mix(a: tuple, b: tuple, t: float) -> tuple:
    return tuple(round(p + (q - p) * t) for p, q in zip(a, b))


def ring_frame(size: int, tail: float, head: float, k: int = 4) -> Image.Image:
    pad = round(size * RING_PAD)
    side = size + 2 * pad
    n = side * k
    w = size * RING_STROKE * k
    c = n / 2
    outer = size * k / 2
    mid = outer - w / 2
    box = (c - outer, c - outer, c + outer, c + outer)

    def point(deg: float) -> tuple:
        a = math.radians(deg)
        return c + mid * math.sin(a), c - mid * math.cos(a)

    def cap(d: ImageDraw.ImageDraw, deg: float, fill) -> None:
        x, y = point(deg)
        d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=fill)

    mask = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(mask)
    d.arc(box, tail - 90, head - 90, fill=255, width=round(w))
    cap(d, tail, 255)
    cap(d, head, 255)
    colour = Image.new("RGB", (n, n), RING_TAIL)
    d = ImageDraw.Draw(colour)
    steps = max(12, round((head - tail) / 2))
    for j in range(steps):
        a = tail + (head - tail) * j / steps
        b = tail + (head - tail) * (j + 1) / steps
        d.arc(box, a - 90, b - 90 + 1, fill=mix(RING_TAIL, RING_HEAD, j / (steps - 1)),
              width=round(w) + 2 * k)
    cap(d, head, RING_HEAD)
    arc = colour.convert("RGBA")
    arc.putalpha(mask)
    arc = arc.convert("RGBa").resize((side, side), Image.LANCZOS).convert("RGBA")
    light = Image.new("RGBA", (side, side), RING_GLOW + (0,))
    light.putalpha(arc.getchannel("A").point(lambda v: round(v * 0.55)))
    light = light.filter(ImageFilter.GaussianBlur(size * RING_STROKE * 0.9))
    return Image.alpha_composite(light, arc)


def ring_track(size: int, k: int = 4) -> Image.Image:
    pad = round(size * RING_PAD)
    side = size + 2 * pad
    n = side * k
    w = round(size * RING_STROKE * k)
    c = n / 2
    outer = size * k / 2
    a = Image.new("L", (n, n), 0)
    ImageDraw.Draw(a).ellipse((c - outer, c - outer, c + outer, c + outer), outline=255, width=w)
    img = Image.new("RGBA", (n, n), RING_TAIL + (0,))
    img.putalpha(a.point(lambda v: round(v * 0.16)))
    return img.convert("RGBa").resize((side, side), Image.LANCZOS).convert("RGBA")


def ring_sheet(size: int) -> Image.Image:
    frames = [ring_frame(size, *ring_arc(i)) for i in range(RING_FRAMES)]
    side = frames[0].width
    rows = -(-RING_FRAMES // RING_COLS)
    sheet = Image.new("RGBA", (side * RING_COLS, side * rows), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.paste(f, ((i % RING_COLS) * side, (i // RING_COLS) * side))
    # A palette keeps the initramfs pictures small. FASTOCTREE keeps alpha.
    return sheet.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)


def bullet_picture() -> Image.Image:
    k = 8
    img = Image.new("RGBA", (10 * k, 10 * k), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((k, k, 9 * k - 1, 9 * k - 1), fill=TEXT + (255,))
    return img.resize((10, 10), Image.LANCZOS)


def field_picture() -> Image.Image:
    w, h, k = 360, 40, 8
    img = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w * k - 1, h * k - 1), radius=4 * k,
                        fill=(255, 255, 255, round(255 * 0.10)))
    d.rounded_rectangle((k, k, w * k - k - 1, h * k - k - 1), radius=3 * k,
                        fill=(255, 255, 255, round(255 * 0.06)))
    mask = Image.new("L", (w * k, h * k), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * k - 1, h * k - 1), radius=4 * k, fill=255)
    line = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    ImageDraw.Draw(line).rectangle((0, (h - 2) * k, w * k, h * k), fill=RING_TAIL + (255,))
    line.putalpha(ImageChops.multiply(line.getchannel("A"), mask))
    return Image.alpha_composite(img, line).resize((w, h), Image.LANCZOS)


# ---- GRUB menu pieces ----
def grub_assets(mark: Image.Image, background: Image.Image) -> None:
    out = ensure(ASSETS / "grub" / "raye-shade")
    background.save(out / "background.png", optimize=True)
    mark.resize((220, 220), Image.LANCZOS).save(out / "logo.png", optimize=True)
    os.makedirs(out / "icons", exist_ok=True)
    # The official GRUB_DISTRIBUTOR is "Raye Linux", so GRUB's class for
    # Raye entries is "raye"; the Shade mark takes that icon slot.
    mark.resize((32, 32), Image.LANCZOS).save(out / "icons" / "raye.png", optimize=True)
    # A small generic disk/system icon for other operating systems.
    os_icon = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(os_icon)
    d.rounded_rectangle((3, 5, 29, 23), radius=3, outline=(168, 184, 210, 255), width=2)
    d.line((10, 27, 22, 27), fill=(168, 184, 210, 255), width=2)
    d.line((16, 23, 16, 27), fill=(168, 184, 210, 255), width=2)
    os_icon.save(out / "icons" / "os.png", optimize=True)

    # Selection bar (9-slice: centre, west, east) and timeout bar.
    for name, size in (("select_c.png", (4, 44)), ("select_w.png", (22, 44)), ("select_e.png", (22, 44))):
        img = Image.new("RGBA", size, (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        if name == "select_c.png":
            d.rectangle((0, 3, 3, 40), fill=(34, 211, 238, 46))
            d.line((0, 3, 3, 3), fill=(103, 211, 255, 150), width=1)
            d.line((0, 40, 3, 40), fill=(103, 211, 255, 150), width=1)
        elif name == "select_w.png":
            d.rounded_rectangle((0, 3, 30, 40), radius=9, fill=(34, 211, 238, 46))
            d.arc((0, 3, 18, 40), 90, 270, fill=(103, 211, 255, 170), width=1)
            d.line((5, 3, 21, 3), fill=(103, 211, 255, 150), width=1)
            d.line((5, 40, 21, 40), fill=(103, 211, 255, 150), width=1)
        else:
            d.rounded_rectangle((-8, 3, 21, 40), radius=9, fill=(34, 211, 238, 46))
            d.arc((4, 3, 21, 40), -90, 90, fill=(103, 211, 255, 170), width=1)
            d.line((0, 3, 17, 3), fill=(103, 211, 255, 150), width=1)
            d.line((0, 40, 17, 40), fill=(103, 211, 255, 150), width=1)
        img.save(out / name, optimize=True)

    timer_c = Image.new("RGBA", (2, 28), (0, 0, 0, 0))
    td = ImageDraw.Draw(timer_c)
    td.rectangle((0, 0, 1, 27), fill=(103, 211, 255, 28))
    timer_c.save(out / "timer_c.png", optimize=True)
    timer_fill = Image.new("RGBA", (2, 28), (34, 211, 238, 235))
    timer_fill.save(out / "timer_fill_c.png", optimize=True)

    hint = Image.new("RGBA", (240, 26), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hint)
    f = font("Inter-Regular.otf", 13)
    hd.text((0, 5), "↑ ↓  Select     Enter  Boot", font=f, fill=(168, 184, 210, 235))
    hint.save(out / "hint.png", optimize=True)


def make_preview(mark: Image.Image, lockup: Image.Image, background: Image.Image) -> None:
    # SDDM preview: the wallpaper with the Raye Shade lockup in the middle.
    out = ensure(ASSETS / "sddm" / "raye-shade")
    prev = background.copy().convert("RGBA")
    lw = round(prev.width * 0.43)
    lk = lockup.resize((lw, round(lockup.height * lw / lockup.width)), Image.LANCZOS)
    prev.alpha_composite(lk, ((prev.width - lk.width) // 2, (prev.height - lk.height) // 2))
    prev.convert("RGB").save(out / "preview.png", optimize=True)


def write_wallpaper_metadata() -> None:
    out = ensure(ASSETS / "wallpapers" / "Raye-Shade" / "contents" / "images")
    (ASSETS / "wallpapers" / "Raye-Shade" / "metadata.json").write_text(
        json.dumps({
            "KPlugin": {
                "Authors": [{"Name": "Raye Shade contributors"}],
                "Id": "Raye-Shade",
                "License": "GPL-3.0-or-later",
                "Name": "Raye Shade",
                "Name[fr]": "Raye Shade",
                "Description": "Cybersecurity Edition of Raye Linux",
            }
        }, indent=4, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    if not SRC.exists():
        raise SystemExit(f"missing master logo: {SRC}")
    for sub in ("logo", "pixmaps", "plymouth", "grub/raye-shade", "sddm/raye-shade",
                "wallpapers/Raye-Shade/contents/images"):
        ensure(ASSETS / sub)
    mark = clean_logo()
    mark_1024 = mark.resize((1024, 1024), Image.LANCZOS)
    mark_1024.save(ASSETS / "logo" / "raye-shade-mark.png", optimize=True)
    lockup = make_lockup(mark)
    lockup.save(ASSETS / "logo" / "raye-shade-lockup.png", optimize=True)
    lockup.save(ASSETS / "plymouth" / "lockup.png", optimize=True)
    mark_1024.save(ASSETS / "sddm" / "raye-shade" / "logo.png", optimize=True)

    for size in ICON_SIZES:
        d = ensure(ASSETS / "icons" / f"{size}x{size}" / "apps")
        rounded_icon(mark, size).save(d / "raye-shade-logo.png", optimize=True)
    rounded_icon(mark, 256).save(ASSETS / "pixmaps" / "raye-shade-logo.png", optimize=True)

    # Plymouth pictures.
    boot_bg = boot_background_small()
    boot_bg.save(ASSETS / "plymouth" / "background.png", optimize=True)
    for n in RING_SIZES:
        ring_sheet(n).save(ASSETS / "plymouth" / f"ring-{n}.png", optimize=True)
        ring_track(n).save(ASSETS / "plymouth" / f"ring-{n}-track.png", optimize=True)
    bullet_picture().save(ASSETS / "plymouth" / "bullet.png", optimize=True)
    field_picture().save(ASSETS / "plymouth" / "field.png", optimize=True)
    Image.new("RGBA", (1, 1), (0, 0, 0, 0)).save(ASSETS / "plymouth" / "tpm-marker.png", optimize=True)

    # GRUB and wallpapers.
    clean_1080 = clean_background(1920, 1080)
    grub_assets(mark, clean_1080)
    for W, H in WALLPAPER_SIZES:
        wp = wallpaper(W, H, mark) if (W, H) != (1920, 1080) else clean_background(W, H)
        if (W, H) == (1920, 1080):
            img = clean_background(W, H).convert("RGBA")
            side = round(min(W, H) * 0.42)
            m = mark.resize((side, side), Image.LANCZOS)
            m.putalpha(m.getchannel("A").point(lambda v: round(v * 0.16)))
            img.alpha_composite(m, ((W - side) // 2, round(H * 0.5 - side / 2)))
            wp = img.convert("RGB")
        out = ASSETS / "wallpapers" / "Raye-Shade" / "contents" / "images"
        wp.save(out / f"{W}x{H}.png", optimize=True)
    write_wallpaper_metadata()
    make_preview(mark, lockup, clean_1080.resize((480, 270), Image.LANCZOS))

    print(f"generated assets in {ASSETS}")
    print(f"mark: {mark.size}, lockup: {lockup.size}")


if __name__ == "__main__":
    main()

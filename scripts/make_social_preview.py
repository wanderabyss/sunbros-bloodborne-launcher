"""Makes docs/images/social-preview.png, the 1280 x 640 card GitHub shows for shared links.

The art is the launcher's own Home art (bloodborne_pc/launcher/art/hero.png), with the text in its
dark left third. Text is IBM Plex Sans (shipped with the launcher, OFL) and Palatino Linotype from
Windows for the title. Drawn at 2x and scaled down, so small text stays sharp.

    python scripts/make_social_preview.py [--variant cinematic|window] [--out PATH]

GitHub takes the card by hand: Settings > General > Social preview (there is no API for it).
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "bloodborne_pc" / "launcher"
FONTS = LAUNCHER / "assets" / "fonts"
WIN_FONTS = Path("C:/Windows/Fonts")
S = 2  # drawing scale
W, H = 1280 * S, 640 * S

GOLD = (214, 178, 108)
IVORY = (240, 232, 216)
MUTED = (188, 182, 170)
FEATURES = ["DLSS 4.5 & DLSS 5", "Native HDR", "7.1 spatial audio", "120 FPS", "Seamless co-op"]


def font(name, size):
    path = FONTS / name if (FONTS / name).is_file() else WIN_FONTS / name
    return ImageFont.truetype(str(path), size * S)


def background():
    hero = Image.open(LAUNCHER / "art" / "hero.png").convert("RGB")
    # Cover 2:1, kept a little left of centre so the hunter and the moon stay in.
    scale = W / hero.width
    art = hero.resize((W, round(hero.height * scale)), Image.LANCZOS)
    top = round((art.height - H) * 0.55)
    art = art.crop((0, top, W, top + H))
    px = np.asarray(art, dtype=np.float32) / 255.0
    x = np.linspace(0.0, 1.0, W)[None, :, None]
    y = np.linspace(0.0, 1.0, H)[:, None, None]
    # Darken the left for the text, and the bottom edge for the footer.
    left = np.clip(1.0 - (x - 0.18) / 0.5, 0.0, 1.0) ** 1.6 * 0.78
    bottom = np.clip((y - 0.72) / 0.28, 0.0, 1.0) ** 1.5 * 0.55
    shade = 1.0 - np.maximum(left, bottom)
    px = px * shade
    return Image.fromarray(np.clip(px * 255.0 + 0.5, 0, 255).astype(np.uint8))


def logo(size):
    img = Image.open(ROOT / "docs" / "images" / "sunbros-logo.png").convert("RGB").resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    ring = ImageDraw.Draw(out)
    ring.ellipse((0, 0, size - 1, size - 1), outline=GOLD + (255,), width=3 * S)
    return out


def shadowed_text(base, xy, text, fnt, fill, blur=6, alpha=170):
    shadow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).text((xy[0], xy[1] + 2 * S), text, font=fnt, fill=(0, 0, 0, alpha))
    base.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(blur * S)))
    ImageDraw.Draw(base).text(xy, text, font=fnt, fill=fill)


def chips(base, x, y, items):
    fnt = font("IBMPlexSans-SemiBold.ttf", 17)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pad_x, pad_y, gap, row_gap = 16 * S, 8 * S, 10 * S, 12 * S
    start_x, max_x = x, x + 500 * S  # three chips, then two
    for item in items:
        tw = d.textlength(item, font=fnt)
        w = int(tw + 2 * pad_x)
        h = int(fnt.size * 1.2 + 2 * pad_y)
        if x + w > max_x:
            x, y = start_x, y + h + row_gap
        d.rounded_rectangle((x, y, x + w, y + h), radius=h // 2, fill=(18, 16, 14, 150),
                            outline=GOLD + (190,), width=max(1, S))
        d.text((x + pad_x, y + pad_y - 1 * S), item, font=fnt, fill=IVORY + (255,))
        x += w + gap
    base.alpha_composite(layer)
    return y + h


def window_card(base):
    shot = Image.open(ROOT / "docs" / "images" / "launcher-4.4.1-home.png").convert("RGBA")
    w = 560 * S
    shot = shot.resize((w, round(shot.height * w / shot.width)), Image.LANCZOS)
    r = 14 * S
    mask = Image.new("L", shot.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, shot.width - 1, shot.height - 1), radius=r, fill=255)
    x, y = W - shot.width - 56 * S, (H - shot.height) // 2 - 10 * S
    shadow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((x, y + 14 * S, x + shot.width, y + shot.height + 14 * S), radius=r, fill=(0, 0, 0, 200))
    base.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(22 * S)))
    base.paste(shot, (x, y), mask)
    ImageDraw.Draw(base).rounded_rectangle((x, y, x + shot.width - 1, y + shot.height - 1), radius=r,
                                           outline=GOLD + (200,), width=max(1, S))


def make(variant):
    base = background().convert("RGBA")
    if variant == "window":
        window_card(base)
    left = 72 * S
    d = ImageDraw.Draw(base)
    size = 64 * S
    base.alpha_composite(logo(size), (left, 80 * S))
    d.text((left + size + 18 * S, 90 * S), "SUNBRO'S EDITION", font=font("IBMPlexSans-SemiBold.ttf", 17),
           fill=GOLD, spacing=0)
    d.text((left + size + 18 * S, 116 * S), "Free, open-source launcher for Windows", font=font("IBMPlexSans-Regular.ttf", 17),
           fill=MUTED)
    title = font("pala.ttf", 76)
    shadowed_text(base, (left - 3 * S, 186 * S), "Bloodborne", title, IVORY)
    shadowed_text(base, (left, 276 * S), "on PC", font("palai.ttf", 50), GOLD)
    d = ImageDraw.Draw(base)
    d.text((left, 354 * S), "Plays your own copy of the PS4 game.", font=font("IBMPlexSans-Regular.ttf", 22), fill=IVORY)
    chips(base, left, 406 * S, FEATURES)
    footer = font("IBMPlexSans-Regular.ttf", 17)
    d.text((left, 574 * S), "github.com/wanderabyss/sunbros-bloodborne-launcher", font=footer, fill=MUTED)
    return base.convert("RGB").resize((1280, 640), Image.LANCZOS)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--variant", choices=("cinematic", "window"), default="cinematic")
    parser.add_argument("--out", default=str(ROOT / "docs" / "images" / "social-preview.png"))
    args = parser.parse_args()
    out = Path(args.out)
    make(args.variant).save(out, optimize=True)
    print(f"{out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()

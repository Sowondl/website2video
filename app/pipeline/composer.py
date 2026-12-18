import asyncio
import io
import os
import urllib.request
from urllib.parse import urljoin
from typing import List, Optional

from PIL import Image, ImageDraw, ImageFont

from app.models import Scene, Storyboard
from app.pipeline.scraper import SiteData

WIDTH, HEIGHT = 1920, 1080
FPS = 24

_BOLD_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
_REG_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]


def _load_font(paths: List[str], size: int):
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _hex_to_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def _luminance(rgb: tuple) -> float:
    return 0.299 * rgb[0] / 255 + 0.587 * rgb[1] / 255 + 0.114 * rgb[2] / 255


def _ease(t: float) -> float:
    return t * t * (3 - 2 * t)


def _has_cjk(text: str) -> bool:
    return any(ord(c) > 0x2E7F for c in text)


def _wrap(text: str, font, max_w: int) -> List[str]:
    if not text:
        return []
    if _has_cjk(text):
        lines: List[str] = []
        curr = ""
        for ch in text:
            if font.getbbox(curr + ch)[2] > max_w and curr:
                lines.append(curr)
                curr = ch
            else:
                curr += ch
        if curr:
            lines.append(curr)
        return lines
    words = text.split()
    lines = []
    curr: List[str] = []
    for word in words:
        test = " ".join(curr + [word])
        if font.getbbox(test)[2] > max_w and curr:
            lines.append(" ".join(curr))
            curr = [word]
        else:
            curr.append(word)
    if curr:
        lines.append(" ".join(curr))
    return lines


def _gradient_bg(draw: ImageDraw.Draw, bg_rgb: tuple) -> None:
    for y in range(HEIGHT):
        f = 1.0 - (y / HEIGHT) * 0.35
        r, g, b = (min(255, int(c * f)) for c in bg_rgb)
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b))


def render_frame(
    scene: Scene,
    t: float,
    screenshot: Optional[Image.Image],
    brand_colors: List[str],
    path: str,
    logo_img: Optional[Image.Image] = None,
) -> None:
    font_h = _load_font(_BOLD_FONTS, 90)
    font_b = _load_font(_REG_FONTS, 48)

    frame = Image.new("RGB", (WIDTH, HEIGHT), (20, 20, 30))

    if scene.background == "screenshot" and screenshot is not None:
        scale = 1.0 + 0.08 * (1.0 - _ease(t))
        sw, sh = int(WIDTH * scale), int(HEIGHT * scale)
        resized = screenshot.resize((sw, sh), Image.LANCZOS)
        xo, yo = (sw - WIDTH) // 2, (sh - HEIGHT) // 2
        frame.paste(resized.crop((xo, yo, xo + WIDTH, yo + HEIGHT)))
        overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 155))
        frame = frame.convert("RGBA")
        frame.alpha_composite(overlay)
        frame = frame.convert("RGB")
        text_color: tuple = (255, 255, 255)
        accent: tuple = (110, 190, 255)
    else:
        bg_hex = (
            scene.background
            if scene.background.startswith("#")
            else (brand_colors[0] if brand_colors else "#1a1a2e")
        )
        bg_rgb = _hex_to_rgb(bg_hex)
        draw = ImageDraw.Draw(frame)
        _gradient_bg(draw, bg_rgb)
        is_dark = _luminance(bg_rgb) < 0.5
        text_color = (255, 255, 255) if is_dark else (20, 20, 30)
        accent = (110, 190, 255) if is_dark else (0, 80, 160)

    draw = ImageDraw.Draw(frame)

    if scene.layout == "logo_splash":
        # Draw logo above headline if available
        hl = _wrap(scene.headline, font_h, WIDTH - 240)
        body = _wrap(scene.body, font_b, WIDTH - 320) if scene.body else []
        logo_h = 0
        if logo_img is not None:
            logo_h = 180 + 40  # logo height + gap
        total_h = logo_h + len(hl) * 115 + (len(body) * 62 + 40 if body else 0)
        y = (HEIGHT - total_h) // 2
        if logo_img is not None:
            lw, lh = logo_img.size
            lx = (WIDTH - lw) // 2
            if logo_img.mode == "RGBA":
                fr_rgba = frame.convert("RGBA")
                fr_rgba.paste(logo_img, (lx, y), logo_img)
                frame = fr_rgba.convert("RGB")
                draw = ImageDraw.Draw(frame)
            else:
                frame.paste(logo_img, (lx, y))
            y += lh + 40
        for line in hl:
            bb = font_h.getbbox(line)
            x = (WIDTH - (bb[2] - bb[0])) // 2
            draw.text((x + 2, y + 2), line, font=font_h, fill=(0, 0, 0))
            draw.text((x, y), line, font=font_h, fill=text_color)
            y += 115
        if body:
            y += 24
            for line in body:
                bb = font_b.getbbox(line)
                x = (WIDTH - (bb[2] - bb[0])) // 2
                draw.text((x, y), line, font=font_b, fill=accent)
                y += 62

    elif scene.layout in ("fullscreen_text", "text_over_screenshot"):
        hl = _wrap(scene.headline, font_h, WIDTH - 240)
        body = _wrap(scene.body, font_b, WIDTH - 320) if scene.body else []
        total_h = len(hl) * 115 + (len(body) * 62 + 40 if body else 0)
        y = (HEIGHT - total_h) // 2
        for line in hl:
            bb = font_h.getbbox(line)
            x = (WIDTH - (bb[2] - bb[0])) // 2
            draw.text((x + 2, y + 2), line, font=font_h, fill=(0, 0, 0))
            draw.text((x, y), line, font=font_h, fill=text_color)
            y += 115
        if body:
            y += 24
            for line in body:
                bb = font_b.getbbox(line)
                x = (WIDTH - (bb[2] - bb[0])) // 2
                draw.text((x, y), line, font=font_b, fill=accent)
                y += 62

    elif scene.layout == "split_text_image":
        if screenshot is not None:
            right = screenshot.resize((960, HEIGHT), Image.LANCZOS)
            frame.paste(right, (960, 0))
            grad = Image.new("RGBA", (160, HEIGHT), (0, 0, 0, 0))
            gd = ImageDraw.Draw(grad)
            for x in range(160):
                a = int(255 * (1 - x / 160))
                gd.line([(x, 0), (x, HEIGHT)], fill=(20, 20, 30, a))
            fr_rgba = frame.convert("RGBA")
            fr_rgba.paste(grad, (800, 0), grad)
            frame = fr_rgba.convert("RGB")
            draw = ImageDraw.Draw(frame)
        hl = _wrap(scene.headline, font_h, 820)
        body = _wrap(scene.body, font_b, 820) if scene.body else []
        total_h = len(hl) * 115 + (len(body) * 62 + 40 if body else 0)
        y = (HEIGHT - total_h) // 2
        for line in hl:
            draw.text((82, y + 2), line, font=font_h, fill=(0, 0, 0))
            draw.text((80, y), line, font=font_h, fill=text_color)
            y += 115
        if body:
            y += 24
            for line in body:
                draw.text((80, y), line, font=font_b, fill=accent)
                y += 62

    frame.save(path, "PNG")


async def compose_frames(
    storyboard: Storyboard, site_data: SiteData, output_dir: str
) -> str:
    frames_dir = os.path.join(output_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    screenshot: Optional[Image.Image] = None
    if site_data.screenshot_path and os.path.exists(site_data.screenshot_path):
        screenshot = Image.open(site_data.screenshot_path).convert("RGB")
        screenshot = screenshot.resize((WIDTH, HEIGHT), Image.LANCZOS)

    # Download logo for logo_splash scene
    logo_img: Optional[Image.Image] = None
    if site_data.logo_url:
        try:
            def _fetch_logo(url: str) -> Image.Image:
                with urllib.request.urlopen(url, timeout=10) as r:
                    return Image.open(io.BytesIO(r.read())).convert("RGBA")
            raw_logo = await asyncio.to_thread(_fetch_logo, site_data.logo_url)
            raw_logo.thumbnail((400, 180), Image.LANCZOS)
            logo_img = raw_logo
        except Exception:
            pass

    idx = 0
    for scene in storyboard.scenes:
        n = max(1, int(scene.duration * FPS))
        for f in range(n):
            t = f / n if n > 1 else 0.5
            path = os.path.join(frames_dir, f"frame_{idx:06d}.png")
            await asyncio.to_thread(
                render_frame, scene, t, screenshot, site_data.brand_colors, path, logo_img
            )
            idx += 1

    return frames_dir

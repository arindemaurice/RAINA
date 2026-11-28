"""Surgical Transparent RGBA Sprite Extractor for the 3 Canonical RAINA Robot Images.

Author: Arinde Maurice
Produces crisp, halo-free, zero-background-box RGBA PNGs from:
  1. robot/appearance/references/chassis_01_hover_pod.jpg         -> photo_hover_pod.png
  2. robot/appearance/references/chassis_02_bipedal_companion.jpg -> photo_bipedal.png
  3. robot/appearance/references/chassis_03_stealth_analyst.jpg   -> photo_analyst.png
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
REF_DIR = ROOT / "robot" / "appearance" / "references"
OUT_DIR = ROOT / "robot" / "appearance" / "photo"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def flood_exterior(bg_cand: np.ndarray, seeds: list[tuple[int, int]] | None = None) -> np.ndarray:
    """4-connected flood-fill from image borders (plus optional interior gap seed points)."""
    h, w = bg_cand.shape
    vis = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        if bg_cand[0, x]:
            vis[0, x] = True
            q.append((0, x))
        if bg_cand[h - 1, x]:
            vis[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if bg_cand[y, 0] and not vis[y, 0]:
            vis[y, 0] = True
            q.append((y, 0))
        if bg_cand[y, w - 1] and not vis[y, w - 1]:
            vis[y, w - 1] = True
            q.append((y, w - 1))
    for sy, sx in (seeds or []):
        if 0 <= sy < h and 0 <= sx < w and bg_cand[sy, sx] and not vis[sy, sx]:
            vis[sy, sx] = True
            q.append((sy, sx))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not vis[ny, nx] and bg_cand[ny, nx]:
                vis[ny, nx] = True
                q.append((ny, nx))
    return vis


def save_trimmed(rgba: Image.Image, out_name: str, target_h: int = 560) -> None:
    arr = np.asarray(rgba).copy()
    arr[:, :, 3] = np.where(arr[:, :, 3] < 32, 0, arr[:, :, 3])
    clean = Image.fromarray(arr, "RGBA")
    bbox = clean.getchannel("A").point(lambda a: 255 if a > 36 else 0).getbbox()
    if bbox:
        pad = 8
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(clean.width, bbox[2] + pad)
        y1 = min(clean.height, bbox[3] + pad)
        clean = clean.crop((x0, y0, x1, y1))
    scale = target_h / float(clean.height)
    resized = clean.resize((max(1, int(round(clean.width * scale))), target_h), Image.Resampling.LANCZOS)
    rarr = np.asarray(resized).copy()
    rarr[:, :, 3] = np.where(
        rarr[:, :, 3] < 48,
        0,
        np.clip((rarr[:, :, 3].astype(int) - 28) * 255 // 195, 0, 255),
    ).astype(np.uint8)
    final = Image.fromarray(rarr, "RGBA")
    final.save(OUT_DIR / out_name, "PNG", optimize=True)
    print(f"[OK] {out_name:22s} -> {final.size}")


def extract_hover_pod() -> None:
    """Image 1 (956x1024): Glossy white floating Hover-Pod."""
    im = Image.open(REF_DIR / "chassis_01_hover_pod.jpg").convert("RGB")
    w, h = im.size
    a = np.asarray(im, dtype=np.int16)
    mx = a.max(axis=2)
    mn = a.min(axis=2)
    sat = mx - mn

    # Tight interior guard strictly inside the upper helmet dome specular highlight
    helmet_layer = Image.new("L", (w, h), 0)
    ImageDraw.Draw(helmet_layer).ellipse((255, 134, 775, 585), fill=255)
    helmet_layer = helmet_layer.rotate(14, resample=Image.Resampling.BILINEAR, center=(515, 360))
    guard_img = Image.new("L", (w, h), 0)
    gd = ImageDraw.Draw(guard_img)
    gd.ellipse((415, 520, 695, 780), fill=255)  # strictly inside torso
    gd.ellipse((225, 485, 365, 625), fill=255)  # strictly inside left arm
    gd.ellipse((745, 375, 862, 520), fill=255)  # strictly inside right arm
    guard = (np.asarray(helmet_layer) > 128) | (np.asarray(guard_img) > 128)

    is_white_or_checker = ((mn > 220) & (sat < 22)) | ((np.arange(h)[:, None] > 760) & (mn > 192) & (sat < 32))
    bg = flood_exterior(is_white_or_checker & (~guard))

    alpha = Image.fromarray(((~bg) * 255).astype(np.uint8), "L")
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.0))
    rgba = im.convert("RGBA")
    rgba.putalpha(alpha)
    save_trimmed(rgba, "photo_hover_pod.png")


def extract_bipedal() -> None:
    """Image 2 (700x399): Articulated 3D Bipedal Companion on white studio background."""
    im = Image.open(REF_DIR / "chassis_02_bipedal_companion.jpg").convert("RGB")
    w, h = im.size
    a = np.asarray(im, dtype=np.int16)
    mx = a.max(axis=2)
    mn = a.min(axis=2)
    sat = mx - mn

    guard_img = Image.new("L", (w, h), 0)
    gd = ImageDraw.Draw(guard_img)
    gd.ellipse((264, 34, 470, 196), fill=255)   # helmet interior
    gd.ellipse((316, 204, 416, 320), fill=255)  # chest interior
    guard = np.asarray(guard_img) > 128

    bg_cand = (mn > 238) & (sat < 14) & (~guard)
    # Seed exterior borders PLUS the exact studio gaps under both arms & between the boots
    gap_seeds = [(255, 298), (275, 302), (255, 434), (275, 430), (350, 366)]
    bg = flood_exterior(bg_cand, seeds=gap_seeds)

    alpha = Image.fromarray(((~bg) * 255).astype(np.uint8), "L")
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    rgba = im.convert("RGBA")
    rgba.putalpha(alpha)
    save_trimmed(rgba, "photo_bipedal.png")


def extract_cyber_analyst() -> None:
    """Image 3 (1024x1024): Matte obsidian thinker + pedestal + glowing cyan HUD (zero navy backdrop!)."""
    im = Image.open(REF_DIR / "chassis_03_stealth_analyst.jpg").convert("RGB")
    w, h = im.size
    arr = np.asarray(im, dtype=np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    # Outer bounding mask around the robot + pedestal
    sil_img = Image.new("L", (w, h), 0)
    sd = ImageDraw.Draw(sil_img)
    sd.ellipse((282, 198, 706, 562), fill=255)                 # 3D head
    sd.rounded_rectangle((268, 342, 310, 466), 18, fill=255)   # left ear
    sd.rounded_rectangle((682, 342, 722, 466), 18, fill=255)   # right ear
    sd.polygon([(412, 545), (582, 545), (642, 718), (348, 718)], fill=255)  # slim torso + shoulders
    sd.ellipse((326, 610, 462, 756), fill=255)                 # raised thinking arm
    sd.ellipse((538, 650, 676, 766), fill=255)                 # resting arm
    sd.ellipse((302, 722, 692, 862), fill=255)                 # crossed legs
    sd.ellipse((224, 838, 774, 962), fill=255)                 # pedestal top
    sd.rectangle((224, 892, 774, 998), fill=255)               # pedestal cylinder
    sd.ellipse((218, 945, 780, 1022), fill=255)                # pedestal base

    in_sil = np.asarray(sil_img) > 128
    # Exclude deep-navy background pockets between neck/elbows/waist:
    # Navy backdrop has strong blue bias (b - r > 13) AND very dark red/green (r < 24, g < 36)
    is_navy_backdrop = ((b - r) > 13.0) & (r < 24.0) & (g < 36.0)
    body_mask = Image.fromarray(((in_sil & (~is_navy_backdrop)) * 255).astype(np.uint8), "L")
    body_mask = body_mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.4))

    # Bright cyan holographic HUD glyphs floating around head
    cyan_strength = np.maximum(0.0, (g * 0.65 + b * 0.55) - r * 1.1 - 36.0)
    hud_alpha = np.where(np.arange(h)[:, None] < 520, np.clip(cyan_strength * 3.4, 0.0, 255.0), 0.0)

    combined = np.maximum(np.asarray(body_mask, dtype=np.float32), hud_alpha).clip(0, 255).astype(np.uint8)
    rgba = im.convert("RGBA")
    rgba.putalpha(Image.fromarray(combined, "L"))
    save_trimmed(rgba, "photo_analyst.png")


if __name__ == "__main__":
    extract_hover_pod()
    extract_bipedal()
    extract_cyber_analyst()

"""Multi-Format High-Visibility RGBA Sprite Renderer for RAINA Desktop Robot.

Author: Arinde Maurice
Supports ALL 7 selectable robot formats with live custom colors, RYNA color themes, and Chassis Hue shift:
  Hero 3D Image Robots (Original RYNA + Your 3 Canonical RAINA Robot Designs):
    1. ryna_classic     — Original RYNA 4-phase walking, sitting, thinking (hand on temple) & sleeping CGI sprites
    2. astra_hover_pod  — Glossy 3D Floating Hover-Pod (from chassis_01_hover_pod.jpg) with live custom glow/shell
    3. aero_bipedal     — Articulated 3D Chibi Bipedal Companion (from chassis_02_bipedal_companion.jpg)
    4. cyber_analyst    — Matte Obsidian 3D Cyber-Analyst + Holographic HUD (from chassis_03_stealth_analyst.jpg)
  Stylized Custom-Shell Vector Skins:
    5. vector_hover_pod — Stylized 4-zone custom-color vector Hover-Pod
    6. vector_bipedal   — Stylized 4-zone custom-color vector Aero Bipedal
    7. vector_analyst   — Stylized 4-zone custom-color vector Cyber-Analyst
"""

from __future__ import annotations

import colorsys
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

PHOTO_MAP: dict[str, str] = {
    "astra_hover_pod": "photo_hover_pod.png",
    "photo_hover_pod": "photo_hover_pod.png",
    "aero_bipedal": "photo_bipedal.png",
    "photo_bipedal": "photo_bipedal.png",
    "cyber_analyst": "photo_analyst.png",
    "photo_analyst": "photo_analyst.png",
}

VECTOR_ALIAS: dict[str, str] = {
    "vector_hover_pod": "astra_hover_pod",
    "vector_bipedal": "aero_bipedal",
    "vector_analyst": "cyber_analyst",
}

_DEFAULT_EYES = {"original", "default", "none", "", "#4df7ff", "#22d3ee", "#2af5ff", "#38bdf8"}
_DEFAULT_SHELL = {"original", "default", "none", "", "#f6f9ff", "#e6edf5", "#f8fafc", "#ffffff"}


def _hex_rgba(hex_str: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = str(hex_str or "").strip().lstrip("#")
    if len(h) == 6:
        try:
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)
        except ValueError:
            pass
    return (34, 211, 238, alpha)


def prepare_for_tk_transparent(img: Image.Image, rim_rgba: tuple[int, int, int] | None = None) -> Image.Image:
    """Ensures 100% crisp visibility on Windows Tkinter `wm_attributes('-transparentcolor', '#010203')`:
    - Snaps soft outer alpha cleanly so `#010203` never bleeds dark fringes around edges.
    - Adds an optional subtle luminous rim aura so dark obsidian robots stand out on black wallpapers.
    - Nudges any interior `(1, 2, 3)` RGB pixel to `(3, 2, 3)` so Windows NEVER punches holes inside dark visors!
    """
    rgba = img.convert("RGBA")
    if rim_rgba is not None:
        a_ch = rgba.getchannel("A")
        dilated = a_ch.filter(ImageFilter.MaxFilter(5))
        rim_alpha = ImageOps.autocontrast(Image.blend(a_ch, dilated, 0.5)).point(lambda v: 210 if v > 45 else 0)
        rim_layer = Image.new("RGBA", rgba.size, (rim_rgba[0], rim_rgba[1], rim_rgba[2], 0))
        rim_layer.putalpha(rim_alpha)
        base_solid = rgba.copy()
        base_solid.putalpha(a_ch.point(lambda v: 255 if v >= 88 else 0))
        rim_layer.alpha_composite(base_solid)
        rgba = rim_layer

    r, g, b, a = rgba.split()
    clean_a = a.point(lambda v: 255 if v >= 88 else 0)
    safe_r = r.point(lambda v: 3 if v == 1 else v)
    return Image.merge("RGBA", (safe_r, g, b, clean_a))


def apply_ryna_accent_tint(img: Image.Image, accent_color: str, shell_hex: str = "#F6F9FF") -> Image.Image:
    """Exact RYNA v1.0.0 `_apply_appearance_transform` colorizer so RYNA's 8 Color Themes & Chassis Hue
    slider recolor Original RYNA (and optionally 3D robots) identically to updated RYNA!"""
    col = str(accent_color or "").strip()
    if col.lower() in ("original", "default", "none", ""):
        return img

    r, g, b, a = img.split()
    rgb = Image.merge("RGB", (r, g, b))
    tr, tg, tb, _ = _hex_rgba(col)
    sr, sg, sb, _ = _hex_rgba(shell_hex)
    if shell_hex.lower() in _DEFAULT_SHELL:
        hl_r = min(255, int(tr * 0.4 + 255 * 0.6))
        hl_g = min(255, int(tg * 0.4 + 255 * 0.6))
        hl_b = min(255, int(tb * 0.4 + 255 * 0.6))
    else:
        hl_r = min(255, int(sr * 0.65 + tr * 0.35))
        hl_g = min(255, int(sg * 0.65 + tg * 0.35))
        hl_b = min(255, int(sb * 0.65 + tb * 0.35))

    colored = ImageOps.colorize(
        ImageOps.grayscale(rgb),
        black=(10, 10, 15),
        mid=(tr, tg, tb),
        white=(hl_r, hl_g, hl_b),
        midpoint=120,
    )
    blended = Image.blend(rgb, colored, alpha=0.88)
    br, bg_c, bb = blended.split()
    return Image.merge("RGBA", (br, bg_c, bb, a))


def _tint_photo_pure_pil(
    img: Image.Image,
    shell_hex: str,
    eyes_hex: str,
    accent_color: str = "original",
    is_dark_chassis: bool = False,
) -> Image.Image:
    """Pure-Pillow HSV glow hue-shift + optional shell/theme tint."""
    out = img.convert("RGBA")
    alpha = out.getchannel("A")
    rgb = out.convert("RGB")

    eff_eyes = accent_color if accent_color.lower() not in ("original", "default", "none", "") else eyes_hex

    # 1. Rotate glowing cyan eyes/core/HUD to match chosen `eff_eyes`
    if eff_eyes.lower() not in _DEFAULT_EYES:
        er, eg, eb, _ = _hex_rgba(eff_eyes)
        th, ts, _ = colorsys.rgb_to_hsv(er / 255.0, eg / 255.0, eb / 255.0)
        if ts > 0.12:
            shift = int(round((th - 0.52) * 255.0)) % 256
            h_ch, s_ch, v_ch = rgb.convert("HSV").split()
            sat_mask = s_ch.point(lambda s: 255 if s > 62 else 0)
            val_mask = v_ch.point(lambda v: 255 if v > 55 else 0)
            glow_mask = Image.composite(sat_mask, Image.new("L", rgb.size, 0), val_mask)
            shifted_h = h_ch.point(lambda h: (h + shift) % 256)
            new_h = Image.composite(shifted_h, h_ch, glow_mask)
            rgb = Image.merge("HSV", (new_h, s_ch, v_ch)).convert("RGB")

    # 2. Optional custom shell color or RYNA accent theme tint on neutral armor
    tint_source = shell_hex if shell_hex.lower() not in _DEFAULT_SHELL else (
        accent_color if accent_color.lower() not in ("original", "default", "none", "") else "original"
    )
    if (not is_dark_chassis) and tint_source.lower() not in _DEFAULT_SHELL:
        sr, sg, sb, _ = _hex_rgba(tint_source)
        _, s_ch, v_ch = rgb.convert("HSV").split()
        armor_s = s_ch.point(lambda s: 255 if s < 52 else 0)
        armor_v = v_ch.point(lambda v: 255 if v > 110 else 0)
        armor_mask = Image.composite(armor_s, Image.new("L", rgb.size, 0), armor_v)
        tinted = ImageOps.colorize(
            ImageOps.grayscale(rgb),
            black=(14, 18, 28),
            mid=(int(sr * 0.85), int(sg * 0.85), int(sb * 0.85)),
            white=(min(255, sr + 36), min(255, sg + 36), min(255, sb + 36)),
        )
        blended = Image.blend(rgb, tinted, 0.70)
        rgb = Image.composite(blended, rgb, armor_mask)

    r, g, b = rgb.split()
    return Image.merge("RGBA", (r, g, b, alpha))


def render_pose_set(
    fmt: str,
    size_px: int,
    assets_dir: Path,
    shell_hex: str,
    trim_hex: str,
    eyes_hex: str,
    core_hex: str,
    hud_hex: str,
    accessory: str = "none",
    material: str = "cosmic_nebula",
    for_tk_window: bool = False,
    accent_color: str = "original",
) -> dict[str, Image.Image]:
    eff_eyes = accent_color if accent_color.lower() not in ("original", "default", "none", "") else eyes_hex
    er, eg, eb, _ = _hex_rgba(eff_eyes)
    rim = (er, eg, eb) if fmt in ("cyber_analyst", "photo_analyst") else None

    if fmt == "ryna_classic":
        base = _render_ryna_classic(size_px, assets_dir, shell_hex, eff_eyes, accent_color=accent_color)
        base["blink"] = base["sleep"]
        base["speak"] = base["stand"]
    elif fmt in PHOTO_MAP:
        base = _render_photo_robot(fmt, size_px, assets_dir, shell_hex, eff_eyes, accent_color=accent_color)
    else:
        vec_fmt = VECTOR_ALIAS.get(fmt, fmt)
        poses = ("walk_a", "walk_mid", "walk_b", "stand", "think", "sit", "sleep", "blink", "speak")
        base = {
            pose: _draw_vector_robot(
                fmt=vec_fmt,
                pose=pose,
                target_px=size_px,
                shell=_hex_rgba(shell_hex),
                trim=_hex_rgba(trim_hex),
                eyes=_hex_rgba(eff_eyes),
                core=_hex_rgba(core_hex),
                hud=_hex_rgba(hud_hex),
                accessory=accessory,
                material=material,
            )
            for pose in poses
        }

    if for_tk_window:
        return {k: prepare_for_tk_transparent(v, rim_rgba=rim) for k, v in base.items()}
    return base


def _render_photo_robot(
    fmt: str,
    size_px: int,
    assets_dir: Path,
    shell_hex: str,
    eyes_hex: str,
    accent_color: str = "original",
) -> dict[str, Image.Image]:
    """Renders the user's 3 canonical 3D RAINA robot images with animated poses & custom color tinting."""
    fname = PHOTO_MAP[fmt]
    path = assets_dir.parent / "photo" / fname
    if not path.is_file():
        return {
            k: _draw_vector_robot(
                "astra_hover_pod", k, size_px,
                _hex_rgba(shell_hex), (26, 35, 82, 255), _hex_rgba(eyes_hex), (123, 97, 255, 255), (34, 211, 238, 255)
            )
            for k in ("walk_a", "walk_mid", "walk_b", "stand", "think", "sit", "sleep", "blink", "speak")
        }

    is_dark = "analyst" in fmt
    with Image.open(path) as raw:
        base = raw.convert("RGBA")
    base = _tint_photo_pure_pil(base, shell_hex=shell_hex, eyes_hex=eyes_hex, accent_color=accent_color, is_dark_chassis=is_dark)

    box = max(124, size_px - 4)
    base.thumbnail((box, box), Image.Resampling.LANCZOS)

    def place(img: Image.Image, dy: int = 0) -> Image.Image:
        c = Image.new("RGBA", (box + 10, box + 10), (0, 0, 0, 0))
        if img.width > c.width or img.height > c.height:
            img = img.copy()
            img.thumbnail((c.width - 2, c.height - 2), Image.Resampling.LANCZOS)
        x = (c.width - img.width) // 2
        y = max(0, min(c.height - img.height, c.height - img.height - 4 + dy))
        c.alpha_composite(img, (x, y))
        return c

    def dim(img: Image.Image, factor: float) -> Image.Image:
        r, g, b, a = img.split()
        rgb = ImageEnhance.Brightness(Image.merge("RGB", (r, g, b))).enhance(factor)
        return Image.merge("RGBA", (*rgb.split(), a))

    def rot(img: Image.Image, deg: float) -> Image.Image:
        return img.rotate(deg, resample=Image.Resampling.BICUBIC, expand=True)

    def scaled(img: Image.Image, k: float) -> Image.Image:
        return img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.Resampling.LANCZOS)

    return {
        "stand": place(base),
        "walk_mid": place(base),
        "walk_a": place(rot(base, 3.2), -4),
        "walk_b": place(rot(base, -3.2), -4),
        "think": place(rot(base, 4.2), -2),
        "speak": place(scaled(base, 1.04), -2),
        "sit": place(scaled(base, 0.94), 3),
        "sleep": place(dim(rot(scaled(base, 0.92), -6.5), 0.62), 4),
        "blink": place(dim(base, 0.86)),
    }


def _render_ryna_classic(
    size_px: int,
    assets_dir: Path,
    shell_hex: str,
    eyes_hex: str,
    accent_color: str = "original",
) -> dict[str, Image.Image]:
    mapping = {
        "walk_a": "ryna_walk_a.png",
        "walk_mid": "ryna_walk_mid.png",
        "walk_b": "ryna_walk_b.png",
        "stand": "ryna_stand.png",
        "think": "ryna_think.png",
        "sit": "ryna_sit.png",
        "sleep": "ryna_sleep.png",
    }
    res: dict[str, Image.Image] = {}
    max_dim = max(110, size_px - 8)
    tint_col = accent_color if accent_color.lower() not in ("original", "default", "none", "") else (
        eyes_hex if eyes_hex.lower() not in _DEFAULT_EYES else "original"
    )

    for pose, fname in mapping.items():
        p = assets_dir / fname
        if not p.is_file():
            p = assets_dir / "ryna_robot.png"
        if not p.is_file():
            res[pose] = _draw_vector_robot(
                "aero_bipedal", pose, size_px,
                _hex_rgba(shell_hex), (40, 58, 90, 255), _hex_rgba(eyes_hex), _hex_rgba(eyes_hex), _hex_rgba(eyes_hex)
            )
            continue
        with Image.open(p) as raw:
            img = raw.convert("RGBA")
        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        if tint_col.lower() != "original":
            img = apply_ryna_accent_tint(img, tint_col, shell_hex=shell_hex)
        res[pose] = img
    return res


def _draw_vector_robot(
    fmt: str,
    pose: str,
    target_px: int,
    shell: tuple[int, int, int, int],
    trim: tuple[int, int, int, int],
    eyes: tuple[int, int, int, int],
    core: tuple[int, int, int, int],
    hud: tuple[int, int, int, int],
    accessory: str = "none",
    material: str = "cosmic_nebula",
) -> Image.Image:
    W, H = 360, 360
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")

    visor = (8, 12, 24, 255)
    glow_soft = (core[0], core[1], core[2], 125)
    eye_soft = (eyes[0], eyes[1], eyes[2], 150)

    leg_shift_l = -14 if pose == "walk_a" else (14 if pose == "walk_b" else 0)
    leg_shift_r = 14 if pose == "walk_a" else (-14 if pose == "walk_b" else 0)

    if fmt == "astra_hover_pod":
        d.ellipse((116, 294, 244, 334), fill=glow_soft)
        d.ellipse((142, 298, 218, 320), fill=eye_soft)
        d.pieslice((112, 168, 248, 312), start=0, end=180, fill=trim, outline=core, width=4)
        d.rounded_rectangle((110, 196, 250, 252), radius=26, fill=shell, outline=trim, width=4)
        d.ellipse((162, 206, 198, 224), fill=eyes)
        if pose == "think":
            d.rounded_rectangle((68, 178, 110, 244), radius=20, fill=shell, outline=trim, width=4)
            d.rounded_rectangle((236, 118, 278, 194), radius=20, fill=shell, outline=trim, width=4)
            d.ellipse((242, 112, 272, 140), fill=trim)
        else:
            arm_dy = 12 if pose in ("sit", "sleep") else 0
            d.rounded_rectangle((58, 174 + arm_dy, 102, 242 + arm_dy), radius=22, fill=shell, outline=trim, width=4)
            d.ellipse((65, 178 + arm_dy, 95, 206 + arm_dy), fill=trim)
            d.rounded_rectangle((258, 174 + arm_dy, 302, 242 + arm_dy), radius=22, fill=shell, outline=trim, width=4)
            d.ellipse((265, 178 + arm_dy, 295, 206 + arm_dy), fill=trim)
        d.rounded_rectangle((62, 92, 76, 158), radius=7, fill=core)
        d.rounded_rectangle((284, 92, 298, 158), radius=7, fill=core)
        d.rounded_rectangle((72, 42, 288, 202), radius=74, fill=shell, outline=trim, width=5)
        d.rounded_rectangle((92, 64, 268, 182), radius=54, fill=visor, outline=eyes, width=4)
        _draw_face(d, fmt, pose, eyes, core)

    elif fmt == "aero_bipedal":
        if pose in ("sit", "sleep"):
            d.rounded_rectangle((106, 276, 172, 314), radius=16, fill=shell, outline=trim, width=4)
            d.rounded_rectangle((188, 276, 254, 314), radius=16, fill=shell, outline=trim, width=4)
        else:
            d.rounded_rectangle((128, 256 + leg_shift_l // 2, 168, 322 + leg_shift_l), radius=14, fill=shell, outline=trim, width=4)
            d.rounded_rectangle((192, 256 + leg_shift_r // 2, 232, 322 + leg_shift_r), radius=14, fill=shell, outline=trim, width=4)
            d.rounded_rectangle((120, 304 + leg_shift_l, 172, 330 + leg_shift_l), radius=10, fill=trim)
            d.rounded_rectangle((188, 304 + leg_shift_r, 240, 330 + leg_shift_r), radius=10, fill=trim)
        if pose == "think":
            d.rounded_rectangle((74, 196, 114, 264), radius=16, fill=shell, outline=trim, width=4)
            d.rounded_rectangle((242, 126, 282, 204), radius=16, fill=shell, outline=trim, width=4)
        else:
            d.rounded_rectangle((72, 194 - leg_shift_l // 2, 112, 262 - leg_shift_l // 2), radius=16, fill=shell, outline=trim, width=4)
            d.rounded_rectangle((248, 194 - leg_shift_r // 2, 288, 262 - leg_shift_r // 2), radius=16, fill=shell, outline=trim, width=4)
        d.rounded_rectangle((114, 186, 246, 278), radius=34, fill=shell, outline=trim, width=4)
        d.ellipse((152, 208, 208, 264), fill=trim, outline=eyes, width=3)
        d.ellipse((166, 222, 194, 250), fill=eyes)
        d.rounded_rectangle((62, 92, 78, 152), radius=8, fill=trim)
        d.rounded_rectangle((282, 92, 298, 152), radius=8, fill=trim)
        d.rounded_rectangle((74, 38, 286, 194), radius=72, fill=shell, outline=trim, width=5)
        d.pieslice((142, 34, 218, 72), start=180, end=360, fill=trim)
        d.rounded_rectangle((96, 62, 264, 176), radius=50, fill=visor, outline=eyes, width=3)
        _draw_face(d, fmt, pose, eyes, core)

    else:  # cyber_analyst
        d.rounded_rectangle((112, 268, 168, 322), radius=16, fill=shell, outline=eyes, width=3)
        d.rounded_rectangle((192, 268, 248, 322), radius=16, fill=shell, outline=eyes, width=3)
        d.rounded_rectangle((118, 190, 242, 282), radius=30, fill=shell, outline=eyes, width=3)
        d.ellipse((156, 214, 204, 262), fill=glow_soft, outline=core, width=3)
        d.ellipse((168, 226, 192, 250), fill=core)
        d.rounded_rectangle((78, 198, 114, 262), radius=16, fill=shell, outline=eyes, width=3)
        d.rounded_rectangle((246, 198, 282, 262), radius=16, fill=shell, outline=eyes, width=3)
        d.rounded_rectangle((76, 44, 284, 196), radius=68, fill=shell, outline=eyes, width=4)
        d.rounded_rectangle((96, 66, 264, 178), radius=46, fill=visor, outline=eyes, width=3)
        d.rectangle((26, 56, 64, 72), outline=hud, width=2)
        d.rectangle((296, 52, 336, 70), outline=hud, width=2)
        _draw_face(d, fmt, pose, eyes, core)

    if accessory == "holo_halo":
        d.ellipse((116, 10, 244, 34), outline=hud, width=4)
    elif accessory == "cyber_headphones":
        d.arc((54, 24, 306, 176), start=190, end=350, fill=core, width=8)
        d.rounded_rectangle((46, 86, 72, 160), radius=10, fill=core, outline=eyes, width=2)
        d.rounded_rectangle((288, 86, 314, 160), radius=10, fill=core, outline=eyes, width=2)
    elif accessory == "twin_antennae":
        d.line((132, 42, 114, 10), fill=trim, width=5)
        d.ellipse((106, 4, 122, 20), fill=eyes)
        d.line((228, 42, 246, 10), fill=trim, width=5)
        d.ellipse((238, 4, 254, 20), fill=eyes)
    elif accessory == "visor_crest":
        d.polygon([(156, 26), (180, 6), (204, 26), (192, 50), (168, 50)], fill=core, outline=eyes)

    return im.resize((target_px, target_px), Image.Resampling.LANCZOS)


def _draw_face(
    d: ImageDraw.ImageDraw,
    fmt: str,
    pose: str,
    eyes: tuple[int, int, int, int],
    core: tuple[int, int, int, int],
) -> None:
    if pose in ("sleep", "blink"):
        d.arc((118, 108, 164, 134), start=15, end=165, fill=eyes, width=6)
        d.arc((196, 108, 242, 134), start=15, end=165, fill=eyes, width=6)
        return

    if fmt == "astra_hover_pod":
        d.arc((116, 98, 164, 138), start=195, end=345, fill=eyes, width=8)
        d.arc((196, 98, 244, 138), start=195, end=345, fill=eyes, width=8)
    elif fmt == "aero_bipedal":
        for cx in (140, 220):
            d.ellipse((cx - 22, 96, cx + 22, 140), outline=eyes, width=6)
            d.ellipse((cx - 9, 109, cx + 9, 127), fill=eyes)
    else:
        for cx in (140, 220):
            d.pieslice((cx - 24, 96, cx + 24, 144), start=0, end=180, fill=eyes)
            d.ellipse((cx - 9, 112, cx + 9, 130), fill=(10, 18, 36, 255))

    if pose == "speak":
        d.rounded_rectangle((160, 144, 200, 164), radius=9, fill=eyes, outline=core, width=2)
    else:
        d.arc((162, 138, 198, 160), start=20, end=160, fill=eyes, width=6)

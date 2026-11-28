"""RAINA Monitor, Voice Customisation, Avatar Color Studio & Windows Device Control Panel.

Author: Arinde Maurice
Combines 100% of updated RYNA v1.0.0 (`assistant-repo/app/desktop/settings_panel.py`) sections:
  1. LIVE SYSTEM MONITOR (CPU/RAM/Disk/Power/Routine/Voice/Memories + Health/Desktop/Mute/Benchmark/OCR/Lock/Cancel)
  2. POSE & AUTONOMOUS ACTIONS (Auto Time, Walk, Stand, Think, Sit, Sleep + Floating/Docked modes)
  3. BEHAVIOR & CAPABILITIES (Walking, Search-Bar App Launch, Always On Top, Start with Windows,
     Continuous Listening, Left-Click Opens Settings, Allow App Launching, Allow Screen Vision)
  4. AVATAR & APPEARANCE CUSTOMIZER (Original RYNA + All 3 RAINA 3D Robots + 3 Vector Skins,
     RYNA's 8 Color Themes Original/Cyan/Blue/Green/Gold/Red/Violet/Pink, Chassis Hue 0°..359° slider,
     4 Custom 16.7M Color Wheel Pickers, Accessories, Materials, 📁 Open Avatar Folder, 🔄 Reload Sprites,
     and SHA-256 `.rainapkg` Profiles)
  5. ROBOT SIZE, VOICE & LOCAL MODEL (Size 125..260px, SAPI/Piper Voice + 🔊 Preview Voice, Pitch, Speed,
     Volume, Personality, Wake Word, Local GGUF Model, Reasoning Effort Faster/Balanced/Deep Genius)
  6. WINDOWS DEVICE ACCESS, OFFLINE RAG & MOBILE COMPANION (`● FULL OS ACCESS ACTIVE`, capability badges,
     `⚡ Test OS Access`, `📚 Index Docs Folder`, `📁 Smart File Find`, `📱 Phone URL` + `📋 Copy Phone Link`)
  7. RECENT ACTIVITY LOG + Footer Controls
"""

from __future__ import annotations

import colorsys
from datetime import datetime
import os
from pathlib import Path
import threading
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk
from typing import TYPE_CHECKING, Any

from apps.desktop_companion.voice_engine import PERSONALITY_PROSODY

if TYPE_CHECKING:
    from apps.desktop_companion.robot_window import RainaDesktopRobot

BG_ROOT = "#060d19"
BG_CARD = "#0b1629"
BG_INPUT = "#10203a"
BORDER = "#1e3a5f"
CYAN = "#22d3ee"
CYAN_SOFT = "#38bdf8"
GREEN = "#34d399"
AMBER = "#fbbf24"
RED = "#f87171"
TEXT_MAIN = "#eef5ff"
TEXT_MUTED = "#94a3b8"

RYNA_THEMES: list[tuple[str, str, int]] = [
    ("Original", "original", 0),
    ("Cyan",     "#00e5ff",  180),
    ("Blue",     "#2979ff",  220),
    ("Green",    "#00e676",  140),
    ("Gold",     "#ffab00",  40),
    ("Red",      "#ff1744",  0),
    ("Violet",   "#d500f9",  280),
    ("Pink",     "#ff4081",  330),
]


class RainaSettingsMonitorWindow:
    def __init__(self, robot: "RainaDesktopRobot") -> None:
        self.robot = robot
        self.db = robot.db
        self.voice = robot.voice
        self.bridge = robot.bridge
        self._closed = False
        self._refresh_job: str | None = None

        self.win = tk.Toplevel(robot.root)
        self.win.title("RAINA — Monitor, Voice & Avatar Settings")
        self.win.configure(bg=BG_ROOT)
        self.win.attributes("-topmost", True)
        self.win.protocol("WM_DELETE_WINDOW", self.close)

        pw = 535
        ph = min(850, robot.sh - 68)
        sx = int(max(18, min(robot.sw - pw - 18, robot.pos_x - pw - 14 if robot.pos_x > pw + 40 else robot.pos_x + robot.win_w + 14)))
        sy = int(max(18, min(robot.sh - ph - 52, robot.pos_y + robot.win_h - ph)))
        self.win.geometry(f"{pw}x{ph}+{sx}+{sy}")

        style = ttk.Style(self.win)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("Raina.TCombobox", fieldbackground=BG_INPUT, background=BG_CARD, foreground=TEXT_MAIN, arrowcolor=CYAN)

        self._build_scrollable_shell()
        self._build_sections()
        self._refresh_live()

    def _build_scrollable_shell(self) -> None:
        outer = tk.Frame(self.win, bg=BG_ROOT)
        outer.pack(fill="both", expand=True)

        self._scroll_canvas = tk.Canvas(outer, bg=BG_ROOT, highlightthickness=0)
        vbar = tk.Scrollbar(outer, orient="vertical", command=self._scroll_canvas.yview)
        self._scroll_canvas.configure(yscrollcommand=vbar.set)

        vbar.pack(side="right", fill="y")
        self._scroll_canvas.pack(side="left", fill="both", expand=True)

        self.container = tk.Frame(self._scroll_canvas, bg=BG_ROOT, padx=12, pady=10)
        self._cw_id = self._scroll_canvas.create_window((0, 0), window=self.container, anchor="nw")

        self.container.bind(
            "<Configure>",
            lambda _e: self._scroll_canvas.configure(scrollregion=self._scroll_canvas.bbox("all")),
        )
        self._scroll_canvas.bind(
            "<Configure>",
            lambda e: self._scroll_canvas.itemconfig(self._cw_id, width=e.width),
        )
        self.win.bind_all(
            "<MouseWheel>",
            lambda e: self._scroll_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units") if not self._closed else None,
        )

    def _section(self, title: str) -> tk.Frame:
        card = tk.Frame(self.container, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=10, pady=8)
        card.pack(fill="x", pady=(0, 8))
        tk.Label(card, text=title, fg=CYAN, bg=BG_CARD, font=("Segoe UI", 8, "bold"), anchor="w").pack(fill="x", pady=(0, 5))
        return card

    def _build_sections(self) -> None:
        s = self.db.get_all_settings()

        # --- Header ---
        hdr = tk.Frame(self.container, bg=BG_ROOT)
        hdr.pack(fill="x", pady=(0, 2))
        tk.Label(hdr, text="RAINA MONITOR & SETTINGS", fg=TEXT_MAIN, bg=BG_ROOT, font=("Segoe UI", 11, "bold")).pack(side="left")
        self._live_pill = tk.Label(hdr, text="● READY", fg=self.robot._ui_accent_hex(), bg=BG_CARD, padx=8, pady=2, font=("Segoe UI", 8, "bold"))
        self._live_pill.pack(side="right")
        tk.Label(
            self.container,
            text="RAINA v1.0.0  ·  Copyright (c) 2026 Arinde Maurice  ·  100% Local llama.cpp (Zero Cloud APIs)",
            fg=TEXT_MUTED, bg=BG_ROOT, anchor="w", font=("Segoe UI", 7),
        ).pack(fill="x", pady=(0, 7))

        # --- Quick Command / Talk Bar ---
        ask_card = self._section("ASK RAINA OR RUN WINDOWS COMMAND (VOICE OR TEXT)")
        ask_row = tk.Frame(ask_card, bg=BG_CARD)
        ask_row.pack(fill="x")
        self._ask_entry = tk.Entry(ask_row, bg=BG_INPUT, fg=TEXT_MAIN, insertbackground=CYAN, relief="flat", font=("Segoe UI", 9))
        self._ask_entry.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 5))
        self._ask_entry.insert(0, "Diagnose my computer")
        self._ask_entry.bind("<Return>", lambda _e: self._send_typed_prompt())

        tk.Button(
            ask_row, text="Send", command=self._send_typed_prompt, bg=CYAN, fg="#04101f",
            relief="flat", padx=9, pady=3, font=("Segoe UI", 8, "bold"), cursor="hand2"
        ).pack(side="left", padx=(0, 4))
        tk.Button(
            ask_row, text="🎤 Talk", command=self.robot.trigger_voice_interaction, bg=BG_INPUT, fg=GREEN,
            relief="flat", padx=8, pady=3, font=("Segoe UI", 8, "bold"), cursor="hand2"
        ).pack(side="left")

        # --- 1. Live System Monitor ---
        mon = self._section("LIVE SYSTEM MONITOR")
        self._mon_vars: dict[str, tk.StringVar] = {
            "state": tk.StringVar(value="—"),
            "schedule": tk.StringVar(value="—"),
            "health": tk.StringVar(value="—"),
            "ai": tk.StringVar(value="—"),
            "voice": tk.StringVar(value="—"),
            "battery": tk.StringVar(value="—"),
            "stats": tk.StringVar(value="—"),
        }
        grid = tk.Frame(mon, bg=BG_CARD)
        grid.pack(fill="x")
        for idx, (lbl, key) in enumerate((
            ("Action / State", "state"),
            ("Time Routine", "schedule"),
            ("System Health", "health"),
            ("AI Engine", "ai"),
            ("Voice & Mic", "voice"),
            ("Power", "battery"),
            ("Memory & Logs", "stats"),
        )):
            tk.Label(grid, text=lbl, fg=TEXT_MUTED, bg=BG_CARD, font=("Segoe UI", 8), width=14, anchor="w").grid(row=idx, column=0, sticky="w", pady=1)
            tk.Label(grid, textvariable=self._mon_vars[key], fg=TEXT_MAIN, bg=BG_CARD, font=("Segoe UI", 8, "bold"), anchor="w").grid(row=idx, column=1, sticky="w", pady=1)

        sys_row = tk.Frame(mon, bg=BG_CARD)
        sys_row.pack(fill="x", pady=(6, 0))
        for lbl, fn in (
            ("Health Check", self._run_health_check),
            ("Desktop", lambda: self.bridge.computer_shortcut("show_desktop")),
            ("Mute", lambda: self.bridge.volume_control("mute", 1)),
            ("⚡ Benchmark", self._run_pc_benchmark),
            ("👁 OCR", self._run_screen_ocr),
            ("Lock PC", self._confirm_lock_pc),
            ("Cancel Off", lambda: self.robot.show_bubble(self.bridge.cancel_shutdown())),
        ):
            tk.Button(
                sys_row, text=lbl, command=fn, bg=BG_INPUT, fg=CYAN_SOFT, activebackground=CYAN,
                activeforeground="#04101f", relief="flat", padx=4, pady=3, font=("Segoe UI", 7, "bold"), cursor="hand2"
            ).pack(side="left", expand=True, fill="x", padx=1)

        # --- 2. Pose & Autonomous Actions ---
        pose_box = self._section("POSE & AUTONOMOUS ACTIONS")
        btn_row = tk.Frame(pose_box, bg=BG_CARD)
        btn_row.pack(fill="x", pady=(0, 4))
        for label, mode in (("Auto Time", None), ("Walk", "walk"), ("Stand", "stand"), ("Think", "think"), ("Sit", "sit"), ("Sleep", "sleep")):
            tk.Button(
                btn_row, text=label, command=lambda m=mode: self.robot.set_manual_pose(m),
                bg=BG_INPUT, fg=TEXT_MAIN, activebackground=CYAN, activeforeground="#04101f",
                relief="flat", padx=6, pady=3, font=("Segoe UI", 8, "bold"), cursor="hand2"
            ).pack(side="left", expand=True, fill="x", padx=2)

        pos_row = tk.Frame(pose_box, bg=BG_CARD)
        pos_row.pack(fill="x")
        tk.Label(pos_row, text="Desktop Mode", fg=TEXT_MUTED, bg=BG_CARD, width=12, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        for lbl, pmode in (("Floating Free", "floating"), ("Dock Bottom-Right", "docked_right"), ("Dock Bottom-Left", "docked_left")):
            tk.Button(
                pos_row, text=lbl, command=lambda m=pmode: self.robot.apply_position_mode(m),
                bg=BG_INPUT, fg=CYAN_SOFT, relief="flat", padx=5, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
            ).pack(side="left", expand=True, fill="x", padx=2)

        # --- 3. Behavior & Capabilities ---
        toggles = self._section("BEHAVIOR & CAPABILITIES")
        chk_grid = tk.Frame(toggles, bg=BG_CARD)
        chk_grid.pack(fill="x")
        self._var_walk = tk.BooleanVar(value=bool(self.robot.walk_enabled))
        self._var_phys = tk.BooleanVar(value=bool(s.get("robot.physical_app_search", True)))
        self._var_top = tk.BooleanVar(value=bool(self.robot.always_on_top))
        self._var_start = tk.BooleanVar(value=self.bridge.is_autostart_enabled())
        self._var_cont = tk.BooleanVar(value=bool(self.robot.continuous_voice))
        self._var_lclick = tk.BooleanVar(value=bool(self.robot.left_click_settings))
        self._var_apps = tk.BooleanVar(value=bool(s.get("computer.allow_app_launch", True)))
        self._var_vision = tk.BooleanVar(value=bool(s.get("computer.allow_screen_vision", True)))

        for idx, (txt, var, cmd) in enumerate((
            ("Autonomous Walking", self._var_walk, self._toggle_walk),
            ("Search-Bar App Launch", self._var_phys, lambda: self.db.set_setting("robot.physical_app_search", bool(self._var_phys.get()))),
            ("Always On Top", self._var_top, self._toggle_topmost),
            ("Start with Windows", self._var_start, self._toggle_autostart),
            ("Continuous Listening", self._var_cont, self._toggle_continuous),
            ("Left-Click = Settings", self._var_lclick, self._toggle_lclick),
            ("Allow App Launching", self._var_apps, lambda: self.db.set_setting("computer.allow_app_launch", bool(self._var_apps.get()))),
            ("Allow Screen Vision", self._var_vision, lambda: self.db.set_setting("computer.allow_screen_vision", bool(self._var_vision.get()))),
        )):
            tk.Checkbutton(
                chk_grid, text=txt, variable=var, command=cmd, bg=BG_CARD, fg=TEXT_MAIN,
                selectcolor=BG_INPUT, activebackground=BG_CARD, activeforeground=CYAN,
                font=("Segoe UI", 8), anchor="w", cursor="hand2"
            ).grid(row=idx // 2, column=idx % 2, sticky="w", padx=(0, 10), pady=1)

        # --- 4. Avatar & Appearance Customizer (RYNA + ALL RAINA ROBOTS) ---
        col_box = self._section("AVATAR & APPEARANCE CUSTOMIZER (RYNA + ALL RAINA ROBOTS)")

        self._fmt_thumbs: list[Any] = []
        from PIL import Image as _PILImage, ImageTk as _ImageTk
        from apps.desktop_companion.chassis_renderer import render_pose_set as _rps

        HERO_FORMATS = (
            ("1. Original RYNA", "ryna_classic"),
            ("2. RAINA Hover-Pod", "astra_hover_pod"),
            ("3. RAINA Bipedal", "aero_bipedal"),
            ("4. RAINA Analyst", "cyber_analyst"),
        )
        VECTOR_FORMATS = (
            ("Vector Hover-Pod", "vector_hover_pod"),
            ("Vector Bipedal", "vector_bipedal"),
            ("Vector Analyst", "vector_analyst"),
        )

        tk.Label(col_box, text="3D Signature Robots (Click any robot to switch immediately):", fg=TEXT_MUTED, bg=BG_CARD, anchor="w", font=("Segoe UI", 7, "bold")).pack(fill="x", pady=(0, 3))
        hero_row = tk.Frame(col_box, bg=BG_CARD)
        hero_row.pack(fill="x", pady=(0, 4))
        cur_fmt_norm = {"photo_hover_pod": "astra_hover_pod", "photo_bipedal": "aero_bipedal", "photo_analyst": "cyber_analyst"}.get(self.robot.robot_format, self.robot.robot_format)

        for label, fid in HERO_FORMATS:
            active = cur_fmt_norm == fid
            thumb = None
            try:
                im = _rps(
                    fid, 86, self.robot.assets_dir, self.robot.shell_color, self.robot.trim_color,
                    self.robot.eyes_color, self.robot.core_color, self.robot.hud_color,
                    accent_color=self.robot.accent_color,
                )["stand"].convert("RGBA")
                stage = _PILImage.new("RGBA", (66, 66), (12, 24, 46, 255))
                im.thumbnail((60, 60), _PILImage.Resampling.LANCZOS)
                stage.alpha_composite(im, ((66 - im.width) // 2, (66 - im.height) // 2))
                thumb = _ImageTk.PhotoImage(stage)
                self._fmt_thumbs.append(thumb)
            except Exception:
                thumb = None
            tk.Button(
                hero_row, text=label, image=thumb, compound="top",
                command=lambda f=fid: self._set_format(f),
                bg=CYAN if active else BG_INPUT, fg="#04101f" if active else TEXT_MAIN,
                relief="flat", padx=4, pady=4, font=("Segoe UI", 7, "bold"), cursor="hand2"
            ).pack(side="left", expand=True, fill="x", padx=2)

        vec_row = tk.Frame(col_box, bg=BG_CARD)
        vec_row.pack(fill="x", pady=(0, 5))
        for label, fid in VECTOR_FORMATS:
            active = cur_fmt_norm == fid
            thumb = None
            try:
                im = _rps(
                    fid, 64, self.robot.assets_dir, self.robot.shell_color, self.robot.trim_color,
                    self.robot.eyes_color, self.robot.core_color, self.robot.hud_color,
                    accent_color=self.robot.accent_color,
                )["stand"].convert("RGBA")
                stage = _PILImage.new("RGBA", (40, 40), (12, 24, 46, 255))
                im.thumbnail((36, 36), _PILImage.Resampling.LANCZOS)
                stage.alpha_composite(im, ((40 - im.width) // 2, (40 - im.height) // 2))
                thumb = _ImageTk.PhotoImage(stage)
                self._fmt_thumbs.append(thumb)
            except Exception:
                thumb = None
            tk.Button(
                vec_row, text=label, image=thumb, compound="left",
                command=lambda f=fid: self._set_format(f),
                bg=CYAN if active else BG_INPUT, fg="#04101f" if active else TEXT_MAIN,
                relief="flat", padx=5, pady=3, font=("Segoe UI", 7, "bold"), cursor="hand2"
            ).pack(side="left", expand=True, fill="x", padx=2)

        # RYNA 8 Color Themes (Original, Cyan, Blue, Green, Gold, Red, Violet, Pink)
        theme_row = tk.Frame(col_box, bg=BG_CARD)
        theme_row.pack(fill="x", pady=(0, 3))
        tk.Label(theme_row, text="Color Theme", fg=TEXT_MUTED, bg=BG_CARD, width=12, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        btn_bar = tk.Frame(theme_row, bg=BG_CARD)
        btn_bar.pack(side="left", fill="x", expand=True)
        self._theme_buttons: dict[str, tk.Button] = {}
        cur_accent = self.robot.accent_color.lower()
        for name, col, hue in RYNA_THEMES:
            is_act = col.lower() == cur_accent or (col == "original" and cur_accent in ("original", "default"))
            btn_fg = "#04101f" if is_act else (TEXT_MAIN if col == "original" else col)
            btn_bg = "#94a3b8" if (is_act and col == "original") else (col if is_act else BG_INPUT)
            tb = tk.Button(
                btn_bar, text=name, command=lambda h=hue, c=col: self._apply_ryna_theme(h, c),
                bg=btn_bg, fg=btn_fg, relief="solid" if is_act else "flat", bd=1 if is_act else 0,
                padx=2, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
            )
            tb.pack(side="left", expand=True, fill="x", padx=1)
            self._theme_buttons[col.lower()] = tb

        # Chassis Hue Slider (0° .. 359°)
        hue_row = tk.Frame(col_box, bg=BG_CARD)
        hue_row.pack(fill="x", pady=1)
        tk.Label(hue_row, text="Chassis Hue", fg=TEXT_MUTED, bg=BG_CARD, width=12, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        self._hue_lbl = tk.Label(hue_row, text=f"{self.robot.chassis_hue_shift}°", fg=CYAN_SOFT, bg=BG_CARD, width=6, anchor="e", font=("Segoe UI", 8, "bold"))
        self._hue_lbl.pack(side="right")
        self._hue_scale = tk.Scale(
            hue_row, from_=0, to=359, orient="horizontal", showvalue=False, bg=BG_CARD, troughcolor=BG_INPUT,
            highlightthickness=0, activebackground=CYAN, command=self._on_hue_change
        )
        self._hue_scale.set(self.robot.chassis_hue_shift)
        self._hue_scale.pack(side="left", fill="x", expand=True, padx=4)

        # 4 Custom Color Wheel Pickers (16.7M HEX Colors)
        pick_row = tk.Frame(col_box, bg=BG_CARD)
        pick_row.pack(fill="x", pady=(3, 3))
        self._swatch_btns: dict[str, tk.Button] = {}
        for zone_key, title_txt, cur_hex in (
            ("shell", "🎨 Shell", self.robot.shell_color),
            ("trim", "🎨 Trim", self.robot.trim_color),
            ("eyes", "🎨 Eye Glow", self.robot.eyes_color),
            ("core", "🎨 Core Aura", self.robot.core_color),
        ):
            b = tk.Button(
                pick_row, text=f"{title_txt} {cur_hex}", command=lambda zk=zone_key: self._pick_custom_color(zk),
                bg=BG_INPUT, fg=TEXT_MAIN, relief="flat", padx=4, pady=3, font=("Segoe UI", 7, "bold"), cursor="hand2"
            )
            b.pack(side="left", expand=True, fill="x", padx=2)
            self._swatch_btns[zone_key] = b

        # Accessory + Material + Open Avatar Folder / Reload Sprites
        acc_row = tk.Frame(col_box, bg=BG_CARD)
        acc_row.pack(fill="x", pady=(2, 2))
        tk.Label(acc_row, text="Accessory", fg=TEXT_MUTED, bg=BG_CARD, width=10, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        self._acc_var = tk.StringVar(value=self.robot.accessory)
        acc_cb = ttk.Combobox(
            acc_row, textvariable=self._acc_var,
            values=["none", "cyber_headphones", "holo_halo", "twin_antennae", "visor_crest"],
            state="readonly", width=15, style="Raina.TCombobox", font=("Segoe UI", 8)
        )
        acc_cb.pack(side="left", padx=(0, 8))
        acc_cb.bind("<<ComboboxSelected>>", lambda _e: self.robot.update_appearance(accessory=self._acc_var.get()))

        tk.Button(
            acc_row, text="📁 Open Avatar Folder", command=self._open_avatar_folder,
            bg=BG_INPUT, fg=CYAN_SOFT, relief="flat", padx=6, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
        ).pack(side="left", padx=(0, 4))
        tk.Button(
            acc_row, text="🔄 Reload Sprites", command=self._reload_avatar_sprites,
            bg=BG_INPUT, fg=GREEN, relief="flat", padx=6, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
        ).pack(side="left")

        # Profile Manager (.rainapkg)
        prof_row = tk.Frame(col_box, bg=BG_CARD)
        prof_row.pack(fill="x", pady=(3, 1))
        tk.Label(prof_row, text="Profile", fg=TEXT_MUTED, bg=BG_CARD, width=8, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        profs = self.db.list_profiles()
        self._prof_var = tk.StringVar(value=str(s.get("profile.active", profs[0])))
        pr_cb = ttk.Combobox(prof_row, textvariable=self._prof_var, values=profs, state="readonly", width=12, style="Raina.TCombobox", font=("Segoe UI", 8))
        pr_cb.pack(side="left", padx=(0, 4))
        pr_cb.bind("<<ComboboxSelected>>", self._on_switch_profile)
        for lbl, fn in (("Save As", self._save_profile_as), ("Export", self._export_pkg), ("Import", self._import_pkg), ("Reset", self._reset_defaults)):
            tk.Button(
                prof_row, text=lbl, command=fn, bg=BG_INPUT, fg=TEXT_MAIN, relief="flat",
                padx=5, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
            ).pack(side="left", padx=1)

        # --- 5. Robot Size, Voice & Local Model ---
        vbox = self._section("ROBOT SIZE, VOICE & LOCAL MODEL")

        sz_row = tk.Frame(vbox, bg=BG_CARD)
        sz_row.pack(fill="x", pady=1)
        tk.Label(sz_row, text="Robot Size", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        self._size_lbl = tk.Label(sz_row, text=f"{self.robot.robot_size}px", fg=CYAN_SOFT, bg=BG_CARD, width=6, anchor="e", font=("Segoe UI", 8, "bold"))
        self._size_lbl.pack(side="right")
        sz_scale = tk.Scale(
            sz_row, from_=125, to=260, orient="horizontal", showvalue=False, bg=BG_CARD, troughcolor=BG_INPUT,
            highlightthickness=0, activebackground=CYAN, command=self._on_size_change
        )
        sz_scale.set(self.robot.robot_size)
        sz_scale.pack(side="left", fill="x", expand=True, padx=4)

        vr1 = tk.Frame(vbox, bg=BG_CARD)
        vr1.pack(fill="x", pady=2)
        tk.Label(vr1, text="Voice (SAPI/Piper)", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        voices = self.voice.list_available_voices()
        cur_v = str(s.get("voice.selected_voice", voices[0]))
        if cur_v not in voices:
            voices.insert(0, cur_v)
        self._voice_var = tk.StringVar(value=cur_v)
        v_cb = ttk.Combobox(vr1, textvariable=self._voice_var, values=voices, state="readonly", style="Raina.TCombobox", font=("Segoe UI", 8))
        v_cb.pack(side="left", fill="x", expand=True, padx=(0, 5))
        v_cb.bind("<<ComboboxSelected>>", lambda _e: self.db.set_setting("voice.selected_voice", self._voice_var.get()))

        tk.Button(
            vr1, text="🔊 Preview Voice", command=self._preview_voice, bg=GREEN, fg="#04101f",
            relief="flat", padx=8, pady=2, font=("Segoe UI", 8, "bold"), cursor="hand2"
        ).pack(side="right")

        vr_pitch = tk.Frame(vbox, bg=BG_CARD)
        vr_pitch.pack(fill="x", pady=1)
        cur_pitch = int(s.get("voice.pitch", 0))
        tk.Label(vr_pitch, text="Voice Pitch", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        self._pitch_lbl = tk.Label(vr_pitch, text=f"{cur_pitch:+d} st", fg=CYAN_SOFT, bg=BG_CARD, width=6, anchor="e", font=("Segoe UI", 8, "bold"))
        self._pitch_lbl.pack(side="right")
        self._pitch_scale = tk.Scale(
            vr_pitch, from_=-10, to=10, orient="horizontal", showvalue=False, bg=BG_CARD, troughcolor=BG_INPUT,
            highlightthickness=0, activebackground=CYAN, command=self._on_pitch_change
        )
        self._pitch_scale.set(cur_pitch)
        self._pitch_scale.pack(side="left", fill="x", expand=True, padx=4)

        vr_spd = tk.Frame(vbox, bg=BG_CARD)
        vr_spd.pack(fill="x", pady=1)
        cur_spd = float(s.get("voice.speech_speed", 1.0))
        tk.Label(vr_spd, text="Speech Speed", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        self._spd_lbl = tk.Label(vr_spd, text=f"{cur_spd:.1f}x", fg=CYAN_SOFT, bg=BG_CARD, width=6, anchor="e", font=("Segoe UI", 8, "bold"))
        self._spd_lbl.pack(side="right")
        self._spd_scale = tk.Scale(
            vr_spd, from_=6, to=18, orient="horizontal", showvalue=False, bg=BG_CARD, troughcolor=BG_INPUT,
            highlightthickness=0, activebackground=CYAN, command=self._on_speed_change
        )
        self._spd_scale.set(int(round(cur_spd * 10)))
        self._spd_scale.pack(side="left", fill="x", expand=True, padx=4)

        vr_vol = tk.Frame(vbox, bg=BG_CARD)
        vr_vol.pack(fill="x", pady=1)
        cur_vol = int(s.get("voice.volume", 95))
        tk.Label(vr_vol, text="Voice Volume", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        self._vol_lbl = tk.Label(vr_vol, text=f"{cur_vol}%", fg=CYAN_SOFT, bg=BG_CARD, width=6, anchor="e", font=("Segoe UI", 8, "bold"))
        self._vol_lbl.pack(side="right")
        self._vol_scale = tk.Scale(
            vr_vol, from_=0, to=100, orient="horizontal", showvalue=False, bg=BG_CARD, troughcolor=BG_INPUT,
            highlightthickness=0, activebackground=CYAN, command=self._on_vol_change
        )
        self._vol_scale.set(cur_vol)
        self._vol_scale.pack(side="left", fill="x", expand=True, padx=4)

        vr_pers = tk.Frame(vbox, bg=BG_CARD)
        vr_pers.pack(fill="x", pady=(3, 2))
        tk.Label(vr_pers, text="Personality Tone", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        tones = list(PERSONALITY_PROSODY.keys())
        self._pers_var = tk.StringVar(value=str(s.get("voice.personality", "Calm")))
        p_cb = ttk.Combobox(vr_pers, textvariable=self._pers_var, values=tones, state="readonly", width=13, style="Raina.TCombobox", font=("Segoe UI", 8))
        p_cb.pack(side="left", padx=(0, 8))
        p_cb.bind("<<ComboboxSelected>>", lambda _e: self.db.set_setting("voice.personality", self._pers_var.get()))

        tk.Label(vr_pers, text="Wake Word:", fg=TEXT_MUTED, bg=BG_CARD, font=("Segoe UI", 8)).pack(side="left", padx=(0, 4))
        self._wake_entry = tk.Entry(vr_pers, bg=BG_INPUT, fg=TEXT_MAIN, insertbackground=CYAN, relief="flat", font=("Segoe UI", 8))
        self._wake_entry.pack(side="left", fill="x", expand=True, ipady=2)
        self._wake_entry.insert(0, str(s.get("voice.wake_word", "Hey RAINA")))
        self._wake_entry.bind("<FocusOut>", lambda _e: self.db.set_setting("voice.wake_word", self._wake_entry.get().strip() or "Hey RAINA"))

        m_row = tk.Frame(vbox, bg=BG_CARD)
        m_row.pack(fill="x", pady=2)
        tk.Label(m_row, text="Local GGUF Model", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        ggufs = [p.name for p in self.bridge.list_local_gguf_models()] or ["qwen2.5-0.5b-instruct-q4_k_m.gguf"]
        cur_m = str(s.get("ai.local_gguf", "auto"))
        if cur_m == "auto" and ggufs:
            cur_m = ggufs[0]
        self._model_var = tk.StringVar(value=cur_m)
        m_cb = ttk.Combobox(m_row, textvariable=self._model_var, values=ggufs, state="readonly", style="Raina.TCombobox", font=("Segoe UI", 8))
        m_cb.pack(side="left", fill="x", expand=True)
        m_cb.bind("<<ComboboxSelected>>", lambda _e: self.db.set_setting("ai.local_gguf", self._model_var.get()))

        eff_row = tk.Frame(vbox, bg=BG_CARD)
        eff_row.pack(fill="x", pady=(3, 1))
        tk.Label(eff_row, text="Reasoning Effort", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        cur_eff = str(s.get("ai.effort_level", "balanced")).lower()
        self._eff_btns: dict[str, tk.Button] = {}
        for eff_key, eff_lbl in (("faster", "⚡ Faster"), ("balanced", "⚖ Balanced"), ("genius", "🧠 Deep Genius")):
            eb = tk.Button(
                eff_row, text=eff_lbl, command=lambda ek=eff_key: self._set_effort(ek),
                bg=CYAN if cur_eff == eff_key else BG_INPUT, fg="#04101f" if cur_eff == eff_key else TEXT_MAIN,
                relief="flat", padx=6, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
            )
            eb.pack(side="left", expand=True, fill="x", padx=2)
            self._eff_btns[eff_key] = eb

        # --- 6. Windows Device Access, Offline RAG & Mobile Companion ---
        dev_box = self._section("WINDOWS DEVICE ACCESS, OFFLINE RAG & MOBILE COMPANION")
        dev_hdr = tk.Frame(dev_box, bg=BG_CARD)
        dev_hdr.pack(fill="x", pady=(0, 3))
        tk.Label(dev_hdr, text="● FULL OS ACCESS ACTIVE", fg=GREEN, bg=BG_CARD, font=("Segoe UI", 8, "bold")).pack(side="left")

        badge_row = tk.Frame(dev_box, bg=BG_CARD)
        badge_row.pack(fill="x", pady=(0, 4))
        for cap_lbl in ("PowerShell", "Mouse & Keys", "Filesystem", "App Launch", "Offline OCR"):
            tk.Label(badge_row, text=f"✓ {cap_lbl}", fg=CYAN_SOFT, bg=BG_INPUT, padx=5, pady=1, font=("Segoe UI", 7, "bold")).pack(side="left", padx=2)

        dev_act = tk.Frame(dev_box, bg=BG_CARD)
        dev_act.pack(fill="x", pady=(0, 4))
        tk.Button(
            dev_act, text="⚡ Test OS Access", command=self._test_os_access,
            bg=BG_INPUT, fg=CYAN, relief="flat", padx=6, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
        ).pack(side="left", padx=(0, 4))
        tk.Button(
            dev_act, text="📚 Index Docs (RAG)", command=self._index_docs_folder,
            bg=BG_INPUT, fg=CYAN_SOFT, relief="flat", padx=6, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
        ).pack(side="left", padx=(0, 4))
        tk.Button(
            dev_act, text="📁 Find File", command=self._smart_find_files,
            bg=BG_INPUT, fg=CYAN_SOFT, relief="flat", padx=6, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
        ).pack(side="left")

        self._dev_test_result = tk.Label(dev_box, text="Local llama.cpp & RAINA have complete Windows device control.", fg=TEXT_MUTED, bg=BG_CARD, anchor="w", font=("Segoe UI", 7))
        self._dev_test_result.pack(fill="x", pady=(0, 3))

        phone_row = tk.Frame(dev_box, bg=BG_CARD)
        phone_row.pack(fill="x")
        phone_url = self.robot.mobile_server.url()
        tk.Label(phone_row, text=f"📱 Phone / APK URL: {phone_url}", fg=CYAN_SOFT, bg=BG_CARD, font=("Segoe UI", 7, "bold"), anchor="w").pack(side="left")
        tk.Button(
            phone_row, text="📋 Copy Phone Link", command=lambda u=phone_url: self._copy_phone_url(u),
            bg=BG_INPUT, fg=GREEN, relief="flat", padx=6, pady=1, font=("Segoe UI", 7, "bold"), cursor="hand2"
        ).pack(side="right")

        # --- 7. Recent Activity Log ---
        log_box = self._section("RECENT ACTIVITY LOG")
        self._activity_text = tk.Text(
            log_box, height=5, bg=BG_INPUT, fg=TEXT_MAIN, relief="flat", wrap="word",
            font=("Consolas", 8), state="disabled", padx=6, pady=4
        )
        self._activity_text.pack(fill="both", expand=True)

        # --- Footer ---
        foot = tk.Frame(self.container, bg=BG_ROOT)
        foot.pack(fill="x", pady=(2, 4))
        for text, bg_c, fg_c, cmd in (
            ("Stop / Interrupt", "#3b1d28", RED, self.robot.interrupt_now),
            ("Hide to Tray", BG_CARD, TEXT_MAIN, self._hide_all),
            ("Exit RAINA", "#3b1d28", RED, self.robot.quit_app),
            ("Close", BG_INPUT, CYAN, self.close),
        ):
            tk.Button(
                foot, text=text, command=cmd, bg=bg_c, fg=fg_c, activebackground=CYAN,
                activeforeground="#04101f", relief="flat", padx=8, pady=5, font=("Segoe UI", 8, "bold"), cursor="hand2"
            ).pack(side="left", expand=True, fill="x", padx=2)

    # --- Callbacks ---
    def _send_typed_prompt(self) -> None:
        txt = self._ask_entry.get().strip()
        if txt:
            self.robot.handle_user_instruction(txt)

    def _set_format(self, fmt: str) -> None:
        self.robot.update_appearance(robot_format=fmt)
        self.close()
        self.robot.open_settings_panel()

    def _apply_ryna_theme(self, hue: int, col: str) -> None:
        self.robot.reload_avatar(hue_shift=hue, accent_color=col, save=True)
        self._hue_scale.set(hue)
        self._hue_lbl.config(text=f"{hue}°")
        self._live_pill.config(fg=self.robot._ui_accent_hex())
        self._update_swatch_labels()
        for btn_col, btn in self._theme_buttons.items():
            if btn_col == col.lower():
                b_bg = "#94a3b8" if col == "original" else col
                btn.config(bg=b_bg, fg="#04101f", relief="solid", bd=1)
            else:
                b_fg = TEXT_MAIN if btn_col == "original" else btn_col
                btn.config(bg=BG_INPUT, fg=b_fg, relief="flat", bd=0)

    def _on_hue_change(self, val: str) -> None:
        hue = int(float(val)) % 360
        self._hue_lbl.config(text=f"{hue}°")
        if abs(hue - self.robot.chassis_hue_shift) >= 3:
            rgb_f = colorsys.hsv_to_rgb(hue / 360.0, 0.95, 1.0)
            hex_col = "#{:02X}{:02X}{:02X}".format(int(rgb_f[0] * 255), int(rgb_f[1] * 255), int(rgb_f[2] * 255))
            self.robot.reload_avatar(hue_shift=hue, accent_color=hex_col, save=True)
            self._live_pill.config(fg=hex_col)
            self._update_swatch_labels()

    def _pick_custom_color(self, zone: str) -> None:
        initial = {
            "shell": self.robot.shell_color,
            "trim": self.robot.trim_color,
            "eyes": self.robot.eyes_color,
            "core": self.robot.core_color,
        }[zone]
        _rgb, hex_col = colorchooser.askcolor(color=initial, title=f"Pick Custom RAINA {zone.title()} Color", parent=self.win)
        if hex_col:
            self.robot.update_appearance(**{zone: hex_col.upper()})
            self._update_swatch_labels()
            self._live_pill.config(fg=self.robot._ui_accent_hex())

    def _update_swatch_labels(self) -> None:
        mapping = {
            "shell": ("🎨 Shell", self.robot.shell_color),
            "trim": ("🎨 Trim", self.robot.trim_color),
            "eyes": ("🎨 Eye Glow", self.robot.eyes_color),
            "core": ("🎨 Core Aura", self.robot.core_color),
        }
        for zk, (lbl, hx) in mapping.items():
            if zk in self._swatch_btns:
                self._swatch_btns[zk].config(text=f"{lbl} {hx}")

    def _open_avatar_folder(self) -> None:
        try:
            os.startfile(str(self.robot.assets_dir))  # type: ignore[attr-defined]
        except Exception as exc:
            self.robot.show_bubble(f"Cannot open folder: {exc}", duration=5.0)

    def _reload_avatar_sprites(self) -> None:
        self.robot.reload_avatar(force_disk_reload=True)
        self.robot.show_bubble("Reloaded custom avatar sprites!", duration=4.0)

    def _on_size_change(self, val: str) -> None:
        px = int(float(val))
        self._size_lbl.config(text=f"{px}px")
        if abs(px - self.robot.robot_size) >= 6:
            self.robot.resize_robot(px)

    def _on_pitch_change(self, val: str) -> None:
        p = int(float(val))
        self._pitch_lbl.config(text=f"{p:+d} st")
        self.db.set_setting("voice.pitch", p)

    def _on_speed_change(self, val: str) -> None:
        spd = round(int(float(val)) / 10.0, 1)
        self._spd_lbl.config(text=f"{spd:.1f}x")
        self.db.set_setting("voice.speech_speed", spd)

    def _on_vol_change(self, val: str) -> None:
        vol = int(float(val))
        self._vol_lbl.config(text=f"{vol}%")
        self.db.set_setting("voice.volume", vol)

    def _preview_voice(self) -> None:
        self.voice.speak_preview(
            voice=self._voice_var.get(),
            pitch=int(self._pitch_scale.get()),
            speed=round(int(self._spd_scale.get()) / 10.0, 1),
            volume=int(self._vol_scale.get()),
            personality=self._pers_var.get(),
        )

    def _toggle_walk(self) -> None:
        v = bool(self._var_walk.get())
        self.robot.walk_enabled = v
        if not v and self.robot.current_action == "walk":
            self.robot.current_action = "stand"
        self.db.set_setting("robot.walk_enabled", v)

    def _toggle_topmost(self) -> None:
        v = bool(self._var_top.get())
        self.robot.always_on_top = v
        self.robot.root.attributes("-topmost", v)
        self.db.set_setting("robot.always_on_top", v)

    def _toggle_autostart(self) -> None:
        v = bool(self._var_start.get())
        try:
            self.bridge.set_autostart(v)
            self.db.set_setting("robot.startup_enabled", v)
            self.robot.show_bubble("RAINA will start automatically with Windows." if v else "Removed RAINA from Windows Startup.", duration=4.5)
        except Exception as exc:
            self._var_start.set(not v)
            self.robot.show_bubble(f"Autostart notice: {exc}", duration=5.0)

    def _toggle_continuous(self) -> None:
        v = bool(self._var_cont.get())
        self.robot.continuous_voice = v
        self.db.set_setting("voice.mode", "continuous" if v else "push_to_talk")

    def _toggle_lclick(self) -> None:
        v = bool(self._var_lclick.get())
        self.robot.left_click_settings = v
        self.db.set_setting("robot.left_click_settings", v)

    def _test_os_access(self) -> None:
        try:
            res = self.bridge.computer.execute_command("Write-Output 'Device Access OK'")
            if res.get("success"):
                self._dev_test_result.config(text="✓ Verified: PowerShell, Mouse/Keys & Windows OS access active!", fg=GREEN)
            else:
                self._dev_test_result.config(text=f"Error: {res.get('stderr')}", fg=RED)
        except Exception as exc:
            self._dev_test_result.config(text=f"Failed: {exc}", fg=RED)

    def _copy_phone_url(self, url: str) -> None:
        try:
            self.win.clipboard_clear()
            self.win.clipboard_append(url)
            self._dev_test_result.config(text=f"✓ Copied {url} — open on your phone or enter IP in RAINA APK!", fg=GREEN)
        except Exception as exc:
            self._dev_test_result.config(text=f"Copy failed: {exc}", fg=RED)

    def _run_health_check(self) -> None:
        summary = self.bridge.computer.system_info_summary()
        doc = self.bridge.computer.diagnose_issues()
        msg = f"{summary} {doc}"
        self.db.record_activity("system", "health_check", summary[:120], "ok")
        self.robot.show_bubble(msg, duration=12.0)
        self.voice.enqueue_sentence(summary)
        self._refresh_live(schedule_next=False)

    def _run_pc_benchmark(self) -> None:
        self.robot.show_bubble("Scanning PC & running offline llama.cpp speed benchmark…", duration=15.0)

        def _bg() -> None:
            res = self.bridge.run_pc_benchmark()
            self.robot.root.after(0, lambda: (self.robot.show_bubble(res, duration=12.0), self.voice.enqueue_sentence(res)))

        threading.Thread(target=_bg, daemon=True).start()

    def _run_screen_ocr(self) -> None:
        self.robot.show_bubble("Reading screen via offline Windows OCR…", duration=10.0)

        def _bg() -> None:
            res = self.bridge.read_screen_offline_ocr()
            self.robot.root.after(0, lambda: self.robot.show_bubble(res, duration=12.0))

        threading.Thread(target=_bg, daemon=True).start()

    def _confirm_lock_pc(self) -> None:
        if messagebox.askyesno("Confirm Lock Screen", "Lock your Windows workstation now?", parent=self.win):
            self.bridge.computer_shortcut("lock_screen")

    def _set_effort(self, eff_key: str) -> None:
        self.db.set_setting("ai.effort_level", eff_key)
        self.db.set_setting("ai.max_tokens", {"faster": 90, "balanced": 180, "genius": 340}.get(eff_key, 180))
        for k, btn in self._eff_btns.items():
            btn.config(bg=CYAN if k == eff_key else BG_INPUT, fg="#04101f" if k == eff_key else TEXT_MAIN)
        self.robot.show_bubble(f"Reasoning effort set to {eff_key.title()}.", duration=4.0)

    def _index_docs_folder(self) -> None:
        folder = filedialog.askdirectory(parent=self.win, title="Select Local Folder for Offline RAG Knowledge", initialdir=str(self.robot.project_root))
        if folder:
            count = self.bridge.index_local_folder_rag(Path(folder))
            self.robot.show_bubble(f"Indexed {count} offline document chunks from '{Path(folder).name}'.", duration=8.0)

    def _smart_find_files(self) -> None:
        kw = simpledialog.askstring("Smart Local File Search", "Filename keyword to search in user folders:", parent=self.win)
        if kw and kw.strip():
            hits = self.bridge.computer.find_user_files(kw.strip())
            msg = f"Found {len(hits)} match(es): " + (", ".join(p.name for p in hits[:5]) if hits else "none.")
            self.robot.show_bubble(msg, duration=9.0)

    def _hide_all(self) -> None:
        self.close()
        self.robot.hide_to_tray()

    def _on_switch_profile(self, _e: Any = None) -> None:
        name = self._prof_var.get()
        if self.db.load_profile(name):
            self.db.set_setting("profile.active", name)
            self.robot.reload_from_db()
            self.robot.show_bubble(f"Loaded profile '{name}'.", duration=4.0)

    def _save_profile_as(self) -> None:
        name = simpledialog.askstring("Save RAINA Profile", "Enter profile name:", initialvalue=self._prof_var.get(), parent=self.win)
        if name and name.strip():
            clean = name.strip()
            self.db.set_setting("profile.active", clean)
            self.db.save_profile(clean)
            self.robot.show_bubble(f"Saved profile '{clean}'.", duration=4.0)

    def _export_pkg(self) -> None:
        out_dir = self.robot.project_root / "customisation" / "robot_profiles"
        out_dir.mkdir(parents=True, exist_ok=True)
        fp = filedialog.asksaveasfilename(
            parent=self.win, title="Export Signed RAINA Profile (.rainapkg)",
            initialdir=str(out_dir), initialfile=f"{self._prof_var.get()}.rainapkg",
            defaultextension=".rainapkg", filetypes=[("RAINA Profile Package", "*.rainapkg")],
        )
        if fp:
            sha = self.db.export_rainapkg_file(Path(fp), self._prof_var.get())
            self.robot.show_bubble(f"Exported .rainapkg (SHA256: {sha[:12]}…)", duration=5.0)

    def _import_pkg(self) -> None:
        in_dir = self.robot.project_root / "customisation" / "robot_profiles"
        fp = filedialog.askopenfilename(
            parent=self.win, title="Import RAINA Profile (.rainapkg)",
            initialdir=str(in_dir if in_dir.is_dir() else self.robot.project_root),
            filetypes=[("RAINA Profile Package", "*.rainapkg")],
        )
        if fp:
            try:
                prof_name = self.db.import_rainapkg_file(Path(fp))
                self.robot.reload_from_db()
                self.robot.show_bubble(f"Verified & imported profile '{prof_name}'!", duration=5.0)
                self.close()
                self.robot.open_settings_panel()
            except Exception as exc:
                self.robot.show_bubble(f"Import rejected: {exc}", duration=6.0)

    def _reset_defaults(self) -> None:
        self.db.reset_to_defaults()
        self.robot.reload_from_db()
        self.robot.show_bubble("Restored default robot & voice configuration.", duration=4.5)
        self.close()
        self.robot.open_settings_panel()

    def _refresh_live(self, schedule_next: bool = True) -> None:
        if self._closed or not self.win.winfo_exists():
            return
        try:
            from apps.desktop_companion.robot_window import time_of_day_weights

            now_dt = datetime.now()
            period, _ = time_of_day_weights(now_dt.hour)
            st = self.voice.get_state().upper()
            act = self.robot.current_action.upper()
            mode_tag = "MANUAL" if self.robot.manual_pose else "AUTO"
            self._live_pill.config(text=f"● {st if st != 'IDLE' else act}")
            self._mon_vars["state"].set(f"{st}  |  Pose: {act} ({mode_tag}, {self.robot.robot_format})")
            self._mon_vars["schedule"].set(f"{period}  ({now_dt.strftime('%I:%M %p').lstrip('0')})")

            tel = self.bridge.sample_live_telemetry()
            cpu_part = f"CPU {tel['cpu_percent']:.0f}% | " if tel.get("cpu_percent") is not None else ""
            self._mon_vars["health"].set(
                f"{tel['health']} ({cpu_part}RAM {tel['ram_used_gb']}/{tel['ram_total_gb']}GB | Disk {tel['disk_free_gb']}GB free)"
            )
            gguf = self.bridge.active_gguf_path()
            self._mon_vars["ai"].set(f"Local llama.cpp · {gguf.name if gguf else 'none'}  |  Cloud: OFF (Zero-API)")

            stt_ok, _ = self.voice.recognizer.is_available()
            v_short = self._voice_var.get().replace("Microsoft ", "").replace(" Desktop", "")
            self._mon_vars["voice"].set(f"{v_short} (Pitch {int(self._pitch_scale.get()):+d}st) | Whisper STT: {'READY' if stt_ok else 'OFF'}")
            self._mon_vars["battery"].set(tel["battery"])

            st_db = self.db.stats()
            self._mon_vars["stats"].set(
                f"{st_db['memories']} memories · {st_db['notes']} notes/timers · {st_db['messages']} msgs · {st_db['activity_logs']} events"
            )

            logs = self.db.list_activity(limit=10)
            lines = [f"[{str(it.get('created_at', ''))[11:19]}] {str(it.get('category', 'sys')).upper()[:5]:5s} {it.get('summary', '')}" for it in logs]
            self._activity_text.config(state="normal")
            self._activity_text.delete("1.0", "end")
            self._activity_text.insert("1.0", "\n".join(lines) if lines else "No activity recorded yet.")
            self._activity_text.config(state="disabled")
        except Exception:
            pass

        if schedule_next and not self._closed:
            self._refresh_job = self.win.after(2000, self._refresh_live)

    def focus(self) -> None:
        if not self._closed and self.win.winfo_exists():
            self.win.deiconify()
            self.win.lift()
            self.win.focus_force()
            self._refresh_live(schedule_next=False)

    def close(self) -> None:
        self._closed = True
        if self._refresh_job:
            try:
                self.win.after_cancel(self._refresh_job)
            except Exception:
                pass
            self._refresh_job = None
        try:
            self.win.destroy()
        except Exception:
            pass

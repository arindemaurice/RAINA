"""Right-Click RAINA Settings, Voice, 8-Style Intelligence, Memory & Hardware Control Panel.

Author: Arinde Maurice
Opened when the user RIGHT-CLICKS RAINA (without activating the microphone).
Provides complete local control over all 14 required system & AI capabilities:
  1. Voice Selection + Live Preview
  2. Speech Speed, Pitch & Volume
  3. Conversational Response Styles (All 8 Modes + Auto-Select by Objective)
  4. Microphone Selection
  5. Speaker Selection
  6. Wake-Word & Continuous Conversation Configuration
  7. AI Engine Configuration (Context Size, GPU Layers, Reasoning Effort)
  8. Local Model Management (Auto-Discovered GGUF Models + Import GGUF + Reload Engine)
  9. Local Memory Management (View, Add, Clear Memories & Conversation History)
  10. Desktop Permissions (App Launch, File Mgmt, Terminal, Screen Vision, Input, Confirmations)
  11. Startup Settings (Start RAINA with Windows + Inspect Windows Startup Apps)
  12. Hardware Monitoring (Live CPU, RAM, Disk, Power, LAN IP)
  13. Appearance & Robot Customization (All 7 RAINA Robots, 8 Themes, Hue, 16.7M Colors, .rainapkg)
  14. System Diagnostics (Full Diagnostics, Benchmark, Offline Screen OCR, Activity Log)
"""

from __future__ import annotations

import colorsys
from datetime import datetime
import os
from pathlib import Path
import shutil
import threading
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk
from typing import TYPE_CHECKING, Any

from apps.desktop_companion.voice_engine import RESPONSE_STYLES, resolve_style_name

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

RAINA_COLOR_THEMES: list[tuple[str, str, int]] = [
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
        self.win.title("RAINA — Settings, Intelligence & System Control")
        self.win.configure(bg=BG_ROOT)
        self.win.attributes("-topmost", True)
        self.win.protocol("WM_DELETE_WINDOW", self.close)

        pw = 550
        ph = min(865, robot.sh - 64)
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
        tk.Label(hdr, text="RAINA SETTINGS & SYSTEM CONTROL", fg=TEXT_MAIN, bg=BG_ROOT, font=("Segoe UI", 11, "bold")).pack(side="left")
        self._live_pill = tk.Label(hdr, text="● IDLE", fg=self.robot._ui_accent_hex(), bg=BG_CARD, padx=8, pady=2, font=("Segoe UI", 8, "bold"))
        self._live_pill.pack(side="right")
        tk.Label(
            self.container,
            text="RAINA  ·  Say 'Hello RAINA' or Left-Click = Talk  ·  Right-Click = Settings  ·  100% Local Offline AI",
            fg=TEXT_MUTED, bg=BG_ROOT, anchor="w", font=("Segoe UI", 7),
        ).pack(fill="x", pady=(0, 7))

        # --- 0. Independent Multi-User Profile & Learned Communication Style ---
        u_card = self._section("ACTIVE USER PROFILE & ADAPTIVE COMMUNICATION")
        u_row = tk.Frame(u_card, bg=BG_CARD)
        u_row.pack(fill="x", pady=(0, 4))
        tk.Label(u_row, text="Active Person", fg=TEXT_MUTED, bg=BG_CARD, width=13, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        u_names = [u["display_name"] for u in self.db.list_user_profiles()] or ["Guest"]
        cur_u_name = self.db.get_user_profile().get("display_name", "Guest")
        if cur_u_name not in u_names:
            u_names.insert(0, cur_u_name)
        self._user_var = tk.StringVar(value=cur_u_name)
        self._user_cb = ttk.Combobox(u_row, textvariable=self._user_var, values=u_names, state="readonly", width=15, style="Raina.TCombobox", font=("Segoe UI", 8))
        self._user_cb.pack(side="left", padx=(0, 5))
        self._user_cb.bind("<<ComboboxSelected>>", self._on_switch_user_profile)

        for u_lbl, u_fn in (
            ("➕ New User", self._create_new_user_dialog),
            ("✏ Correct Info", self._correct_user_info_dialog),
            ("🗑 Remove", self._remove_user_dialog),
        ):
            tk.Button(
                u_row, text=u_lbl, command=u_fn, bg=BG_INPUT, fg=CYAN_SOFT,
                relief="flat", padx=5, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
            ).pack(side="left", padx=1)

        self._user_traits_var = tk.StringVar(value="")
        tk.Label(
            u_card, textvariable=self._user_traits_var, fg=TEXT_MUTED, bg=BG_CARD,
            wraplength=490, justify="left", anchor="w", font=("Segoe UI", 7)
        ).pack(fill="x")

        # --- Quick Text Prompt / Diagnostic Bar ---
        ask_card = self._section("ASK RAINA OR RUN LOCAL COMMAND")
        ask_row = tk.Frame(ask_card, bg=BG_CARD)
        ask_row.pack(fill="x")
        self._ask_entry = tk.Entry(ask_row, bg=BG_INPUT, fg=TEXT_MAIN, insertbackground=CYAN, relief="flat", font=("Segoe UI", 9))
        self._ask_entry.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 5))
        self._ask_entry.insert(0, "Explain how binary search works step by step")
        self._ask_entry.bind("<Return>", lambda _e: self._send_typed_prompt())

        tk.Button(
            ask_row, text="Send", command=self._send_typed_prompt, bg=CYAN, fg="#04101f",
            relief="flat", padx=9, pady=3, font=("Segoe UI", 8, "bold"), cursor="hand2"
        ).pack(side="left", padx=(0, 4))
        tk.Button(
            ask_row, text="🎤 Speak", command=self.robot.trigger_voice_interaction, bg=BG_INPUT, fg=GREEN,
            relief="flat", padx=8, pady=3, font=("Segoe UI", 8, "bold"), cursor="hand2"
        ).pack(side="left")

        # --- 1. Hardware Monitoring & System Diagnostics ---
        mon = self._section("HARDWARE MONITORING & SYSTEM DIAGNOSTICS")
        self._mon_vars: dict[str, tk.StringVar] = {
            "state": tk.StringVar(value="—"),
            "style": tk.StringVar(value="—"),
            "health": tk.StringVar(value="—"),
            "ai": tk.StringVar(value="—"),
            "voice": tk.StringVar(value="—"),
            "battery": tk.StringVar(value="—"),
            "stats": tk.StringVar(value="—"),
        }
        grid = tk.Frame(mon, bg=BG_CARD)
        grid.pack(fill="x")
        for idx, (lbl, key) in enumerate((
            ("Robot State", "state"),
            ("Active Style", "style"),
            ("CPU / RAM / Disk", "health"),
            ("Local AI Engine", "ai"),
            ("Voice & Audio", "voice"),
            ("Power & LAN", "battery"),
            ("Local Memory", "stats"),
        )):
            tk.Label(grid, text=lbl, fg=TEXT_MUTED, bg=BG_CARD, font=("Segoe UI", 8), width=14, anchor="w").grid(row=idx, column=0, sticky="w", pady=1)
            tk.Label(grid, textvariable=self._mon_vars[key], fg=TEXT_MAIN, bg=BG_CARD, font=("Segoe UI", 8, "bold"), anchor="w").grid(row=idx, column=1, sticky="w", pady=1)

        sys_row = tk.Frame(mon, bg=BG_CARD)
        sys_row.pack(fill="x", pady=(6, 0))
        for lbl, fn in (
            ("🩺 Diagnostics", self._run_health_check),
            ("⚡ Benchmark", self._run_pc_benchmark),
            ("👁 Screen OCR", self._run_screen_ocr),
            ("🚀 Startup Apps", self._inspect_startup_apps),
            ("Lock PC", self._confirm_lock_pc),
            ("Cancel Off", lambda: self.robot.show_bubble(self.bridge.cancel_shutdown())),
        ):
            tk.Button(
                sys_row, text=lbl, command=fn, bg=BG_INPUT, fg=CYAN_SOFT, activebackground=CYAN,
                activeforeground="#04101f", relief="flat", padx=4, pady=3, font=("Segoe UI", 7, "bold"), cursor="hand2"
            ).pack(side="left", expand=True, fill="x", padx=1)

        # --- 2. Voice, Response Styles, Microphone & Speaker Selection ---
        vbox = self._section("VOICE, 8 RESPONSE STYLES, MICROPHONE & SPEAKER")

        # Conversational Response Style (All 8 Modes + Auto-Select)
        sr_row = tk.Frame(vbox, bg=BG_CARD)
        sr_row.pack(fill="x", pady=(0, 3))
        tk.Label(sr_row, text="Response Style", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        style_names = list(RESPONSE_STYLES.keys())
        cur_style = resolve_style_name(str(s.get("response.style", "Natural Conversation")))
        self._style_var = tk.StringVar(value=cur_style)
        st_cb = ttk.Combobox(sr_row, textvariable=self._style_var, values=style_names, state="readonly", width=21, style="Raina.TCombobox", font=("Segoe UI", 8))
        st_cb.pack(side="left", padx=(0, 6))
        st_cb.bind("<<ComboboxSelected>>", self._on_style_selected)

        self._var_auto_style = tk.BooleanVar(value=bool(s.get("response.auto_style", True)))
        tk.Checkbutton(
            sr_row, text="Auto-Select by Objective", variable=self._var_auto_style,
            command=lambda: self.db.set_setting("response.auto_style", bool(self._var_auto_style.get())),
            bg=BG_CARD, fg=CYAN_SOFT, selectcolor=BG_INPUT, activebackground=BG_CARD, font=("Segoe UI", 7, "bold"), cursor="hand2"
        ).pack(side="left")

        # Voice selection + Preview
        vr1 = tk.Frame(vbox, bg=BG_CARD)
        vr1.pack(fill="x", pady=2)
        tk.Label(vr1, text="Voice Identity", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        voices = self.voice.list_available_voices()
        cur_v = str(s.get("voice.selected_voice", voices[0]))
        if cur_v not in voices:
            voices.insert(0, cur_v)
        self._voice_var = tk.StringVar(value=cur_v)
        v_cb = ttk.Combobox(vr1, textvariable=self._voice_var, values=voices, state="readonly", style="Raina.TCombobox", font=("Segoe UI", 8))
        v_cb.pack(side="left", fill="x", expand=True, padx=(0, 5))
        v_cb.bind("<<ComboboxSelected>>", lambda _e: self.db.set_setting("voice.selected_voice", self._voice_var.get()))

        tk.Button(
            vr1, text="🔊 Preview", command=self._preview_voice, bg=GREEN, fg="#04101f",
            relief="flat", padx=8, pady=2, font=("Segoe UI", 8, "bold"), cursor="hand2"
        ).pack(side="right")

        # Microphone Selection
        mic_row = tk.Frame(vbox, bg=BG_CARD)
        mic_row.pack(fill="x", pady=2)
        tk.Label(mic_row, text="Microphone", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        mics = self.voice.list_input_microphones()
        cur_mic = str(s.get("voice.mic_device", "default"))
        if cur_mic == "default":
            cur_mic = mics[0]
        elif cur_mic not in mics:
            mics.insert(0, cur_mic)
        self._mic_var = tk.StringVar(value=cur_mic)
        mic_cb = ttk.Combobox(mic_row, textvariable=self._mic_var, values=mics, state="readonly", style="Raina.TCombobox", font=("Segoe UI", 8))
        mic_cb.pack(side="left", fill="x", expand=True)
        mic_cb.bind("<<ComboboxSelected>>", lambda _e: self.db.set_setting("voice.mic_device", self._mic_var.get()))

        # Speaker Selection
        spk_row = tk.Frame(vbox, bg=BG_CARD)
        spk_row.pack(fill="x", pady=2)
        tk.Label(spk_row, text="Speaker Output", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        spks = self.voice.list_output_speakers()
        cur_spk = str(s.get("voice.speaker_device", "default"))
        if cur_spk == "default":
            cur_spk = spks[0]
        elif cur_spk not in spks:
            spks.insert(0, cur_spk)
        self._spk_var = tk.StringVar(value=cur_spk)
        spk_cb = ttk.Combobox(spk_row, textvariable=self._spk_var, values=spks, state="readonly", style="Raina.TCombobox", font=("Segoe UI", 8))
        spk_cb.pack(side="left", fill="x", expand=True)
        spk_cb.bind("<<ComboboxSelected>>", lambda _e: self.db.set_setting("voice.speaker_device", self._spk_var.get()))

        # Pitch, Speed & Volume Sliders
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

        # Wake-Word, Hands-Free Background Detection, Noise Suppression & Continuous Multi-Turn Session
        wk_row = tk.Frame(vbox, bg=BG_CARD)
        wk_row.pack(fill="x", pady=(3, 1))
        tk.Label(wk_row, text="Wake Phrase", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        self._wake_entry = tk.Entry(wk_row, bg=BG_INPUT, fg=TEXT_MAIN, insertbackground=CYAN, relief="flat", width=16, font=("Segoe UI", 8))
        self._wake_entry.pack(side="left", ipady=2, padx=(0, 8))
        self._wake_entry.insert(0, str(s.get("voice.wake_word", "Hello RAINA")))
        self._wake_entry.bind("<FocusOut>", lambda _e: self.db.set_setting("voice.wake_word", self._wake_entry.get().strip() or "Hello RAINA"))

        self._var_wake_en = tk.BooleanVar(value=bool(s.get("voice.wake_word_enabled", True)))
        tk.Checkbutton(
            wk_row, text="Always-On Local Wake Word", variable=self._var_wake_en,
            command=lambda: self.db.set_setting("voice.wake_word_enabled", bool(self._var_wake_en.get())),
            bg=BG_CARD, fg=GREEN, selectcolor=BG_INPUT, activebackground=BG_CARD, font=("Segoe UI", 8, "bold"), cursor="hand2"
        ).pack(side="left")

        wk_row2 = tk.Frame(vbox, bg=BG_CARD)
        wk_row2.pack(fill="x", pady=(1, 1))
        self._var_cont = tk.BooleanVar(value=bool(s.get("voice.continuous_session", True)))
        tk.Checkbutton(
            wk_row2, text="Continuous Follow-Up Conversation", variable=self._var_cont,
            command=self._toggle_continuous, bg=BG_CARD, fg=TEXT_MAIN, selectcolor=BG_INPUT,
            activebackground=BG_CARD, font=("Segoe UI", 8), cursor="hand2"
        ).pack(side="left", padx=(0, 10))

        self._var_ns = tk.BooleanVar(value=bool(s.get("voice.noise_suppression", True)))
        tk.Checkbutton(
            wk_row2, text="Noise & Echo Suppression", variable=self._var_ns,
            command=lambda: self.db.set_setting("voice.noise_suppression", bool(self._var_ns.get())),
            bg=BG_CARD, fg=CYAN_SOFT, selectcolor=BG_INPUT, activebackground=BG_CARD, font=("Segoe UI", 8), cursor="hand2"
        ).pack(side="left", padx=(0, 8))

        self._var_focus = tk.BooleanVar(value=bool(s.get("voice.focus_mode", True)))
        tk.Checkbutton(
            wk_row2, text="Noisy Room Focus", variable=self._var_focus,
            command=lambda: self.db.set_setting("voice.focus_mode", bool(self._var_focus.get())),
            bg=BG_CARD, fg=GREEN, selectcolor=BG_INPUT, activebackground=BG_CARD, font=("Segoe UI", 8), cursor="hand2"
        ).pack(side="left")

        stt_row = tk.Frame(vbox, bg=BG_CARD)
        stt_row.pack(fill="x", pady=(2, 1))
        tk.Label(stt_row, text="STT Model", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        self._stt_model_var = tk.StringVar(value=str(s.get("voice.stt_model", "auto")))
        stt_cb = ttk.Combobox(stt_row, textvariable=self._stt_model_var, values=["auto", "base.en", "tiny.en", "small.en"], state="readonly", width=10, style="Raina.TCombobox", font=("Segoe UI", 8))
        stt_cb.pack(side="left", padx=(0, 10))
        stt_cb.bind("<<ComboboxSelected>>", lambda _e: self.db.set_setting("voice.stt_model", self._stt_model_var.get()))

        tk.Label(stt_row, text="Wake Filter:", fg=TEXT_MUTED, bg=BG_CARD, font=("Segoe UI", 8)).pack(side="left", padx=(0, 4))
        self._wake_sens_var = tk.StringVar(value=str(s.get("voice.wake_sensitivity", "balanced")))
        ws_cb = ttk.Combobox(stt_row, textvariable=self._wake_sens_var, values=["strict", "balanced", "sensitive"], state="readonly", width=10, style="Raina.TCombobox", font=("Segoe UI", 8))
        ws_cb.pack(side="left")
        ws_cb.bind("<<ComboboxSelected>>", lambda _e: self.db.set_setting("voice.wake_sensitivity", self._wake_sens_var.get()))

        # --- 3. AI Engine Configuration & Local Model Management ---
        aibox = self._section("AI ENGINE CONFIGURATION & LOCAL MODEL MANAGEMENT")

        m_row = tk.Frame(aibox, bg=BG_CARD)
        m_row.pack(fill="x", pady=2)
        tk.Label(m_row, text="Local GGUF Model", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        model_labels = self.bridge.list_local_model_labels() or ["qwen2.5-0.5b-instruct-q4_k_m.gguf"]
        active_info = self.bridge.active_model_info()
        cur_m_lbl = f"{active_info['label']} ({active_info['size_gb']} GB)" if active_info else model_labels[0]
        if cur_m_lbl not in model_labels:
            model_labels.insert(0, cur_m_lbl)
        self._model_var = tk.StringVar(value=cur_m_lbl)
        m_cb = ttk.Combobox(m_row, textvariable=self._model_var, values=model_labels, state="readonly", style="Raina.TCombobox", font=("Segoe UI", 8))
        m_cb.pack(side="left", fill="x", expand=True, padx=(0, 4))
        m_cb.bind("<<ComboboxSelected>>", self._on_model_change)

        tk.Button(
            m_row, text="📂 Add GGUF", command=self._import_gguf_model,
            bg=BG_INPUT, fg=CYAN_SOFT, relief="flat", padx=6, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
        ).pack(side="right")

        ctx_row = tk.Frame(aibox, bg=BG_CARD)
        ctx_row.pack(fill="x", pady=2)
        tk.Label(ctx_row, text="Context Window", fg=TEXT_MUTED, bg=BG_CARD, width=14, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        self._ctx_var = tk.StringVar(value=str(s.get("ai.context_size", 4096)))
        ctx_cb = ttk.Combobox(ctx_row, textvariable=self._ctx_var, values=["2048", "4096", "8192"], state="readonly", width=8, style="Raina.TCombobox", font=("Segoe UI", 8))
        ctx_cb.pack(side="left", padx=(0, 10))
        ctx_cb.bind("<<ComboboxSelected>>", lambda _e: self.db.set_setting("ai.context_size", int(self._ctx_var.get())))

        tk.Label(ctx_row, text="GPU Layers:", fg=TEXT_MUTED, bg=BG_CARD, font=("Segoe UI", 8)).pack(side="left", padx=(0, 4))
        self._ngl_var = tk.StringVar(value=str(s.get("ai.gpu_layers", 0)))
        ngl_cb = ttk.Combobox(ctx_row, textvariable=self._ngl_var, values=["0", "16", "33", "99"], state="readonly", width=5, style="Raina.TCombobox", font=("Segoe UI", 8))
        ngl_cb.pack(side="left", padx=(0, 6))
        ngl_cb.bind("<<ComboboxSelected>>", lambda _e: self.db.set_setting("ai.gpu_layers", int(self._ngl_var.get())))

        tk.Button(
            ctx_row, text="🔄 Reload Engine", command=self._reload_llama_engine,
            bg=BG_INPUT, fg=GREEN, relief="flat", padx=6, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
        ).pack(side="right")

        eff_row = tk.Frame(aibox, bg=BG_CARD)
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

        # --- 4. Local Memory & Context Management ---
        mem_box = self._section("LOCAL MEMORY & CONVERSATION CONTEXT MANAGEMENT")
        self._mem_list = tk.Listbox(mem_box, height=3, bg=BG_INPUT, fg=TEXT_MAIN, selectbackground=CYAN, selectforeground="#04101f", relief="flat", font=("Segoe UI", 8))
        self._mem_list.pack(fill="x", pady=(0, 4))
        self._refresh_memory_list()

        mem_btns = tk.Frame(mem_box, bg=BG_CARD)
        mem_btns.pack(fill="x")
        for m_lbl, m_fn in (
            ("➕ Save Fact", self._add_memory_dialog),
            ("🗑 Delete Selected", self._delete_selected_memory),
            ("🧹 Clear Chat History", self._clear_chat_history),
            ("📚 Index Docs (RAG)", self._index_docs_folder),
        ):
            tk.Button(
                mem_btns, text=m_lbl, command=m_fn, bg=BG_INPUT, fg=CYAN_SOFT,
                relief="flat", padx=5, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
            ).pack(side="left", expand=True, fill="x", padx=1)

        # --- 5. Desktop Permissions, Startup & Behavior ---
        perm_box = self._section("DESKTOP PERMISSIONS, STARTUP & BEHAVIOR")
        chk_grid = tk.Frame(perm_box, bg=BG_CARD)
        chk_grid.pack(fill="x")
        self._var_walk = tk.BooleanVar(value=bool(self.robot.walk_enabled))
        self._var_top = tk.BooleanVar(value=bool(self.robot.always_on_top))
        self._var_start = tk.BooleanVar(value=self.bridge.is_autostart_enabled())
        self._var_apps = tk.BooleanVar(value=bool(s.get("computer.allow_app_launch", True)))
        self._var_files = tk.BooleanVar(value=bool(s.get("computer.allow_file_management", True)))
        self._var_term = tk.BooleanVar(value=bool(s.get("computer.allow_terminal_commands", True)))
        self._var_vision = tk.BooleanVar(value=bool(s.get("computer.allow_screen_vision", True)))
        self._var_input = tk.BooleanVar(value=bool(s.get("computer.allow_input_control", True)))

        for idx, (txt, var, cmd) in enumerate((
            ("Autonomous Walking", self._var_walk, self._toggle_walk),
            ("Always On Top", self._var_top, self._toggle_topmost),
            ("Start RAINA with Windows", self._var_start, self._toggle_autostart),
            ("Allow App Launching", self._var_apps, lambda: self.db.set_setting("computer.allow_app_launch", bool(self._var_apps.get()))),
            ("Allow File Management", self._var_files, lambda: self.db.set_setting("computer.allow_file_management", bool(self._var_files.get()))),
            ("Allow Terminal Commands", self._var_term, lambda: self.db.set_setting("computer.allow_terminal_commands", bool(self._var_term.get()))),
            ("Allow Screen Vision / OCR", self._var_vision, lambda: self.db.set_setting("computer.allow_screen_vision", bool(self._var_vision.get()))),
            ("Allow Mouse & Keyboard", self._var_input, lambda: self.db.set_setting("computer.allow_input_control", bool(self._var_input.get()))),
        )):
            tk.Checkbutton(
                chk_grid, text=txt, variable=var, command=cmd, bg=BG_CARD, fg=TEXT_MAIN,
                selectcolor=BG_INPUT, activebackground=BG_CARD, activeforeground=CYAN,
                font=("Segoe UI", 8), anchor="w", cursor="hand2"
            ).grid(row=idx // 2, column=idx % 2, sticky="w", padx=(0, 10), pady=1)

        pose_row = tk.Frame(perm_box, bg=BG_CARD)
        pose_row.pack(fill="x", pady=(5, 0))
        for label, mode in (("Auto Routine", None), ("Walk", "walk"), ("Stand", "stand"), ("Think", "think"), ("Sit", "sit"), ("Sleep", "sleep")):
            tk.Button(
                pose_row, text=label, command=lambda m=mode: self.robot.set_manual_pose(m),
                bg=BG_INPUT, fg=TEXT_MAIN, activebackground=CYAN, activeforeground="#04101f",
                relief="flat", padx=5, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
            ).pack(side="left", expand=True, fill="x", padx=1)

        # --- 6. Appearance & Robot Customization (All 7 RAINA Robots) ---
        col_box = self._section("APPEARANCE & ROBOT CUSTOMIZATION (ALL 7 RAINA ROBOTS)")

        self._fmt_thumbs: list[Any] = []
        from PIL import Image as _PILImage, ImageTk as _ImageTk
        from apps.desktop_companion.chassis_renderer import render_pose_set as _rps

        HERO_FORMATS = (
            ("1. RAINA Classic", "raina_classic"),
            ("2. Hover-Pod", "astra_hover_pod"),
            ("3. Bipedal", "aero_bipedal"),
            ("4. Cyber-Analyst", "cyber_analyst"),
        )
        VECTOR_FORMATS = (
            ("Vector Hover-Pod", "vector_hover_pod"),
            ("Vector Bipedal", "vector_bipedal"),
            ("Vector Analyst", "vector_analyst"),
        )

        hero_row = tk.Frame(col_box, bg=BG_CARD)
        hero_row.pack(fill="x", pady=(0, 4))
        cur_fmt_norm = {
            "photo_hover_pod": "astra_hover_pod",
            "photo_bipedal": "aero_bipedal",
            "photo_analyst": "cyber_analyst",
        }.get(self.robot.robot_format, self.robot.robot_format)

        for label, fid in HERO_FORMATS:
            active = cur_fmt_norm == fid
            thumb = None
            try:
                im = _rps(
                    fid, 84, self.robot.assets_dir, self.robot.shell_color, self.robot.trim_color,
                    self.robot.eyes_color, self.robot.core_color, self.robot.hud_color,
                    accent_color=self.robot.accent_color,
                )["stand"].convert("RGBA")
                stage = _PILImage.new("RGBA", (62, 62), (12, 24, 46, 255))
                im.thumbnail((56, 56), _PILImage.Resampling.LANCZOS)
                stage.alpha_composite(im, ((62 - im.width) // 2, (62 - im.height) // 2))
                thumb = _ImageTk.PhotoImage(stage)
                self._fmt_thumbs.append(thumb)
            except Exception:
                thumb = None
            tk.Button(
                hero_row, text=label, image=thumb, compound="top",
                command=lambda f=fid: self._set_format(f),
                bg=CYAN if active else BG_INPUT, fg="#04101f" if active else TEXT_MAIN,
                relief="flat", padx=4, pady=3, font=("Segoe UI", 7, "bold"), cursor="hand2"
            ).pack(side="left", expand=True, fill="x", padx=2)

        vec_row = tk.Frame(col_box, bg=BG_CARD)
        vec_row.pack(fill="x", pady=(0, 4))
        for label, fid in VECTOR_FORMATS:
            active = cur_fmt_norm == fid
            tk.Button(
                vec_row, text=label, command=lambda f=fid: self._set_format(f),
                bg=CYAN if active else BG_INPUT, fg="#04101f" if active else TEXT_MAIN,
                relief="flat", padx=5, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
            ).pack(side="left", expand=True, fill="x", padx=2)

        theme_row = tk.Frame(col_box, bg=BG_CARD)
        theme_row.pack(fill="x", pady=(0, 3))
        tk.Label(theme_row, text="Color Theme", fg=TEXT_MUTED, bg=BG_CARD, width=12, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        btn_bar = tk.Frame(theme_row, bg=BG_CARD)
        btn_bar.pack(side="left", fill="x", expand=True)
        self._theme_buttons: dict[str, tk.Button] = {}
        cur_accent = self.robot.accent_color.lower()
        for name, col, hue in RAINA_COLOR_THEMES:
            is_act = col.lower() == cur_accent or (col == "original" and cur_accent in ("original", "default"))
            btn_fg = "#04101f" if is_act else (TEXT_MAIN if col == "original" else col)
            btn_bg = "#94a3b8" if (is_act and col == "original") else (col if is_act else BG_INPUT)
            tb = tk.Button(
                btn_bar, text=name, command=lambda h=hue, c=col: self._apply_color_theme(h, c),
                bg=btn_bg, fg=btn_fg, relief="solid" if is_act else "flat", bd=1 if is_act else 0,
                padx=2, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
            )
            tb.pack(side="left", expand=True, fill="x", padx=1)
            self._theme_buttons[col.lower()] = tb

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

        pick_row = tk.Frame(col_box, bg=BG_CARD)
        pick_row.pack(fill="x", pady=(2, 2))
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

        sz_row = tk.Frame(col_box, bg=BG_CARD)
        sz_row.pack(fill="x", pady=1)
        tk.Label(sz_row, text="Robot Size", fg=TEXT_MUTED, bg=BG_CARD, width=12, anchor="w", font=("Segoe UI", 8)).pack(side="left")
        self._size_lbl = tk.Label(sz_row, text=f"{self.robot.robot_size}px", fg=CYAN_SOFT, bg=BG_CARD, width=6, anchor="e", font=("Segoe UI", 8, "bold"))
        self._size_lbl.pack(side="right")
        sz_scale = tk.Scale(
            sz_row, from_=125, to=260, orient="horizontal", showvalue=False, bg=BG_CARD, troughcolor=BG_INPUT,
            highlightthickness=0, activebackground=CYAN, command=self._on_size_change
        )
        sz_scale.set(self.robot.robot_size)
        sz_scale.pack(side="left", fill="x", expand=True, padx=4)

        prof_row = tk.Frame(col_box, bg=BG_CARD)
        prof_row.pack(fill="x", pady=(2, 1))
        profs = self.db.list_profiles()
        self._prof_var = tk.StringVar(value=str(s.get("profile.active", profs[0])))
        pr_cb = ttk.Combobox(prof_row, textvariable=self._prof_var, values=profs, state="readonly", width=11, style="Raina.TCombobox", font=("Segoe UI", 8))
        pr_cb.pack(side="left", padx=(0, 4))
        pr_cb.bind("<<ComboboxSelected>>", self._on_switch_profile)
        for lbl, fn in (("Save", self._save_profile_as), ("Export", self._export_pkg), ("Import", self._import_pkg), ("Reset", self._reset_defaults), ("📁 Sprites", self._open_avatar_folder)):
            tk.Button(
                prof_row, text=lbl, command=fn, bg=BG_INPUT, fg=TEXT_MAIN, relief="flat",
                padx=5, pady=2, font=("Segoe UI", 7, "bold"), cursor="hand2"
            ).pack(side="left", padx=1)

        # --- 7. Recent Activity Log & Standalone Mode ---
        log_box = self._section("RECENT ACTIVITY LOG & STANDALONE MODE")
        phone_row = tk.Frame(log_box, bg=BG_CARD)
        phone_row.pack(fill="x", pady=(0, 4))
        tk.Label(
            phone_row,
            text="Standalone Desktop Mode · Cross-device joining planned for a future release",
            fg=CYAN_SOFT, bg=BG_CARD, font=("Segoe UI", 7, "bold"), anchor="w",
        ).pack(side="left")

        self._activity_text = tk.Text(
            log_box, height=4, bg=BG_INPUT, fg=TEXT_MAIN, relief="flat", wrap="word",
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

    # --- Handlers ---
    def _on_switch_user_profile(self, _e: Any = None) -> None:
        chosen_name = self._user_var.get().strip()
        prof = self.db.switch_or_create_user(chosen_name)
        self._refresh_memory_list()
        self._refresh_live(schedule_next=False)
        self.robot.show_bubble(f"Switched active user to {prof['display_name']} (isolated memories & style loaded).", duration=5.0)

    def _create_new_user_dialog(self) -> None:
        name = simpledialog.askstring(
            "New or Different User",
            "Enter the person's name (memories, chat history, and communication habits stay strictly separate):",
            parent=self.win,
        )
        if name and name.strip():
            prof = self.db.switch_or_create_user(name.strip())
            u_names = [u["display_name"] for u in self.db.list_user_profiles()]
            self._user_cb.configure(values=u_names)
            self._user_var.set(prof["display_name"])
            self._refresh_memory_list()
            self._refresh_live(schedule_next=False)
            self.robot.show_bubble(f"Active user is now {prof['display_name']}.", duration=5.0)

    def _correct_user_info_dialog(self) -> None:
        u_disp = self.db.get_user_profile().get("display_name", "Guest")
        corr = simpledialog.askstring(
            f"Correct Learned Info ({u_disp})",
            "Tell RAINA what to update or forget (e.g. 'Keep answers short', 'Forget that I like Java', 'I love humour'):",
            parent=self.win,
        )
        if corr and corr.strip():
            res = self.db.correct_learned_info(corr.strip())
            self._refresh_memory_list()
            self._refresh_live(schedule_next=False)
            self.robot.show_bubble(res, duration=6.0)

    def _remove_user_dialog(self) -> None:
        prof = self.db.get_user_profile()
        if prof["user_id"] == "default":
            messagebox.showinfo("Guest Profile", "The default Guest slot cannot be deleted.", parent=self.win)
            return
        if messagebox.askyesno("Remove User Profile", f"Delete {prof['display_name']}'s isolated profile, memories, and history?", parent=self.win):
            self.db.delete_user_profile(prof["user_id"])
            u_names = [u["display_name"] for u in self.db.list_user_profiles()]
            self._user_cb.configure(values=u_names)
            self._user_var.set("Guest")
            self._refresh_memory_list()
            self._refresh_live(schedule_next=False)
            self.robot.show_bubble(f"Removed profile {prof['display_name']}.", duration=4.5)

    def _send_typed_prompt(self) -> None:
        txt = self._ask_entry.get().strip()
        if txt:
            self.robot.handle_user_instruction(txt)

    def _on_style_selected(self, _e: Any = None) -> None:
        chosen = self._style_var.get()
        self.db.set_setting("response.style", chosen)
        self.bridge.last_active_style = chosen
        self.robot.show_bubble(f"Response style set to {chosen}.", duration=4.0)

    def _on_model_change(self, _e: Any = None) -> None:
        raw = self._model_var.get().split(" (")[0].strip()
        self.db.set_setting("ai.local_gguf", raw)
        self._reload_llama_engine()

    def _reload_llama_engine(self) -> None:
        self.robot.show_bubble("Reloading local Llama engine with updated settings…", duration=5.0)

        def _bg() -> None:
            self.bridge.shutdown()
            self.bridge.warm_up_llama_async()

        threading.Thread(target=_bg, daemon=True).start()

    def _import_gguf_model(self) -> None:
        fp = filedialog.askopenfilename(
            parent=self.win, title="Import Local GGUF Model into RAINA",
            filetypes=[("GGUF Model", "*.gguf")],
        )
        if fp:
            dest_dir = self.robot.project_root / "models" / "installed"
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / Path(fp).name
            if Path(fp).resolve() != dest.resolve():
                shutil.copy2(fp, dest)
            self.db.set_setting("ai.local_gguf", dest.name)
            self._reload_llama_engine()
            self.close()
            self.robot.open_settings_panel()

    def _refresh_memory_list(self) -> None:
        self._mem_ids: list[str] = []
        self._mem_list.delete(0, "end")
        mems = self.db.list_memories(limit=30)
        if not mems:
            self._mem_list.insert("end", "(No saved memories yet — say 'Remember that ...' or click Save Fact)")
            return
        for m in mems:
            self._mem_ids.append(m["id"])
            self._mem_list.insert("end", f"[{m['category']}] {m['content']}")

    def _add_memory_dialog(self) -> None:
        fact = simpledialog.askstring("Save Local Memory", "Enter a preference or fact for RAINA to remember locally:", parent=self.win)
        if fact and fact.strip():
            try:
                self.db.add_memory("personal", fact.strip())
                self._refresh_memory_list()
                self.robot.show_bubble(f"Saved to local memory: {fact.strip()}", duration=5.0)
            except Exception as exc:
                messagebox.showwarning("Memory Guard", str(exc), parent=self.win)

    def _delete_selected_memory(self) -> None:
        sel = self._mem_list.curselection()
        if sel and sel[0] < len(self._mem_ids):
            self.db.delete_memory(self._mem_ids[sel[0]])
            self._refresh_memory_list()
        elif self._mem_ids and messagebox.askyesno("Clear Memories", "Clear all saved local memories?", parent=self.win):
            self.db.clear_memories()
            self._refresh_memory_list()

    def _clear_chat_history(self) -> None:
        n = self.db.clear_messages()
        self.robot.show_bubble(f"Cleared {n} conversation turn(s) from local context.", duration=4.5)

    def _inspect_startup_apps(self) -> None:
        apps = self.bridge.computer.list_startup_apps()
        msg = f"Windows Startup Apps ({len(apps)}): {', '.join(apps[:8])}." if apps else "No custom user startup entries found."
        self.robot.show_bubble(msg, duration=10.0)

    def _set_format(self, fmt: str) -> None:
        self.robot.update_appearance(robot_format=fmt)
        self.close()
        self.robot.open_settings_panel()

    def _apply_color_theme(self, hue: int, col: str) -> None:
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
            personality=self._style_var.get(),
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
        self.robot.continuous_session = v
        self.db.set_setting("voice.continuous_session", v)

    def _copy_phone_url(self, url: str) -> None:
        try:
            self.win.clipboard_clear()
            self.win.clipboard_append(url)
            self.robot.show_bubble(f"Copied {url} to clipboard.", duration=4.0)
        except Exception:
            pass

    def _run_health_check(self) -> None:
        summary = self.bridge.computer.system_info_summary()
        doc = self.bridge.computer.diagnose_issues()
        msg = f"{summary} {doc}"
        self.db.record_activity("system", "diagnostics", summary[:120], "ok")
        self.robot.show_bubble(msg, duration=12.0)
        self.voice.enqueue_sentence(doc)
        self._refresh_live(schedule_next=False)

    def _run_pc_benchmark(self) -> None:
        self.robot.show_bubble("Running offline Llama speed benchmark…", duration=15.0)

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
        self.db.set_setting("ai.max_tokens", {"faster": 140, "balanced": 280, "genius": 520}.get(eff_key, 280))
        for k, btn in self._eff_btns.items():
            btn.config(bg=CYAN if k == eff_key else BG_INPUT, fg="#04101f" if k == eff_key else TEXT_MAIN)
        self.robot.show_bubble(f"Reasoning effort set to {eff_key.title()}.", duration=4.0)

    def _index_docs_folder(self) -> None:
        folder = filedialog.askdirectory(parent=self.win, title="Select Local Folder for Offline RAG Knowledge", initialdir=str(self.robot.project_root))
        if folder:
            count = self.bridge.index_local_folder_rag(Path(folder))
            self.robot.show_bubble(f"Indexed {count} offline document chunks from '{Path(folder).name}'.", duration=8.0)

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
        self.robot.show_bubble("Restored default RAINA configuration.", duration=4.5)
        self.close()
        self.robot.open_settings_panel()

    def _refresh_live(self, schedule_next: bool = True) -> None:
        if self._closed or not self.win.winfo_exists():
            return
        try:
            vis = self.robot.current_visual_state().upper()
            act = self.robot.current_action.upper()
            self._live_pill.config(text=f"● {vis}")
            self._mon_vars["state"].set(f"{vis}  |  Pose: {act} ({self.robot.robot_format})")

            auto_flag = "Auto" if bool(self._var_auto_style.get()) else "Manual"
            self._mon_vars["style"].set(f"{self.bridge.last_active_style} ({auto_flag})")

            tel = self.bridge.sample_live_telemetry()
            cpu_part = f"CPU {tel['cpu_percent']:.0f}% | " if tel.get("cpu_percent") is not None else ""
            self._mon_vars["health"].set(
                f"{tel['health']} ({cpu_part}RAM {tel['ram_used_gb']}/{tel['ram_total_gb']}GB | Disk {tel['disk_free_gb']}GB free)"
            )

            minfo = self.bridge.active_model_info()
            srv_live = "Warm Server" if (self.bridge._server_proc and self.bridge._server_proc.poll() is None) else "Offline CLI"
            self._mon_vars["ai"].set(f"Llama ({srv_live}) · {minfo['label'] if minfo else 'none'} · Zero Cloud")

            stt_ok, _ = self.voice.recognizer.is_available()
            v_short = self._voice_var.get().replace("Microsoft ", "").replace(" Desktop", "")
            ww_on = "Wake: ON" if bool(self.db.get_setting("voice.wake_word_enabled", True)) else "Wake: OFF"
            self._mon_vars["voice"].set(f"{v_short} | Mic: {'READY' if stt_ok else 'OFF'} | {ww_on}")
            self._mon_vars["battery"].set(f"{tel['battery']}  ·  {self.robot.mobile_server.url()}")

            uprof = self.db.get_user_profile()
            if self._user_var.get() != uprof["display_name"]:
                u_names = [u["display_name"] for u in self.db.list_user_profiles()]
                self._user_cb.configure(values=u_names)
                self._user_var.set(uprof["display_name"])
                self._refresh_memory_list()
            hum_s = "Playful/Witty" if uprof["humour_score"] >= 0.62 else ("Serious" if uprof["humour_score"] <= 0.30 else "Warm/Expressive")
            frm_s = "Casual" if uprof["formality_score"] <= 0.35 else ("Professional" if uprof["formality_score"] >= 0.68 else "Balanced")
            vrb_s = "Concise" if uprof["verbosity_score"] <= 0.35 else ("Detailed" if uprof["verbosity_score"] >= 0.68 else "Adaptive")
            int_s = f" · Interests: {', '.join(uprof['interests'][:3])}" if uprof.get("interests") else ""
            self._user_traits_var.set(f"Learned Style for {uprof['display_name']}: {frm_s} · {vrb_s} · {hum_s}{int_s}")

            st_db = self.db.stats()
            self._mon_vars["stats"].set(
                f"{uprof['display_name']}: {st_db['memories']} memories · {st_db['messages']} turns · {st_db['profiles']} user profile(s)"
            )

            logs = self.db.list_activity(limit=8)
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

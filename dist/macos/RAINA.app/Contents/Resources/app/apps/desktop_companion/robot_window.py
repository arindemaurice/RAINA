"""RAINA Intelligent Interactive Desktop Robot (`apps/desktop_companion/robot_window.py`).

Author: Arinde Maurice
Mouse & Voice Interaction Architecture:
  - LEFT-CLICK on RAINA  -> Immediately activates microphone & starts natural voice conversation
                            (supports instant barge-in interruption, topic redirection, and continuous follow-up turns!).
  - RIGHT-CLICK on RAINA -> Opens the RAINA Settings & System Management Panel (never activates microphone!).
  - DRAG RAINA           -> Moves her smoothly anywhere on your desktop.

Visual Robot States (Smoothly Interpolated at 30 FPS):
  - idle        : Normal animated breathing / walking / sitting appearance
  - listening   : Concentric sonar rings + live microphone meter
  - thinking    : Hand-on-temple pose + orbiting indigo thought dots
  - speaking    : Animated voice aura + lip/visor pulse
  - executing   : Rotating task-execution ring while performing local PC operations
  - interrupted : Crisp amber pulse ring when speech/task is stopped or redirected
  - error       : Crimson alert aura when a problem needs attention
"""

from __future__ import annotations

from datetime import datetime
import math
from pathlib import Path
import random
import re
import threading
import time
import tkinter as tk
from typing import Any

from PIL import Image, ImageTk

from apps.desktop_companion.chassis_renderer import render_pose_set
from apps.desktop_companion.database_store import RainaDatabase
from apps.desktop_companion.mobile_bridge import LocalMobileCompanionServer
from apps.desktop_companion.runtime_paths import resolve_asset_dir
from apps.desktop_companion.settings_panel import RainaSettingsMonitorWindow
from apps.desktop_companion.system_bridge import RainaSystemBridge
from apps.desktop_companion.voice_engine import RESPONSE_STYLES, RainaVoiceManager, match_wake_phrase

TRANSPARENT_KEY = "#010203"
BG_BUBBLE = "#07101f"
BG_DICTATION = "#0c203d"
CYAN = "#22d3ee"
CYAN_SOFT = "#38bdf8"
TEXT_MAIN = "#eef5ff"

STATE_COLORS: dict[str, str] = {
    "idle": "#22d3ee",
    "listening": "#38bdf8",
    "thinking": "#818cf8",
    "speaking": "#34d399",
    "executing": "#fbbf24",
    "interrupted": "#fb923c",
    "error": "#f87171",
    "sleeping": "#60a5fa",
    "waiting": "#fbbf24",
}

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?;])\s+")


def _hex_to_rgb(hx: str) -> tuple[int, int, int]:
    c = hx.lstrip("#")
    if len(c) == 6:
        try:
            return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
        except ValueError:
            pass
    return (34, 211, 238)


def _lerp_hex(c1: str, c2: str, t: float) -> str:
    k = max(0.0, min(1.0, t))
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    return "#{:02x}{:02x}{:02x}".format(
        int(r1 + (r2 - r1) * k),
        int(g1 + (g2 - g1) * k),
        int(b1 + (b2 - b1) * k),
    )


def time_of_day_weights(hour: int) -> tuple[str, list[tuple[str, float]]]:
    h = int(hour) % 24
    if h >= 22 or h < 6:
        return "NIGHT", [("sleep", 0.80), ("sit", 0.20)]
    if 6 <= h < 12:
        return "MORNING", [("sit", 0.60), ("walk", 0.28), ("stand", 0.12)]
    if 12 <= h < 18:
        return "AFTERNOON", [("sit", 0.66), ("walk", 0.22), ("stand", 0.12)]
    return "EVENING", [("sit", 0.70), ("sleep", 0.15), ("walk", 0.10), ("stand", 0.05)]


def choose_timed_action(hour: int, walk_enabled: bool = True) -> tuple[str, float]:
    _label, weights = time_of_day_weights(hour)
    filtered = [(a, w) for a, w in weights if walk_enabled or a != "walk"] or [("sit", 1.0)]
    total = sum(w for _, w in filtered)
    pick = random.random() * total
    acc = 0.0
    chosen = filtered[0][0]
    for act, w in filtered:
        acc += w
        if pick <= acc:
            chosen = act
            break
    if chosen == "sleep":
        return "sleep", random.uniform(25.0, 50.0)
    if chosen == "sit":
        return "sit", random.uniform(20.0, 38.0)
    if chosen == "walk":
        return "walk", random.uniform(4.0, 7.5)
    return "stand", random.uniform(3.0, 5.5)


class RainaDesktopRobot:
    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root
        self.assets_dir = resolve_asset_dir()
        if not self.assets_dir.is_dir():
            self.assets_dir = project_root / "robot" / "appearance" / "assets"
        self.head_png = self.assets_dir / "raina_head.png"

        self.db = RainaDatabase(project_root / "database" / "raina.db")
        self.voice = RainaVoiceManager(self.db, project_root)
        self.bridge = RainaSystemBridge(project_root, self.db, self.voice)
        self.bridge.physical_launcher = self._dash_and_search_launch
        self.mobile_server = LocalMobileCompanionServer(self)
        self.last_reply = ""

        s = self.db.get_all_settings()
        self.robot_format = str(s.get("robot.format", "raina_classic"))
        if "ryna" in self.robot_format.lower():
            self.robot_format = "raina_classic"
        self.accessory = str(s.get("robot.accessory", "none"))
        self.material = str(s.get("robot.material", "cosmic_nebula"))
        self.position_mode = str(s.get("robot.position_mode", "floating"))
        self.quiet_mode = bool(s.get("behaviour.quiet_mode", False))
        self.robot_size = max(125, min(260, int(s.get("robot.size", 176))))
        self.alpha = float(s.get("robot.transparency", 0.98))
        self.always_on_top = bool(s.get("robot.always_on_top", True))
        self.walk_enabled = bool(s.get("robot.walk_enabled", True))
        self.continuous_session = bool(s.get("voice.continuous_session", True))

        self.accent_color = str(s.get("desktop.accent_color", "original"))
        self.chassis_hue_shift = int(s.get("desktop.chassis_hue_shift", 0))
        self.shell_color = str(s.get("colors.primary_shell", "#F6F9FF"))
        self.trim_color = str(s.get("colors.secondary_trim", "#1A2352"))
        self.eyes_color = str(s.get("colors.eye_glow", "#22D3EE"))
        self.core_color = str(s.get("colors.core_aura", "#7B61FF"))
        self.hud_color = str(s.get("colors.holo_hud", "#22D3EE"))

        self.running = True
        self.phase = 0.0
        self.step_phase = 0.0
        self.mic_level = 0.0
        self.facing = 1
        self.walk_speed = 2.5
        self.manual_pose: str | None = None

        # Smooth visual state transition trackers (Section 8)
        self._rendered_accent = CYAN
        self._smooth_y = 0.0
        self._transient_state: str | None = None
        self._transient_until = 0.0

        period_now, _ = time_of_day_weights(datetime.now().hour)
        if period_now == "NIGHT":
            self.current_action = "sleep"
            self.action_until = time.monotonic() + random.uniform(25.0, 45.0)
            self.voice.set_state("sleeping")
        else:
            self.current_action = "sit"
            self.action_until = time.monotonic() + random.uniform(22.0, 38.0)

        self.is_listening = False
        self.is_generating = False
        self.is_executing = False
        self.conversation_active = False
        self._drag_x = 0
        self._drag_y = 0
        self._dragged = False
        self._dragging_now = False
        self._nav_target: tuple[float, float] | None = None
        self._nav_done_event: threading.Event | None = None
        self._nav_speed = 34.0
        self._next_reminder_check = time.monotonic() + 3.0
        self._bubble_hide_at = time.monotonic() + 9.0
        self._settings_panel: RainaSettingsMonitorWindow | None = None
        self._tray_icon: Any = None
        self._summon_win: tk.Toplevel | None = None
        self._tick_job: str | None = None
        self._active_sprite_ref: ImageTk.PhotoImage | None = None

        # --- 1. Root Transparent Robot Window (Windows, macOS Cocoa & Linux X11/Wayland) ---
        import sys as _sys

        self.root = tk.Tk()
        self.root.title("RAINA")
        self.root.overrideredirect(True)
        canvas_bg = TRANSPARENT_KEY
        if _sys.platform == "win32":
            self.root.configure(bg=TRANSPARENT_KEY)
            try:
                self.root.wm_attributes("-transparentcolor", TRANSPARENT_KEY)
            except Exception:
                pass
        elif _sys.platform == "darwin":
            try:
                self.root.wm_attributes("-transparent", True)
                self.root.configure(bg="systemTransparent")
                canvas_bg = "systemTransparent"
            except Exception:
                canvas_bg = "#060d19"
                self.root.configure(bg=canvas_bg)
        else:
            canvas_bg = "#060d19"
            self.root.configure(bg=canvas_bg)
            try:
                self.root.attributes("-alpha", min(self.alpha, 0.96))
            except Exception:
                pass

        try:
            self.root.attributes("-topmost", self.always_on_top)
        except Exception:
            pass
        if self.alpha < 0.95:
            try:
                self.root.attributes("-alpha", self.alpha)
            except Exception:
                pass

        self.sw = self.root.winfo_screenwidth()
        self.sh = self.root.winfo_screenheight()
        self.pos_x = float(int(s.get("robot.x", -1)))
        self.pos_y = float(int(s.get("robot.y", -1)))
        if not (0 <= self.pos_x <= self.sw - self.robot_size):
            self.pos_x = float(self.sw - self.robot_size - 120)
        if not (0 <= self.pos_y <= self.sh - self.robot_size - 48):
            self.pos_y = float(self.sh - self.robot_size - 76)

        self.win_w = self.robot_size + 48
        self.win_h = self.robot_size + 36
        self.root.geometry(f"{self.win_w}x{self.win_h}+{int(self.pos_x)}+{int(self.pos_y)}")

        self.canvas = tk.Canvas(
            self.root, width=self.win_w, height=self.win_h,
            bg=canvas_bg, highlightthickness=0, cursor="hand2"
        )
        self.canvas.pack(fill="both", expand=True)

        self._walk_right: list[ImageTk.PhotoImage] = []
        self._walk_left: list[ImageTk.PhotoImage] = []
        self._poses: dict[str, ImageTk.PhotoImage] = {}
        self._rebuild_sprites()

        # Section 4: LEFT-CLICK = Speak/Talk! RIGHT-CLICK = Settings Panel ONLY!
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release_left)
        self.canvas.bind("<Button-3>", self._on_right_click)
        if _sys.platform == "darwin":
            self.canvas.bind("<Button-2>", self._on_right_click)
            self.canvas.bind("<Control-Button-1>", self._on_right_click)
        self.root.bind("<Escape>", lambda _e: self.interrupt_now())

        # --- 2. Floating Conversation & Status Bubble Directly Above RAINA ---
        self.bubble = tk.Toplevel(self.root)
        self.bubble.overrideredirect(True)
        self.bubble.configure(bg=self._ui_accent_hex())
        self.bubble.attributes("-topmost", True)
        self.bubble.attributes("-alpha", 0.96)
        self._bframe = tk.Frame(self.bubble, bg=BG_BUBBLE, padx=11, pady=8)
        self._bframe.pack(fill="both", expand=True, padx=1, pady=1)

        top = tk.Frame(self._bframe, bg=BG_BUBBLE)
        top.pack(fill="x")
        self._wave_lbl = tk.Label(top, text="●", fg=self._ui_accent_hex(), bg=BG_BUBBLE, font=("Segoe UI", 9, "bold"))
        self._wave_lbl.pack(side="left", padx=(0, 4))
        tk.Label(top, text="RAINA", fg=TEXT_MAIN, bg=BG_BUBBLE, font=("Segoe UI", 9, "bold")).pack(side="left")
        self._state_lbl = tk.Label(top, text="IDLE", fg=CYAN_SOFT, bg=BG_BUBBLE, font=("Segoe UI", 7, "bold"))
        self._state_lbl.pack(side="left", padx=(6, 0))

        tk.Button(
            top, text="⚙ Settings", command=self.open_settings_panel,
            bg="#10203a", fg=CYAN, relief="flat", padx=5, pady=1, font=("Segoe UI", 7, "bold"), cursor="hand2"
        ).pack(side="right", padx=(4, 0))
        tk.Button(
            top, text="🎤 Talk", command=self.trigger_voice_interaction,
            bg="#10203a", fg="#34d399", relief="flat", padx=6, pady=1, font=("Segoe UI", 7, "bold"), cursor="hand2"
        ).pack(side="right")

        self._dict_box = tk.Frame(self._bframe, bg=BG_DICTATION, highlightbackground="#1e4976", highlightthickness=1, padx=7, pady=4)
        self._dict_hdr = tk.Label(self._dict_box, text="YOU SAID", fg="#38bdf8", bg=BG_DICTATION, anchor="w", font=("Segoe UI", 7, "bold"))
        self._dict_hdr.pack(fill="x")
        self._dict_var = tk.StringVar(value="")
        tk.Label(self._dict_box, textvariable=self._dict_var, fg="#e0f2fe", bg=BG_DICTATION, wraplength=275, justify="left", anchor="w", font=("Segoe UI", 9)).pack(fill="x")
        self._mic_bar = tk.Canvas(self._dict_box, width=260, height=5, bg="#071324", highlightthickness=0)

        self._reply_var = tk.StringVar(value=self._initial_greeting())
        self._reply_lbl = tk.Label(
            self._bframe, textvariable=self._reply_var, fg="#e2e8f0", bg=BG_BUBBLE,
            wraplength=290, justify="left", anchor="w", font=("Segoe UI", 9)
        )
        self._reply_lbl.pack(fill="x", pady=(5, 0))
        self._reply_lbl.bind("<Button-1>", lambda _e: self.trigger_voice_interaction())
        self._reply_lbl.bind("<Button-3>", lambda _e: self.open_settings_panel())

        self._position_bubble()

        # --- 3. System Tray + Mobile Wi-Fi Companion + Local "Hello RAINA" Wake-Word + Async Warm-Up ---
        self._start_tray()
        if bool(self.db.get_setting("mobile.bridge_enabled", False)):
            try:
                self.mobile_server.start()
            except Exception:
                pass
        self.voice.warm_up_async()
        self.voice.start_wake_word_monitor(
            on_wake=lambda rem: self.root.after(0, lambda r=rem: self._on_wake_word_detected(r))
        )
        self.bridge.warm_up_llama_async()
        self.db.record_activity(
            "system",
            "startup",
            f"RAINA online locally ({self.robot_format}, WakeWord='{self.db.get_setting('voice.wake_word', 'Hello RAINA')}')",
            "ok",
        )

        self.root.deiconify()
        try:
            self.root.wm_attributes("-transparentcolor", TRANSPARENT_KEY)
        except Exception:
            pass
        self.root.attributes("-topmost", self.always_on_top)
        self.root.lift()
        self.bubble.deiconify()
        self.bubble.lift()
        self.root.after(220, self._ensure_visible_on_screen)
        self._tick()

    def _initial_greeting(self) -> str:
        ww = str(self.db.get_setting("voice.wake_word", "Hello RAINA") or "Hello RAINA")
        period, _ = time_of_day_weights(datetime.now().hour)
        if period == "NIGHT":
            return f"Resting quietly. Say '{ww}' or left-click me to talk · Right-click for Settings."
        return f"Say '{ww}' or left-click me to talk · Right-click for Settings."

    def _ui_accent_hex(self) -> str:
        for cand in (self.accent_color, self.eyes_color):
            c = str(cand or "").strip()
            if re.fullmatch(r"#[0-9a-fA-F]{6}", c):
                return c
        return CYAN

    def set_transient_visual_state(self, state_name: str, duration: float = 1.6) -> None:
        self._transient_state = state_name
        self._transient_until = time.monotonic() + duration
        self.voice.set_state(state_name)

    def current_visual_state(self) -> str:
        """Resolves RAINA's authoritative visual state across all 7 required states."""
        now = time.monotonic()
        if self._transient_state and now < self._transient_until:
            return self._transient_state
        if self._transient_state and now >= self._transient_until:
            self._transient_state = None
            if self.voice.get_state() in ("interrupted", "error"):
                self.voice.set_state("idle")

        if self.is_listening:
            return "listening"
        if self.is_executing or (self._nav_target is not None and not self._dragging_now):
            return "executing"
        vst = self.voice.get_state()
        if vst == "speaking":
            return "speaking"
        if vst == "thinking" or self.is_generating:
            return "thinking"
        if vst in ("interrupted", "error"):
            return vst
        return "idle"

    def _ensure_visible_on_screen(self) -> None:
        if not self.running:
            return
        try:
            self.sw = self.root.winfo_screenwidth()
            self.sh = self.root.winfo_screenheight()
            if not (16 <= self.pos_x <= self.sw - self.win_w - 16) or not (16 <= self.pos_y <= self.sh - self.win_h - 48):
                self.pos_x = float(max(24, self.sw - self.win_w - 96))
                self.pos_y = float(max(24, self.sh - self.win_h - 76))
                self.root.geometry(f"{self.win_w}x{self.win_h}+{int(self.pos_x)}+{int(self.pos_y)}")
            self.root.deiconify()
            self.root.lift()
            self.bubble.deiconify()
            self.bubble.lift()
            self._position_bubble()
            self._draw_scene()
        except Exception:
            pass

    def _rebuild_sprites(self) -> None:
        raw_poses = render_pose_set(
            fmt=self.robot_format,
            size_px=self.robot_size,
            assets_dir=self.assets_dir,
            shell_hex=self.shell_color,
            trim_hex=self.trim_color,
            eyes_hex=self.eyes_color,
            core_hex=self.core_color,
            hud_hex=self.hud_color,
            accessory=self.accessory,
            material=self.material,
            for_tk_window=True,
            accent_color=self.accent_color,
        )
        self._walk_right.clear()
        self._walk_left.clear()
        for key, deg in (("walk_a", -1.8), ("walk_mid", 0.0), ("walk_b", 1.8), ("walk_mid", 0.0)):
            im = raw_poses[key]
            r_im = im.rotate(deg, resample=Image.Resampling.BICUBIC, expand=True)
            l_im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT).rotate(-deg, resample=Image.Resampling.BICUBIC, expand=True)
            self._walk_right.append(ImageTk.PhotoImage(r_im))
            self._walk_left.append(ImageTk.PhotoImage(l_im))

        for k in ("stand", "think", "sit", "sleep", "blink", "speak"):
            self._poses[k] = ImageTk.PhotoImage(raw_poses[k])

    def reload_avatar(
        self,
        hue_shift: int | None = None,
        accent_color: str | None = None,
        save: bool = True,
        force_disk_reload: bool = False,
    ) -> None:
        updates: dict[str, Any] = {}
        if hue_shift is not None:
            self.chassis_hue_shift = int(hue_shift) % 360
            updates["desktop.chassis_hue_shift"] = self.chassis_hue_shift
        if accent_color is not None:
            self.accent_color = str(accent_color).strip()
            updates["desktop.accent_color"] = self.accent_color
            if self.accent_color.startswith("#"):
                self.eyes_color = self.accent_color
                updates["colors.eye_glow"] = self.accent_color
            elif self.accent_color.lower() == "original":
                self.shell_color = "#F6F9FF"
                self.eyes_color = "#22D3EE"
                updates["colors.primary_shell"] = "#F6F9FF"
                updates["colors.eye_glow"] = "#22D3EE"
        if save and updates:
            self.db.update_settings(updates)
        self._rebuild_sprites()
        try:
            self.bubble.configure(bg=self._ui_accent_hex())
        except Exception:
            pass
        self._draw_scene()

    def reload_from_db(self) -> None:
        s = self.db.get_all_settings()
        self.robot_format = str(s.get("robot.format", "raina_classic"))
        if "ryna" in self.robot_format.lower():
            self.robot_format = "raina_classic"
        self.accessory = str(s.get("robot.accessory", "none"))
        self.material = str(s.get("robot.material", "cosmic_nebula"))
        self.position_mode = str(s.get("robot.position_mode", "floating"))
        self.quiet_mode = bool(s.get("behaviour.quiet_mode", False))
        self.continuous_session = bool(s.get("voice.continuous_session", True))
        self.accent_color = str(s.get("desktop.accent_color", "original"))
        self.chassis_hue_shift = int(s.get("desktop.chassis_hue_shift", 0))
        self.shell_color = str(s.get("colors.primary_shell", "#F6F9FF"))
        self.trim_color = str(s.get("colors.secondary_trim", "#1A2352"))
        self.eyes_color = str(s.get("colors.eye_glow", "#22D3EE"))
        self.core_color = str(s.get("colors.core_aura", "#7B61FF"))
        self.hud_color = str(s.get("colors.holo_hud", "#22D3EE"))
        self.resize_robot(max(125, min(260, int(s.get("robot.size", 176)))))
        self.apply_position_mode(self.position_mode)

    def apply_position_mode(self, mode: str) -> None:
        self.position_mode = mode
        self.db.set_setting("robot.position_mode", mode)
        if mode == "docked_right":
            self.walk_enabled = False
            self.pos_x = float(self.sw - self.win_w - 18)
            self.pos_y = float(self.sh - self.win_h - 56)
            self.root.geometry(f"+{int(self.pos_x)}+{int(self.pos_y)}")
            self._position_bubble()
        elif mode == "docked_left":
            self.walk_enabled = False
            self.pos_x = 18.0
            self.pos_y = float(self.sh - self.win_h - 56)
            self.root.geometry(f"+{int(self.pos_x)}+{int(self.pos_y)}")
            self._position_bubble()

    def update_appearance(
        self,
        robot_format: str | None = None,
        accessory: str | None = None,
        material: str | None = None,
        shell: str | None = None,
        trim: str | None = None,
        eyes: str | None = None,
        core: str | None = None,
    ) -> None:
        updates: dict[str, Any] = {}
        if robot_format is not None:
            self.robot_format = "raina_classic" if "ryna" in robot_format.lower() else robot_format
            updates["robot.format"] = self.robot_format
        if accessory is not None:
            self.accessory = accessory
            updates["robot.accessory"] = accessory
        if material is not None:
            self.material = material
            updates["robot.material"] = material
        if shell is not None:
            self.shell_color = shell
            updates["colors.primary_shell"] = shell
        if trim is not None:
            self.trim_color = trim
            updates["colors.secondary_trim"] = trim
        if eyes is not None:
            self.eyes_color = eyes
            self.accent_color = eyes
            updates["colors.eye_glow"] = eyes
            updates["desktop.accent_color"] = eyes
            try:
                self.bubble.configure(bg=self._ui_accent_hex())
            except Exception:
                pass
        if core is not None:
            self.core_color = core
            updates["colors.core_aura"] = core

        if updates:
            self.db.update_settings(updates)
        self._rebuild_sprites()
        self._draw_scene()

    def resize_robot(self, px: int) -> None:
        self.robot_size = px
        self.win_w = px + 48
        self.win_h = px + 36
        self.root.geometry(f"{self.win_w}x{self.win_h}+{int(self.pos_x)}+{int(self.pos_y)}")
        self.canvas.config(width=self.win_w, height=self.win_h)
        self.db.set_setting("robot.size", px)
        self._rebuild_sprites()
        self._position_bubble()
        self._draw_scene()

    def set_manual_pose(self, pose: str | None) -> None:
        self.manual_pose = pose
        if pose is not None:
            self.current_action = pose
            if pose == "walk":
                self.walk_enabled = True
                self.db.set_setting("robot.walk_enabled", True)
            self.show_bubble(f"Switched pose to {pose}.", duration=4.0)
        else:
            self.action_until = 0.0
            self.show_bubble("Following automatic time-of-day routine.", duration=4.0)
        self._draw_scene()

    # --- Section 4 Mouse Event Handling ---
    def _on_press(self, e: tk.Event) -> None:
        self._drag_x, self._drag_y = e.x, e.y
        self._dragged = False
        self._dragging_now = True

    def _on_drag(self, e: tk.Event) -> None:
        if abs(e.x - self._drag_x) > 4 or abs(e.y - self._drag_y) > 4:
            self._dragged = True
        nx = self.root.winfo_x() + (e.x - self._drag_x)
        ny = self.root.winfo_y() + (e.y - self._drag_y)
        self.pos_x, self.pos_y = float(nx), float(ny)
        self.root.geometry(f"+{nx}+{ny}")
        self._position_bubble()

    def _on_release_left(self, _e: tk.Event) -> None:
        """LEFT CLICK -> Immediately activate microphone & start/redirect voice conversation!"""
        self._dragging_now = False
        if not self._dragged:
            self.trigger_voice_interaction()
            return
        self.pos_x = float(max(6, min(self.sw - self.win_w - 6, int(self.pos_x))))
        self.pos_y = float(max(6, min(self.sh - self.win_h - 46, int(self.pos_y))))
        self.root.geometry(f"+{int(self.pos_x)}+{int(self.pos_y)}")
        self._position_bubble()
        self.db.update_settings({"robot.x": int(self.pos_x), "robot.y": int(self.pos_y)})

    def _on_right_click(self, _e: tk.Event) -> None:
        """RIGHT CLICK -> Open Settings Panel ONLY (never activates microphone!)."""
        self.open_settings_panel()

    def open_settings_panel(self) -> None:
        if self._settings_panel is not None:
            try:
                if not self._settings_panel._closed and self._settings_panel.win.winfo_exists():
                    self._settings_panel.focus()
                    return
            except Exception:
                pass
        self._settings_panel = RainaSettingsMonitorWindow(self)

    def _position_bubble(self) -> None:
        try:
            self.bubble.update_idletasks()
            bw = max(290, self.bubble.winfo_reqwidth())
            bh = max(68, self.bubble.winfo_reqheight())
            bx = int(max(12, min(self.sw - bw - 12, self.pos_x + (self.win_w - bw) / 2)))
            by = int(self.pos_y - bh - 10)
            if by < 12:
                by = int(self.pos_y + self.win_h + 6)
            self.bubble.geometry(f"+{bx}+{by}")
        except Exception:
            pass

    def show_bubble(
        self,
        reply_text: str,
        dictation_text: str | None = None,
        show_mic_bar: bool = False,
        duration: float = 12.0,
    ) -> None:
        if dictation_text is not None:
            if dictation_text or show_mic_bar:
                self._dict_hdr.config(text="LISTENING — SPEAK NOW" if show_mic_bar else "YOU SAID")
                self._dict_var.set(dictation_text if dictation_text else "Listening…")
                if not self._dict_box.winfo_ismapped():
                    self._dict_box.pack(fill="x", pady=(6, 2), before=self._reply_lbl)
                if show_mic_bar and not self._mic_bar.winfo_ismapped():
                    self._mic_bar.pack(fill="x", pady=(3, 1))
                elif not show_mic_bar and self._mic_bar.winfo_ismapped():
                    self._mic_bar.pack_forget()
            else:
                if self._dict_box.winfo_ismapped():
                    self._dict_box.pack_forget()

        clean = reply_text.strip()
        self.last_reply = clean
        self._reply_var.set(clean[:320] + "…" if len(clean) > 323 else clean)
        self._bubble_hide_at = time.monotonic() + duration
        try:
            self.bubble.deiconify()
            self._position_bubble()
        except Exception:
            pass

    # --- Natural Immediate Voice Interaction, Hands-Free Wake Word, Barge-In & Continuous Multi-Turn Flow ---
    def _on_wake_word_detected(self, remainder: str = "") -> None:
        """Triggered hands-free when the local wake-word detector hears 'Hello RAINA' (even when unfocused!)."""
        if not self.running or self.is_listening or self.is_generating:
            return
        if self._summon_win is not None:
            self.show_from_tray()
        if self.current_action == "sleep":
            self.current_action = "stand"
            if self.manual_pose == "sleep":
                self.manual_pose = None

        self.conversation_active = True
        self._transient_state = None
        prof = self.db.get_user_profile()
        uname = prof["display_name"] if prof["display_name"] != "Guest" else ""
        self.db.record_activity("voice", "wake_word", f"Hands-free wake ('{remainder[:60] or 'Hello RAINA'}')", "ok")

        # Lift visual avatar & bubble without stealing keyboard focus from the user's active window!
        try:
            self.root.deiconify()
            self.root.lift()
            self.bubble.deiconify()
            self.bubble.lift()
        except Exception:
            pass

        clean_rem = remainder.strip()
        if clean_rem:
            self.voice.set_state("listening")
            self._draw_scene()
            self.handle_user_instruction(clean_rem)
            return

        # User said "Hello RAINA" -> immediate visual feedback + crisp natural acknowledgment -> start listening!
        ack_txt = f"Hi {uname}! I'm listening." if uname else "Hi! I'm listening."
        self.voice.set_state("listening")
        self.show_bubble(ack_txt, dictation_text="", show_mic_bar=True, duration=18.0)
        self._draw_scene()

        if not self.quiet_mode and bool(self.db.get_setting("voice.auto_speak", True)):
            short_spoken = f"Hi {uname}, go ahead." if uname else "Hi, go ahead."
            queued = self.voice.enqueue_sentence(
                short_spoken,
                on_all_done=lambda: self.root.after(
                    25, lambda: self._start_listening(is_followup=False, include_preroll=0.12)
                ),
                override_speed=1.10,
                override_personality="Natural Conversation",
            )
            if not queued:
                self._start_listening(is_followup=False, include_preroll=0.18)
        else:
            self._start_listening(is_followup=False, include_preroll=0.18)

    def interrupt_now(self) -> None:
        self.conversation_active = False
        self.bridge.cancel_active_inference()
        self.voice.interrupt("User interrupted RAINA")
        self.is_generating = False
        self.is_executing = False
        self.set_transient_visual_state("interrupted", duration=1.5)
        self.show_bubble("Interrupted. Say 'Hello RAINA' or left-click me anytime.", dictation_text="", duration=5.0)

    def trigger_voice_interaction(self) -> None:
        """Left-click handler: immediately activates microphone (or interrupts speech to listen right away!)."""
        if self.current_action == "sleep":
            self.current_action = "stand"
            if self.manual_pose == "sleep":
                self.manual_pose = None
            self.voice.set_state("idle")

        # Barge-in & immediate redirection if currently speaking or thinking!
        if self.voice.get_state() == "speaking" or self.is_generating:
            self.bridge.cancel_active_inference()
            self.voice.interrupt("User barge-in redirection")
            self.is_generating = False
            self.set_transient_visual_state("interrupted", duration=0.35)
            self.conversation_active = True
            self.root.after(25, lambda: self._start_listening(is_followup=False, include_preroll=0.20))
            return

        # Clicking while already listening finishes the capture immediately
        if self.is_listening:
            self.voice.recognizer.stop_recording()
            return

        # Immediate microphone activation (<10ms via warm persistent audio hub!)
        self.conversation_active = True
        self._start_listening(is_followup=False, include_preroll=0.18)

    def _start_listening(self, is_followup: bool = False, include_preroll: float = 0.18) -> None:
        if self.is_listening or not self.running:
            return
        stt_ok, detail = self.voice.recognizer.is_available()
        if not stt_ok:
            self.conversation_active = False
            self.set_transient_visual_state("error", duration=3.0)
            self.show_bubble(f"{detail}. Right-click me to select a microphone or type in Settings!", dictation_text="", duration=8.0)
            return

        self.is_listening = True
        self._transient_state = None
        self.voice.set_state("listening")
        prompt_msg = "Listening for your follow-up…" if is_followup else "Listening…"
        self.show_bubble(prompt_msg, dictation_text="", show_mic_bar=True, duration=25.0)

        def _worker() -> None:
            try:
                transcript = self.voice.recognizer.listen_once(
                    on_level=lambda lvl: setattr(self, "mic_level", lvl),
                    on_partial=lambda p: self.root.after(
                        0, lambda pt=p: self.show_bubble("Listening…", dictation_text=pt, show_mic_bar=True, duration=25.0)
                    ),
                    silence_seconds=0.72,
                    initial_wait_seconds=4.6 if is_followup else 5.8,
                    include_preroll_seconds=max(include_preroll, 0.35),
                )
                self.is_listening = False
                self.mic_level = 0.0
                self.voice.set_state("idle")
                if transcript:
                    # If user repeated "Hello RAINA" mid-session without extra text, keep listening naturally!
                    ww_cfg = str(self.db.get_setting("voice.wake_word", "Hello RAINA") or "Hello RAINA")
                    is_ww, rem = match_wake_phrase(transcript, ww_cfg)
                    effective = rem if (is_ww and rem) else transcript
                    if is_ww and not rem:
                        self.root.after(20, lambda: self._start_listening(is_followup=False, include_preroll=0.10))
                        return
                    self.db.record_activity("voice", "dictation", f'"{effective[:90]}"', "ok")
                    self.root.after(0, lambda t=effective: self.handle_user_instruction(t))
                else:
                    # Conversation naturally ended -> return cleanly to standby wake-word mode!
                    self.conversation_active = False
                    if not is_followup:
                        self.root.after(0, lambda: self.show_bubble("Standing by—say 'Hello RAINA' or left-click me anytime.", dictation_text="", duration=4.0))
                    else:
                        self.root.after(0, lambda: self.show_bubble("Standing by—say 'Hello RAINA' whenever you need me.", dictation_text="", duration=3.0))
            except Exception as exc:
                self.is_listening = False
                self.mic_level = 0.0
                self.conversation_active = False
                self.root.after(0, lambda e=str(exc): (self.set_transient_visual_state("error", 3.0), self.show_bubble(f"Microphone error: {e}", dictation_text="", duration=7.0)))

        threading.Thread(target=_worker, daemon=True).start()

    # --- Voice Commands for Conversational Styles, Poses, Appearance & Session Control ---
    def _try_voice_setting(self, text: str) -> str | None:
        low = text.strip().lower().rstrip(".!?")

        # End conversation politely
        if low in ("stop listening", "that's all", "thats all", "thank you raina", "thanks raina", "pause conversation"):
            self.conversation_active = False
            return "Anytime! Left-click me whenever you want to talk again."

        # Switch among the 8 Conversational Response Styles by voice!
        style_voice_map = {
            "natural conversation": "Natural Conversation",
            "natural mode": "Natural Conversation",
            "casual mode": "Natural Conversation",
            "teaching mode": "Teaching Mode",
            "teacher mode": "Teaching Mode",
            "technical mode": "Technical Mode",
            "coding mode": "Technical Mode",
            "professional mode": "Professional Mode",
            "task execution mode": "Task Execution Mode",
            "task mode": "Task Execution Mode",
            "learning mode": "Learning Mode",
            "study mode": "Learning Mode",
            "creative mode": "Creative Mode",
            "brief mode": "Brief Mode",
            "short mode": "Brief Mode",
        }
        for phrase, style_name in style_voice_map.items():
            if phrase in low:
                self.db.update_settings({"response.style": style_name, "response.auto_style": False})
                return f"Switched to {style_name}."

        if "auto style" in low or "automatic style" in low or "automatic mode" in low:
            self.db.set_setting("response.auto_style", True)
            return "Automatic response style selection is back on."

        # Poses & desktop movement
        if any(p in low for p in ("sit down", "take a seat", "have a seat", "sit here", "please sit")):
            self.set_manual_pose("sit")
            return "Sitting right here."
        if any(p in low for p in ("stand up", "stand straight", "stop sitting")):
            self.set_manual_pose("stand")
            return "Standing up and ready."
        if any(p in low for p in ("go to sleep", "take a nap", "sleep now", "time for bed", "good night")):
            self.conversation_active = False
            self.set_manual_pose("sleep")
            return "Good night. Left-click me whenever you need me."
        if any(p in low for p in ("wake up", "get up", "resume schedule")):
            self.set_manual_pose(None)
            act, dur = choose_timed_action(datetime.now().hour, walk_enabled=self.walk_enabled)
            self.current_action = "stand" if act == "sleep" else act
            self.action_until = time.monotonic() + dur
            return "I'm awake and ready."
        if any(p in low for p in ("stop walking", "stay still", "stay here", "don't walk", "stand still")):
            self.walk_enabled = False
            self.manual_pose = "stand"
            self.current_action = "stand"
            self.db.set_setting("robot.walk_enabled", False)
            return "Okay, I'll stay right here."
        if any(p in low for p in ("start walking", "walk around", "keep walking", "you can walk")):
            self.walk_enabled = True
            self.manual_pose = None
            self.current_action = "walk"
            self.action_until = time.monotonic() + random.uniform(6.0, 11.0)
            self.db.set_setting("robot.walk_enabled", True)
            return "Sure, I'll walk around your desktop."

        if any(p in low for p in ("speak faster", "talk faster")):
            cur = float(self.db.get_setting("voice.speech_speed", 1.0))
            self.db.set_setting("voice.speech_speed", min(1.8, round(cur + 0.2, 1)))
            return "Got it, speaking a little faster now."
        if any(p in low for p in ("speak slower", "talk slower")):
            cur = float(self.db.get_setting("voice.speech_speed", 1.0))
            self.db.set_setting("voice.speech_speed", max(0.6, round(cur - 0.2, 1)))
            return "Sure, I'll speak a little more slowly."
        if "normal speed" in low:
            self.db.set_setting("voice.speech_speed", 1.0)
            return "Back to my normal speaking pace."

        if any(p in low for p in ("be bigger", "grow bigger", "make yourself bigger", "get bigger")):
            self.resize_robot(min(260, self.robot_size + 32))
            return "Made myself a bit bigger."
        if any(p in low for p in ("be smaller", "get smaller", "make yourself smaller", "shrink")):
            self.resize_robot(max(125, self.robot_size - 32))
            return "Made myself a bit smaller."

        # Robot avatar switching (100% RAINA names)
        if any(w in low for w in ("switch to", "change robot", "use robot")):
            for phrase, fid, label in (
                ("classic", "raina_classic", "RAINA Classic"),
                ("hover", "astra_hover_pod", "RAINA Hover-Pod"),
                ("pod", "astra_hover_pod", "RAINA Hover-Pod"),
                ("bipedal", "aero_bipedal", "RAINA Bipedal"),
                ("analyst", "cyber_analyst", "RAINA Cyber-Analyst"),
            ):
                if phrase in low:
                    self.update_appearance(robot_format=fid)
                    return f"Switched my appearance to {label}."

        color_cmds = {
            "blue": ("#2979ff", 220), "cyan": ("#00e5ff", 180), "green": ("#00e676", 140),
            "emerald": ("#00e676", 140), "gold": ("#ffab00", 40), "yellow": ("#ffab00", 40),
            "red": ("#ff1744", 0), "crimson": ("#ff1744", 0), "purple": ("#d500f9", 280),
            "violet": ("#d500f9", 280), "pink": ("#ff4081", 330), "original": ("original", 0),
        }
        if any(w in low for w in ("change color", "change your color", "turn color", "switch color", "set color", "change theme", "set theme")):
            for cname, (hx, hv) in color_cmds.items():
                if cname in low:
                    self.reload_avatar(hue_shift=hv, accent_color=hx)
                    return f"Updated my color theme to {cname}."

        if "open settings" in low or "show settings" in low:
            self.open_settings_panel()
            return "Opened my Settings panel."

        if any(p in low for p in ("hide yourself", "go to tray")):
            self.conversation_active = False
            self.root.after(1800, self.hide_to_tray)
            return "I'll wait in the tray until you summon me."

        if any(p in low for p in ("start with windows", "enable auto start", "enable autostart")):
            self.bridge.set_autostart(True)
            self.db.set_setting("robot.startup_enabled", True)
            return "Enabled automatic startup with Windows."
        if any(p in low for p in ("don't start with windows", "disable auto start", "disable autostart")):
            self.bridge.set_autostart(False)
            self.db.set_setting("robot.startup_enabled", False)
            return "Removed RAINA from Windows startup."

        if any(p in low for p in ("shut down raina", "goodbye raina", "exit raina", "close raina")):
            self.conversation_active = False
            self.root.after(2200, self.quit_app)
            return "Goodbye! Call me anytime."

        return None

    def handle_user_instruction(self, text: str) -> None:
        v_reply = self._try_voice_setting(text)
        if v_reply is not None:
            self.show_bubble(v_reply, dictation_text=text, duration=9.0)
            self._speak_and_continue_if_active(v_reply, RESPONSE_STYLES and "Natural Conversation")
            return

        # Execute supported local computer tasks in the `executing` visual state!
        self.is_executing = True
        self.voice.set_state("executing")
        self._draw_scene()
        try:
            direct = self.bridge.try_direct_os_command(text)
        except Exception as exc:
            self.is_executing = False
            self.set_transient_visual_state("error", duration=3.0)
            self.show_bubble(f"Task error: {exc}", dictation_text=text, duration=9.0)
            return
        self.is_executing = False

        if direct is not None:
            self.voice.set_state("idle")
            self.show_bubble(direct, dictation_text=text, duration=12.0)
            self._speak_and_continue_if_active(direct, "Task Execution Mode")
            return

        # Local Llama reasoning (`thinking` -> `speaking` -> optional continuous `listening`)
        self.is_generating = True
        self.voice.set_state("thinking")
        self.show_bubble("Thinking…", dictation_text=text, duration=25.0)

        def _after_reply() -> None:
            if (
                self.running
                and not self.voice.is_interrupted()
                and self.conversation_active
                and bool(self.db.get_setting("voice.continuous_session", True))
            ):
                self.root.after(140, lambda: self._start_listening(is_followup=True, include_preroll=0.12))

        def _worker() -> None:
            sent_buf = ""
            full_txt = ""
            spoke = False
            barge_stop = threading.Event()
            threading.Thread(
                target=self.voice.recognizer.monitor_for_barge_in_onset,
                args=(barge_stop, lambda: self.root.after(0, self._on_live_voice_barge_in)),
                daemon=True,
            ).start()
            try:
                def _on_delta(piece: str) -> None:
                    nonlocal sent_buf, full_txt, spoke
                    full_txt += piece
                    sent_buf += piece
                    self.root.after(0, lambda cur=full_txt: self.show_bubble(cur, dictation_text=text, duration=18.0))
                    parts = SENTENCE_SPLIT_RE.split(sent_buf)
                    if len(parts) > 1:
                        for s_part in parts[:-1]:
                            if s_part.strip() and not self.quiet_mode:
                                self.voice.enqueue_sentence(
                                    s_part.strip(),
                                    override_personality=self.bridge.last_active_style,
                                )
                                spoke = True
                        sent_buf = parts[-1]

                final = self.bridge.stream_llama_cpp(text, on_delta=_on_delta)
                if final:
                    self.root.after(0, lambda c=final: self.show_bubble(c, dictation_text=text, duration=15.0))
                if not self.voice.is_interrupted() and not self.quiet_mode:
                    tail = sent_buf.strip() if spoke else final
                    if tail:
                        self.voice.enqueue_sentence(
                            tail,
                            on_all_done=lambda: (barge_stop.set(), _after_reply()),
                            override_personality=self.bridge.last_active_style,
                        )
                    else:
                        barge_stop.set()
                        self.voice.set_state("idle")
                        _after_reply()
                else:
                    barge_stop.set()
            except Exception as exc:
                barge_stop.set()
                self.root.after(0, lambda e=str(exc): (self.set_transient_visual_state("error", 3.0), self.show_bubble(f"Engine error: {e}", duration=8.0)))
            finally:
                self.is_generating = False
                if self.voice.get_state() == "thinking":
                    self.voice.set_state("idle")

        threading.Thread(target=_worker, daemon=True).start()

    def _speak_and_continue_if_active(self, text: str, style_name: str = "Natural Conversation") -> None:
        if self.quiet_mode:
            return
        barge_stop = threading.Event()
        threading.Thread(
            target=self.voice.recognizer.monitor_for_barge_in_onset,
            args=(barge_stop, lambda: self.root.after(0, self._on_live_voice_barge_in)),
            daemon=True,
        ).start()

        def _done() -> None:
            barge_stop.set()
            if (
                self.running
                and not self.voice.is_interrupted()
                and self.conversation_active
                and bool(self.db.get_setting("voice.continuous_session", True))
            ):
                self.root.after(140, lambda: self._start_listening(is_followup=True, include_preroll=0.12))

        self.voice.enqueue_sentence(text, on_all_done=_done, override_personality=style_name)

    def _on_live_voice_barge_in(self) -> None:
        """Immediate acoustic barge-in: stops speech/inference in <15ms and captures interrupting words via pre-roll!"""
        self.bridge.cancel_active_inference()
        self.voice.interrupt("Live voice barge-in")
        self.is_generating = False
        self.conversation_active = True
        self.set_transient_visual_state("interrupted", duration=0.25)
        self.root.after(20, lambda: self._start_listening(is_followup=False, include_preroll=0.45))

    def _dash_and_search_launch(self, app_name: str) -> None:
        tx = float(max(24, min(self.sw - self.win_w - 24, int(self.sw * 0.42 - self.win_w / 2))))
        ty = float(max(24, self.sh - self.win_h - 44))
        dist = math.hypot(tx - self.pos_x, ty - self.pos_y)
        self._nav_speed = max(28.0, min(68.0, dist / 11.0))
        done_ev = threading.Event()
        self._nav_done_event = done_ev
        self._nav_target = (tx, ty)
        self.show_bubble(f"Executing: Launching {app_name}…", duration=6.0)

        def _launch_after_dash() -> None:
            done_ev.wait(timeout=0.75)
            self.bridge.search_bar_launch(app_name)

        threading.Thread(target=_launch_after_dash, daemon=True).start()

    # --- System Tray (`pystray`) + Sleek Summon Pill ---
    def _start_tray(self) -> None:
        def _run() -> None:
            try:
                import pystray

                icon_img = Image.open(self.head_png).convert("RGBA") if self.head_png.is_file() else Image.new("RGBA", (64, 64), (34, 211, 238, 255))
                menu = pystray.Menu(
                    pystray.MenuItem("Show RAINA", lambda: self.root.after(0, self.show_from_tray)),
                    pystray.MenuItem("Talk to RAINA", lambda: self.root.after(0, self.trigger_voice_interaction)),
                    pystray.MenuItem("Settings Panel", lambda: self.root.after(0, self.open_settings_panel)),
                    pystray.MenuItem("Exit RAINA", lambda: self.root.after(0, self.quit_app)),
                )
                self._tray_icon = pystray.Icon("RAINA", icon_img, "RAINA — Offline Desktop AI Companion", menu)
                self._tray_icon.run()
            except Exception:
                pass

        threading.Thread(target=_run, daemon=True).start()

    def hide_to_tray(self) -> None:
        self.root.withdraw()
        self.bubble.withdraw()
        if self._summon_win is not None:
            try:
                self._summon_win.destroy()
            except Exception:
                pass
        summon = tk.Toplevel(self.root)
        summon.overrideredirect(True)
        summon.attributes("-topmost", True)
        summon.configure(bg=self._ui_accent_hex())
        summon.geometry(f"134x32+{self.sw - 152}+{self.sh - 86}")
        self._summon_win = summon

        btn = tk.Button(
            summon, text="● Summon RAINA", command=self.show_from_tray,
            bg="#060d19", fg=self._ui_accent_hex(), relief="flat", font=("Segoe UI", 8, "bold"), cursor="hand2"
        )
        btn.pack(fill="both", expand=True, padx=1, pady=1)

    def show_from_tray(self) -> None:
        if self._summon_win is not None:
            try:
                self._summon_win.destroy()
            except Exception:
                pass
            self._summon_win = None
        self.root.deiconify()
        self.root.lift()
        self.show_bubble("I'm here! Left-click me to talk · Right-click for Settings.", duration=5.0)

    # --- 30 FPS Smooth Animation Loop (7 Visual States + Reminders + Walking) ---
    def _tick(self) -> None:
        if not self.running:
            return
        now = time.monotonic()
        vis_state = self.current_visual_state()
        busy = vis_state in ("listening", "thinking", "speaking", "executing") or self._dragging_now

        if not busy:
            if now >= self._next_reminder_check:
                self._next_reminder_check = now + 3.0
                try:
                    due = self.db.check_due_reminders()
                    if due:
                        msg = due[0].get("content") or due[0].get("title") or "Your timer is done."
                        self.current_action = "stand"
                        self.show_bubble(f"⏰ Reminder: {msg}", dictation_text="", duration=14.0)
                        if not self.quiet_mode:
                            self.voice.enqueue_sentence(f"Reminder. {msg}")
                except Exception:
                    pass

            if self.manual_pose is not None:
                self.current_action = self.manual_pose
            elif now >= self.action_until:
                self.current_action, dur = choose_timed_action(datetime.now().hour, self.walk_enabled)
                self.action_until = now + dur
                if self.current_action == "walk" and random.random() < 0.4:
                    self.facing *= -1

        is_dashing = self._nav_target is not None and not self._dragging_now
        is_walking = is_dashing or ((not busy) and self.walk_enabled and self.current_action == "walk")
        is_sleeping = (not busy) and (not is_dashing) and self.current_action == "sleep"

        if is_dashing and self._nav_target is not None:
            tx, ty = self._nav_target
            dx, dy = tx - self.pos_x, ty - self.pos_y
            dist = math.hypot(dx, dy)
            if abs(dx) > 2:
                self.facing = 1 if dx >= 0 else -1
            if dist <= self._nav_speed + 4.0:
                self.pos_x, self.pos_y = tx, ty
                self._nav_target = None
                if self._nav_done_event is not None:
                    self._nav_done_event.set()
                    self._nav_done_event = None
            else:
                self.pos_x += (dx / dist) * self._nav_speed
                self.pos_y += (dy / dist) * self._nav_speed
            self.root.geometry(f"+{int(self.pos_x)}+{int(self.pos_y)}")
            self._position_bubble()
        elif is_walking:
            self.pos_x += self.facing * self.walk_speed
            if self.pos_x <= 20:
                self.pos_x = 20.0
                self.facing = 1
            elif self.pos_x >= self.sw - self.win_w - 20:
                self.pos_x = float(self.sw - self.win_w - 20)
                self.facing = -1
            self.root.geometry(f"+{int(self.pos_x)}+{int(self.pos_y)}")
            self._position_bubble()

        if not busy and now > self._bubble_hide_at:
            try:
                if self.bubble.state() != "withdrawn":
                    self.bubble.withdraw()
            except Exception:
                pass

        if self.is_listening and self._mic_bar.winfo_ismapped():
            self._mic_bar.delete("all")
            bw = max(8, int(260 * min(1.0, max(0.04, self.mic_level))))
            self._mic_bar.create_rectangle(0, 0, bw, 5, fill=CYAN_SOFT, outline="")

        self.phase += 0.13 if busy else (0.032 if is_sleeping else 0.055)
        self.step_phase = (self.step_phase + (0.48 if is_dashing else 0.24)) if is_walking else 0.0
        self._draw_scene()

        if self._tick_job is not None:
            try:
                self.root.after_cancel(self._tick_job)
            except Exception:
                pass
        if self.running:
            self._tick_job = self.root.after(33, self._tick)

    def _draw_scene(self) -> None:
        vis_state = self.current_visual_state()
        is_thinking = vis_state == "thinking" or (vis_state == "idle" and self.current_action == "think")
        is_speaking = vis_state == "speaking"
        is_listening = vis_state == "listening"
        is_executing = vis_state == "executing"
        is_interrupted = vis_state == "interrupted"
        is_error = vis_state == "error"
        is_dashing = self._nav_target is not None and not self._dragging_now
        busy = is_listening or is_thinking or is_speaking or is_executing or self._dragging_now
        is_walking = is_dashing or ((not busy) and self.walk_enabled and self.current_action == "walk")
        is_sleeping = (not busy) and (not is_dashing) and self.current_action == "sleep"
        is_sitting = (not busy) and (not is_dashing) and self.current_action == "sit"

        ui_accent = self._ui_accent_hex()
        target_accent = ui_accent if (vis_state == "idle" and not is_sleeping) else STATE_COLORS.get(
            "sleeping" if is_sleeping else vis_state, ui_accent
        )
        # Smooth color transition between states (Section 8)
        self._rendered_accent = _lerp_hex(self._rendered_accent, target_accent, 0.22)
        accent = self._rendered_accent

        c = self.canvas
        c.delete("all")
        cx = self.win_w / 2
        foot_y = self.win_h - 11

        # Motion speed trails when walking or dashing
        if is_walking:
            trail_dir = -self.facing
            for i in range(4 if is_dashing else 3):
                y_line = foot_y - 5 - i * 8
                x0 = cx + trail_dir * (18 + i * 8)
                x1 = x0 + trail_dir * ((38 if is_dashing else 26) - i * 5 + math.sin(self.step_phase + i) * 6)
                c.create_line(x0, y_line, x1, y_line, fill=accent, width=2 if i <= 1 else 1)

        # State-specific halo & visual indicators (Listening sonar, Executing orbit, Interrupted/Error pulse)
        halo_scale = 0.22 if is_sleeping else (0.25 if is_sitting else 0.28)
        halo_w = self.robot_size * (halo_scale + 0.03 * math.sin(self.phase * 1.4) + self.mic_level * 0.12)
        c.create_oval(cx - halo_w, foot_y - 5, cx + halo_w, foot_y + 5, outline=accent, width=2)
        c.create_oval(cx - halo_w * 0.52, foot_y - 2, cx + halo_w * 0.52, foot_y + 2, fill=accent, outline="")

        if is_listening:
            sonar = (self.phase * 0.45) % 1.0
            sr_w = halo_w * (1.0 + sonar * 0.65)
            c.create_oval(cx - sr_w, foot_y - 8, cx + sr_w, foot_y + 8, outline=CYAN_SOFT, width=1)
        elif is_executing:
            ang = int((self.phase * 120) % 360)
            r_ex = self.robot_size * 0.38
            c.create_arc(cx - r_ex, self.win_h * 0.47 - r_ex, cx + r_ex, self.win_h * 0.47 + r_ex, start=ang, extent=110, style="arc", outline="#fbbf24", width=3)
            c.create_arc(cx - r_ex, self.win_h * 0.47 - r_ex, cx + r_ex, self.win_h * 0.47 + r_ex, start=(ang + 180) % 360, extent=110, style="arc", outline="#60a5fa", width=3)
        elif is_interrupted or is_error:
            pulse_r = self.robot_size * (0.36 + 0.04 * abs(math.sin(self.phase * 3.0)))
            c.create_oval(cx - pulse_r, self.win_h * 0.47 - pulse_r, cx + pulse_r, self.win_h * 0.47 + pulse_r, outline=accent, width=2)

        if is_dashing:
            frames = self._walk_right if self.facing >= 0 else self._walk_left
            sprite = frames[int(self.step_phase * 1.55) % len(frames)]
            target_y = -abs(math.sin(self.step_phase * 1.55 * math.pi / 2.0)) * 7.0
        elif is_thinking:
            sprite = self._poses["think"]
            target_y = math.sin(self.phase * 0.85) * 1.8
        elif is_speaking and int(self.phase * 4.2) % 2 == 0:
            sprite = self._poses["speak"]
            target_y = math.sin(self.phase * 1.5) * 2.5
        elif is_listening or is_speaking or is_executing:
            sprite = self._poses["stand"]
            target_y = math.sin(self.phase) * (2.4 + self.mic_level * 3.2)
        elif is_walking:
            frames = self._walk_right if self.facing >= 0 else self._walk_left
            sprite = frames[int(self.step_phase * 1.35) % len(frames)]
            target_y = -abs(math.sin(self.step_phase * 1.35 * math.pi / 2.0)) * 5.2
        elif is_sleeping:
            sprite = self._poses["sleep"]
            target_y = math.sin(self.phase * 0.75) * 1.6 + 5.0
        elif (self.phase % 7.5) > 7.22:
            sprite = self._poses["blink"]
            target_y = math.sin(self.phase * 0.8) * 2.0
        elif is_sitting:
            sprite = self._poses["sit"]
            target_y = math.sin(self.phase * 0.8) * 1.5 + 4.5
        else:
            sprite = self._poses["stand"]
            target_y = math.sin(self.phase) * 2.2

        self._smooth_y += (target_y - self._smooth_y) * 0.35
        self._active_sprite_ref = sprite
        c.create_image(cx, self.win_h * 0.47 + self._smooth_y, image=sprite)

        if is_sleeping:
            for k, ch in enumerate(("z", "Z", "z")):
                t = (self.phase * 0.35 + k * 0.95) % 2.8
                zx = cx + 26 + k * 11 + math.sin(t * 2.2) * 5
                zy = self.win_h * 0.24 - t * 14
                c.create_text(zx, zy, text=ch, fill="#7dd3fc", font=("Segoe UI", 9 + k, "bold"))
        elif is_thinking:
            for k in range(3):
                bob = math.sin(self.phase * 1.8 - k * 0.9) * 3.0
                c.create_oval(cx + 36 + k * 9 - 2, self.win_h * 0.16 + bob - 2, cx + 36 + k * 9 + 2, self.win_h * 0.16 + bob + 2, fill="#a5b4fc", outline="")

        wave_map = {
            "listening": "◉",
            "thinking": "◌",
            "speaking": "◈",
            "executing": "⚙",
            "interrupted": "⏸",
            "error": "⚠",
        }
        wave = wave_map.get(vis_state, "☾" if is_sleeping else "●")
        self._wave_lbl.config(text=wave, fg=accent)
        clock_str = datetime.now().strftime("%I:%M %p").lstrip("0")
        state_title = vis_state.upper() if vis_state != "idle" else (
            "WALKING" if is_walking else ("SLEEPING" if is_sleeping else ("SITTING" if is_sitting else "IDLE"))
        )
        u_disp = self.db.get_user_profile().get("display_name", "Guest")
        self._state_lbl.config(text=f"{state_title} · {u_disp} · {clock_str}", fg=accent)

    def quit_app(self) -> None:
        self.running = False
        self.conversation_active = False
        if self._tick_job is not None:
            try:
                self.root.after_cancel(self._tick_job)
            except Exception:
                pass
            self._tick_job = None
        self.mobile_server.stop()
        self.bridge.shutdown()
        self.voice.shutdown()
        if self._settings_panel is not None:
            self._settings_panel.close()
        if self._tray_icon is not None:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
        self.db.close()
        try:
            self.root.destroy()
        except Exception:
            pass

    def run(self) -> None:
        self.root.mainloop()

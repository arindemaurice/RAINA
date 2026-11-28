"""RAINA Unified Local AI (`llama.cpp` + Rust `raina-agent.exe`) & Full Windows Device Control Bridge.

Author: Arinde Maurice
Combines 100% of updated RYNA v1.0.0 (`assistant-repo`) Windows capabilities, slash commands,
persistent memories, timers/reminders, and `[ACTION: tool_name({...})]` execution WITH RAINA's
100% local `llama.cpp` GGUF engine, offline BM25 RAG, and Rust Stage 3 verified task agent.
Strictly ZERO external cloud AI APIs.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time
from typing import Any, Callable

from apps.desktop_companion.computer_control import RainaComputerController, safe_calculate
from apps.desktop_companion.database_store import RainaDatabase
from apps.desktop_companion.runtime_paths import BUNDLE_ROOT, RUNTIME_ROOT, is_autostart_enabled, set_autostart
from apps.desktop_companion.voice_engine import PERSONALITY_PROSODY, RainaVoiceManager

EFFORT_PROFILES: dict[str, tuple[int, float, str]] = {
    "faster": (90, 0.25, "Respond ultra-concisely in 1 to 2 direct sentences."),
    "balanced": (180, 0.35, "Keep spoken replies clear, practical, and well-structured."),
    "genius": (340, 0.42, "Reason thoroughly step-by-step for maximum analytical intelligence before concluding."),
}

ACTION_TAG_RE = re.compile(r"\[ACTION:\s*([a-zA-Z0-9_]+)\s*\((\{.*?\})?\)\s*\]", re.IGNORECASE | re.DOTALL)


class RainaSystemBridge:
    def __init__(self, project_root: Path, db: RainaDatabase, voice: RainaVoiceManager) -> None:
        self.project_root = project_root
        self.db = db
        self.voice = voice
        self.computer = RainaComputerController(project_root, db)
        self._active_llama_proc: subprocess.Popen[bytes] | None = None
        self._proc_lock = threading.Lock()
        self.physical_launcher: Callable[[str], None] | None = None
        self._rag_chunks: list[tuple[str, str, dict[str, int]]] = []
        self._rag_df: dict[str, int] = {}

    def _search_roots(self) -> list[Path]:
        roots: list[Path] = []
        for r in (self.project_root, RUNTIME_ROOT, BUNDLE_ROOT):
            if r not in roots:
                roots.append(r)
        return roots

    # --- Local GGUF & llama.cpp Discovery (Source + Frozen Standalone) ---
    def list_local_gguf_models(self) -> list[Path]:
        seen: set[str] = set()
        found: list[Path] = []
        for base in self._search_roots():
            models_dir = base / "models" / "installed"
            if models_dir.is_dir():
                for p in models_dir.glob("*.gguf"):
                    if p.name not in seen:
                        seen.add(p.name)
                        found.append(p)
        return sorted(found, key=lambda p: p.stat().st_size, reverse=True)

    def active_gguf_path(self) -> Path | None:
        models = self.list_local_gguf_models()
        if not models:
            return None
        chosen_cfg = str(self.db.get_setting("ai.local_gguf", "auto")).strip()
        if chosen_cfg and chosen_cfg != "auto":
            for m in models:
                if m.name == chosen_cfg or str(m) == chosen_cfg:
                    return m
        return models[0]

    def llama_completion_bin(self) -> Path | None:
        for base in self._search_roots():
            for name in ("llama-completion.exe", "llama-cli.exe"):
                cand = base / "ai" / "llama_cpp" / "bin" / name
                if cand.is_file():
                    return cand
        return None

    def _find_rust_bin(self, exe_name: str) -> Path | None:
        for base in self._search_roots():
            for sub in (base / "target" / "release" / exe_name, base / "bin" / exe_name, base / exe_name):
                if sub.is_file():
                    return sub
        return None

    def cancel_active_inference(self) -> None:
        with self._proc_lock:
            p = self._active_llama_proc
            self._active_llama_proc = None
        if p is not None and p.poll() is None:
            try:
                p.kill()
            except Exception:
                pass

    # --- Telemetry, Autostart & Convenience Wrappers ---
    def sample_live_telemetry(self, include_cpu: bool = False) -> dict[str, Any]:
        return self.computer.sample_telemetry(include_cpu=include_cpu)

    def is_autostart_enabled(self) -> bool:
        return is_autostart_enabled()

    def set_autostart(self, enabled: bool) -> None:
        set_autostart(self.project_root, enabled)

    def search_bar_launch(self, app_name: str) -> dict[str, Any]:
        return self.computer.search_bar_launch(app_name)

    def volume_control(self, action: str, steps: int = 5) -> None:
        self.computer.volume_control(action, steps)

    def computer_shortcut(self, action: str) -> None:
        self.computer.computer_shortcut(action)

    def cancel_shutdown(self) -> str:
        msg = self.computer.cancel_power_action()
        self.db.record_activity("system", "power_cancel", msg, "ok")
        return msg

    def read_screen_offline_ocr(self) -> str:
        msg = self.computer.ocr_screen()
        self.db.record_activity("vision", "screen_ocr", msg[:140], "ok")
        return msg

    # --- Slash Commands + Full RYNA 20-Action Natural Router + Rust Stage 3 Agent ---
    def try_direct_os_command(self, instruction: str) -> str | None:
        raw = instruction.strip()
        if not raw:
            return None

        # 0. Slash commands (/calc, /time, /diag, /find, /read, /note, /window, /screen, /open)
        if raw.startswith("/"):
            parts = raw.split(" ", 1)
            cmd, arg = parts[0].lower(), (parts[1].strip() if len(parts) > 1 else "")
            try:
                if cmd == "/calc":
                    return f"{arg} = {safe_calculate(arg)}"
                if cmd == "/time":
                    now = datetime.now()
                    return f"It's {now.strftime('%I:%M %p').lstrip('0')} on {now.strftime('%A, %B %d, %Y')}."
                if cmd == "/diag":
                    return f"{self.computer.system_info_summary()} {self.computer.diagnose_issues()}"
                if cmd == "/find":
                    hits = self.computer.find_user_files(arg)
                    return f"Found {len(hits)} file(s): {', '.join(p.name for p in hits[:6])}." if hits else f"No files matching '{arg}'."
                if cmd == "/read":
                    p = Path(arg.strip("\"'"))
                    return p.read_text(encoding="utf-8", errors="replace")[:500] if p.is_file() else f"File not found: {arg}"
                if cmd == "/note":
                    self.db.create_note(arg[:48] or "Note", arg)
                    return f"Saved note: {arg[:80]}"
                if cmd == "/window":
                    return f"Active window: {self.computer.active_window_title() or 'Desktop'}"
                if cmd == "/screen":
                    cap = self.computer.capture_screen()
                    return f"Captured screen ({cap['width']}x{cap['height']}). Active window: {cap['active_window'] or 'Desktop'}."
                if cmd == "/open" and arg:
                    res = self.computer.launch_application(arg)
                    return f"Opening {res.get('app', arg)}."
            except Exception as exc:
                return f"Command notice: {exc}"

        stripped = re.sub(
            r"^(?:(?:hey\s+(?:raina|ryna)|raina|ryna|please|can you|could you|i want you to|go and|go ahead and)\s*,?\s*)+",
            "",
            raw,
            flags=re.IGNORECASE,
        ).strip()
        low = stripped.lower().rstrip(".!?")

        # 1. Rust Stage 3 Verified Multi-Step Autonomous Agent (`raina-agent.exe`)
        agent_exe = self._find_rust_bin("raina-agent.exe")
        if agent_exe and any(
            kw in low
            for kw in (
                "startup app", "unnecessary startup", "create project ", "scaffold project ",
                "organise folder ", "organize folder ", "quarantine file ", "check services",
                "find duplicates in ", "scan large files in ", "platform capabilities", "platform limit",
            )
        ):
            try:
                res = subprocess.run(
                    [str(agent_exe), "run", stripped],
                    cwd=str(self.project_root),
                    capture_output=True, text=True, timeout=15.0,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                for ln in res.stdout.splitlines():
                    if ln.startswith("Spoken Report :"):
                        report = ln.split(":", 1)[1].strip()
                        self.db.record_activity("agent", "stage3_verified_task", report[:160], "ok")
                        return report
            except Exception:
                pass

        # 2. Time / Date / Safe Math
        if re.search(r"\b(what time is it|current time|check time|what('s| is) the time|what('s| is) today'?s? date|tell me the time)\b", low):
            now = datetime.now()
            reply = f"It's {now.strftime('%I:%M %p').lstrip('0')} on {now.strftime('%A, %B %d, %Y')}."
            self.db.record_activity("tool", "current_time", reply, "ok")
            return reply

        m_math = re.match(r"^(?:calculate|compute|what(?:'s| is))\s+([0-9\.\+\-\*\/\(\)\s%]+)$", low)
        if m_math and any(op in m_math.group(1) for op in ("+", "-", "*", "/", "%")):
            try:
                ans = safe_calculate(m_math.group(1))
                return f"The answer is {ans}."
            except Exception:
                pass

        # 3. Battery, System Health & Technical Doctor
        if re.match(r"^(?:what(?:'s| is) )?(?:my |the )?battery(?: level| status| percentage| life)?$|^how much battery(?: do i have| is left)?$", low):
            bat = self.computer.battery_status()
            return str(bat.get("detail", "AC / Desktop Power"))

        if any(p in low for p in ("diagnose my computer", "system health", "system info", "check my computer", "hardware status", "pc specs", "how much ram", "how much disk")):
            summary = self.computer.system_info_summary()
            self.db.record_activity("hardware", "diagnostics", summary[:150], "ok")
            return summary

        if re.match(r"^(?:diagnose|analyze|check)\s+(?:errors?|logs?|issues?|problems?)$|^what went wrong$|^system doctor$", low):
            return self.computer.diagnose_issues()

        # 4. Screen OCR & Screenshot
        if re.match(r"^(?:read|scan|ocr)(?: all)?(?: the)?(?: text)? (?:on|from|in) (?:my |the )?screen$|^(?:read|scan|ocr) (?:my |the )?screen$", low):
            return self.read_screen_offline_ocr()

        if re.search(r"\b(take a screenshot|capture my screen|look at my screen|what'?s on my screen)\b", low):
            cap = self.computer.capture_screen()
            reply = f"Captured your screen ({cap['width']}x{cap['height']}). Active window is '{cap['active_window'] or 'Desktop'}'."
            self.db.record_activity("vision", "screen_capture", reply, "ok")
            return reply

        # 5. Timers & Reminders ("set a 5 minute timer", "remind me to ... in 10 minutes", "list my reminders")
        m_timer = re.match(r"^(?:set|start)\s+(?:a\s+)?(?:(\d+)\s*(seconds?|minutes?|hours?)\s+timer|timer\s+(?:for\s+)?(\d+)\s*(seconds?|minutes?|hours?))$", low)
        if m_timer:
            amt = int(m_timer.group(1) or m_timer.group(3))
            unit = (m_timer.group(2) or m_timer.group(4)).lower()
            if 1 <= amt <= 1000:
                sec = amt * (1 if unit.startswith("second") else 60 if unit.startswith("minute") else 3600)
                due_iso = (datetime.now(timezone.utc) + timedelta(seconds=sec)).isoformat()
                label = f"{amt}-{unit.rstrip('s')} timer"
                self.db.create_note(f"Timer: {label}", f"Your {label} is done.", remind_at=due_iso)
                reply = f"Timer set for {amt} {unit}."
                self.db.record_activity("system", "timer_set", reply, "ok")
                return reply

        m_rem_in = re.match(r"^remind me (?:to\s+)?(.+?)\s+in\s+(\d+)\s*(seconds?|minutes?|hours?)$", stripped, re.IGNORECASE)
        if m_rem_in:
            what, amt, unit = m_rem_in.group(1).strip(), int(m_rem_in.group(2)), m_rem_in.group(3).lower()
            if 1 <= amt <= 1000:
                sec = amt * (1 if unit.startswith("second") else 60 if unit.startswith("minute") else 3600)
                due_iso = (datetime.now(timezone.utc) + timedelta(seconds=sec)).isoformat()
                self.db.create_note(what[:60], what, remind_at=due_iso)
                reply = f"Okay, I'll remind you to {what} in {amt} {unit}."
                self.db.record_activity("system", "reminder_set", reply, "ok")
                return reply

        if re.match(r"^(?:list|show|what are)(?: all)?(?: my)? reminders$|^what reminders do i have$", low):
            active = [n for n in self.db.list_notes(limit=50) if n.get("remind_at") and not n.get("completed")]
            return "You have no active reminders." if not active else "Active reminders: " + "; ".join(n["title"] for n in active[:6]) + "."

        # 6. Safe Two-Step Power Control
        if re.match(r"^(?:cancel|stop|abort) (?:the )?(?:shutdown|restart|reboot|sign out)$", low):
            return self.cancel_shutdown()
        if re.match(r"^(?:confirm|yes,? confirm) (?:the )?shutdown$", low):
            return self.computer.confirm_power_action("shutdown")
        if re.match(r"^(?:confirm|yes,? confirm) (?:the )?(?:restart|reboot)$", low):
            return self.computer.confirm_power_action("restart")
        if re.match(r"^(?:confirm|yes,? confirm) (?:the )?(?:sign out|log out|log off)$", low):
            return self.computer.confirm_power_action("signout")
        if re.match(r"^(?:turn off|shut down|shutdown|power off)(?: my| the)? (?:computer|pc|laptop|windows)(?: now)?$", low):
            return self.computer.request_power_action("shutdown")
        if re.match(r"^(?:restart|reboot)(?: my| the)? (?:computer|pc|laptop|windows)(?: now)?$", low):
            return self.computer.request_power_action("restart")
        if re.match(r"^(?:sign out|log out|log off)(?: of windows| my computer| now)?$", low):
            return self.computer.request_power_action("signout")

        # 7. Persistent Memory ("remember that ...")
        m_mem = re.match(r"^(?:remember|don'?t forget|keep in mind)\s+(?:that\s+)?(.+)$", stripped, re.IGNORECASE)
        if m_mem:
            try:
                saved = self.db.add_memory("personal", m_mem.group(1).strip().rstrip(".!"))
                self.db.record_activity("memory", "memory_saved", saved["content"][:90], "ok")
                return f"Got it. I'll remember that: {saved['content']}."
            except Exception as exc:
                return f"Memory notice: {exc}"

        if re.match(r"^(?:what do you remember|list my memories|show memories)$", low):
            mems = self.db.retrieve_memories("", limit=6)
            return "No saved memories yet." if not mems else "I remember: " + "; ".join(m["content"] for m in mems) + "."

        # 8. Volume, Brightness, Desktop Shortcuts & Windows Settings
        m_vol_set = re.match(r"^(?:set |change |put )?(?:the )?(?:volume|sound)(?: level)?(?: to| at)?\s+(\d{1,3})\s*(?:%|percent)?$", low)
        if m_vol_set:
            lvl = max(0, min(100, int(m_vol_set.group(1))))
            self.computer.set_volume(lvl)
            return f"Volume set to about {lvl} percent."
        if "volume up" in low or "turn up volume" in low or "turn the volume up" in low:
            self.computer.volume_control("up", 5)
            return "Turned the volume up."
        if "volume down" in low or "turn down volume" in low or "turn the volume down" in low:
            self.computer.volume_control("down", 5)
            return "Turned the volume down."
        if re.match(r"^(?:mute|unmute)(?: (?:the|my))?(?: volume| sound| computer| pc| laptop)?$", low):
            self.computer.volume_control("mute", 1)
            return "Toggled audio mute."

        m_br_set = re.match(r"^(?:set |change |put )?(?:the )?(?:screen )?brightness(?: to| at)?\s+(\d{1,3})\s*(?:%|percent)?$", low)
        if m_br_set:
            try:
                self.computer.brightness_control("set", int(m_br_set.group(1)))
                return f"Screen brightness set to {m_br_set.group(1)} percent."
            except Exception as exc:
                return f"Brightness notice: {exc}"
        if any(p in low for p in ("brightness up", "increase brightness", "raise brightness", "brightness down", "decrease brightness", "dim screen")):
            mode = "up" if any(w in low for w in ("up", "increase", "raise")) else "down"
            try:
                self.computer.brightness_control(mode)
                return f"Turned screen brightness {mode}."
            except Exception as exc:
                return f"Brightness notice: {exc}"

        if re.match(r"^(?:show (?:the )?desktop|minimi[sz]e (?:all )?(?:the )?(?:windows|everything))$", low):
            self.computer.computer_shortcut("show_desktop")
            return "Showing your desktop."
        if re.match(r"^(?:switch|change) (?:the )?(?:app|window|windows)$", low):
            self.computer.computer_shortcut("switch_window")
            return "Switching windows."
        if re.match(r"^lock(?: my| the)?\s+(?:computer|pc|laptop|screen|windows|workstation)$", low):
            self.computer.computer_shortcut("lock_screen")
            return "Locking your screen."

        m_set = re.match(r"^open(?: the)?\s+([a-z -]{3,20}?)\s+settings$", low)
        if m_set:
            try:
                pg = self.computer.open_settings_page(m_set.group(1))
                self.db.record_activity("os", "open_settings", f"Opened {pg} settings", "ok")
                return f"Opened Windows {pg} settings."
            except Exception as exc:
                return f"Settings notice: {exc}"

        # 9. Folders, User Files, Clipboard, Media & Weather
        m_fold = re.match(r"^(?:open|show|go to)\s+(?:my |the )?(this pc|my pc|my computer|recycle bin|trash|desktop|documents|downloads|pictures|workspace)(?: folder)?$", low)
        if m_fold:
            res = self.computer.open_folder(m_fold.group(1))
            self.db.record_activity("files", "open_folder", f"Opened {res.get('folder')}", "ok")
            return f"Opened {res.get('folder')}."

        m_flist = re.match(r"^(?:list|show)(?: me)?(?: the)?(?: files(?: in| on)?)?(?: my| the)?\s+(desktop|documents|downloads|pictures|workspace)(?: folder| files)?$", low)
        if m_flist:
            r = self.computer.list_user_folder(m_flist.group(1))
            return f"{m_flist.group(1).title()} has {r['total']} item(s): {', '.join(i['name'] for i in r['items'][:6])}." if r["total"] else f"Your {m_flist.group(1).title()} folder is empty."

        m_proj = re.match(r"^(?:open|find|show|go to)\s+(?:my |the )?(.{2,40}?)\s+(?:project|project folder)$", stripped, re.IGNORECASE)
        if m_proj:
            try:
                pname = self.computer.find_and_open_project(m_proj.group(1))
                return f"Opened project folder {pname}."
            except Exception as exc:
                return str(exc)

        m_frec = re.match(r"^(?:recycle|trash|move to recycle bin)\s+(?:the\s+)?(?:file\s+)?(.+)$", stripped, re.IGNORECASE)
        if m_frec:
            try:
                fname = self.computer.recycle_user_file(m_frec.group(1))
                self.db.record_activity("files", "recycle", f"Recycled {fname}", "ok")
                return f"Moved {fname} safely to the Recycle Bin."
            except Exception as exc:
                return f"Recycle notice: {exc}"

        m_fcreate = re.match(r"^(?:create|make|write)\s+(?:a\s+)?(?:new\s+)?file\s+(?:named\s+|called\s+|at\s+)?([^\s]+)\s+with\s+content\s+(.+)$", stripped, re.IGNORECASE)
        if m_fcreate:
            try:
                out_p = self.computer.write_safe_file(m_fcreate.group(1), m_fcreate.group(2))
                return f"Created file {out_p.name} successfully."
            except Exception as exc:
                return f"File write notice: {exc}"

        if re.match(r"^(?:what(?:'s| is) (?:on|in) (?:my |the )?clipboard|read (?:my |the )?clipboard)$", low):
            clip = self.computer.clipboard_get()
            return f"Your clipboard says: {clip[:200]}" if clip else "Your clipboard is empty."
        m_clip = re.match(r"^copy\s+(.+?)\s+to (?:the |my )?clipboard$", stripped, re.IGNORECASE)
        if m_clip:
            self.computer.clipboard_set(m_clip.group(1).strip().strip("\"'"))
            return "Copied that to your clipboard."

        m_yt = re.match(r"^(?:play|search|find|watch|open|show me)\s+(.+?)\s+on youtube$", stripped, re.IGNORECASE) or re.match(r"^(?:search )?youtube(?: for)?\s+(.+)$", stripped, re.IGNORECASE)
        if m_yt:
            self.computer.open_media_search("youtube", m_yt.group(1))
            return f"Opened YouTube search for {m_yt.group(1).strip()}."
        m_sp = re.match(r"^(?:(?:open|launch) spotify and )?(?:play|search spotify for)\s+(?:me\s+)?(.+?)(?:\s+on spotify)?$", stripped, re.IGNORECASE)
        if m_sp and len(m_sp.group(1).strip()) <= 80:
            self.computer.open_media_search("spotify", m_sp.group(1))
            return f"Opened Spotify search for {m_sp.group(1).strip()}."
        m_map = re.match(r"^(?:show me |get |give me )?(?:directions to|a map of|map of|navigate to)\s+(.+)$", stripped, re.IGNORECASE)
        if m_map:
            self.computer.open_media_search("maps", m_map.group(1))
            return f"Opened directions to {m_map.group(1).strip()}."

        m_wx = re.match(r"^(?:what(?:'s| is) )?(?:the )?(?:weather|forecast)(?: like)?(?: today| now)?\s+(?:in|for|at)\s+(.+)$", stripped, re.IGNORECASE)
        if m_wx:
            return self.computer.get_weather_if_online(m_wx.group(1).strip().rstrip(".!?"))

        # 10. Installed Apps, Open App (Physical Search-Bar Dash!), Close App & Processes
        if re.match(r"^(?:list|show|what are)\s+(?:my |the |installed )?(?:installed )?apps?$|^what apps can you open$", low):
            apps = self.computer.list_installed_apps()
            return f"I found {len(apps)} installed apps, including {', '.join(a['name'] for a in apps[:8])}."

        m_open = re.match(r"^(?:open|launch|start)\s+(?:my\s+|the\s+)?([\w .&()'+\-]{1,50}?)(?:\s+app|\s+application)?$", low)
        if m_open:
            app_name = m_open.group(1).strip()
            if app_name not in ("up", "it", "that", "this", "a", "the", "walking", "listening", "settings"):
                if not bool(self.db.get_setting("computer.allow_app_launch", True)):
                    return "App launching is disabled in Settings."
                if self.physical_launcher and bool(self.db.get_setting("robot.physical_app_search", True)):
                    self.physical_launcher(app_name)
                else:
                    self.computer.launch_application(app_name)
                self.db.record_activity("apps", "launch_app", f"Launched '{app_name}'", "ok")
                return f"Opening {app_name} now."

        m_close = re.match(r"^(?:close|quit|exit)\s+(?:my\s+|the\s+)?([\w .&()'+\-]{2,50}?)(?:\s+(?:app|application|program|window))?$", low)
        if m_close:
            target_app = m_close.group(1).strip()
            if target_app not in {"it", "that", "this", "everything", "all", "raina", "ryna", "settings", "panel"}:
                try:
                    closed = self.computer.close_application(target_app)
                    self.db.record_activity("apps", "close_app", f"Closed {closed}", "ok")
                    return f"Closed {closed}."
                except Exception as exc:
                    return f"Couldn't close {target_app}: {exc}"

        if re.match(r"^(?:list|show|what are)(?: the)?(?: running)? (?:processes|tasks|programs|running apps)$", low):
            procs = self.computer.list_processes(8)
            return "Running processes include: " + ", ".join(procs) + "." if procs else "Checked processes."

        # 11. Keyboard, Mouse & Direct PowerShell
        m_press = re.match(r"^(?:press|hit)\s+(?:key\s+|keys\s+)?([a-z0-9\+\- ]+)$", stripped, re.IGNORECASE)
        if m_press:
            try:
                combo = self.computer.press_key_or_hotkey(m_press.group(1))
                return f"Pressed {combo}."
            except Exception as exc:
                return f"Input notice: {exc}"

        m_click_xy = re.match(r"^(?:mouse\s+)?click(?:\s+at)?\s+(\d+)\s*,\s*(\d+)$", stripped, re.IGNORECASE)
        if m_click_xy:
            cx, cy = int(m_click_xy.group(1)), int(m_click_xy.group(2))
            self.computer.mouse_click(cx, cy, "left")
            return f"Clicked at ({cx}, {cy})."

        m_move_xy = re.match(r"^(?:move\s+mouse\s+to|cursor\s+to)\s+(\d+)\s*,\s*(\d+)$", stripped, re.IGNORECASE)
        if m_move_xy:
            mx, my = int(m_move_xy.group(1)), int(m_move_xy.group(2))
            self.computer.mouse_move(mx, my)
            return f"Moved cursor to ({mx}, {my})."

        m_cmd = re.match(r"^(?:run\s+(?:command|powershell|cmd|script)|execute|powershell)\s+(.+)$", stripped, re.IGNORECASE)
        if m_cmd:
            res = self.computer.execute_command(m_cmd.group(1))
            out = str(res.get("output") or "Command completed.").strip()
            self.db.record_activity("os", "execute_command", m_cmd.group(1)[:80], "ok" if res.get("success") else "warn")
            return out[:280]

        return None

    def _execute_ai_action_tags(self, reply_text: str) -> str:
        """Executes any `[ACTION: tool_name({...})]` tags emitted by local llama.cpp."""
        notes: list[str] = []
        for match in ACTION_TAG_RE.finditer(reply_text):
            tool = match.group(1).strip().lower()
            raw_json = (match.group(2) or "{}").strip()
            try:
                args = json.loads(raw_json) if raw_json else {}
            except Exception:
                args = {}
            try:
                if tool == "open_application":
                    app = str(args.get("app", "")).strip()
                    if app:
                        self.computer.launch_application(app)
                        notes.append(f"Opened {app}.")
                elif tool == "close_application":
                    app = str(args.get("app", "")).strip()
                    if app:
                        self.computer.close_application(app)
                        notes.append(f"Closed {app}.")
                elif tool == "volume_control":
                    if "level" in args:
                        self.computer.set_volume(int(args["level"]))
                    else:
                        self.computer.volume_control(str(args.get("action", "up")))
                    notes.append("Adjusted volume.")
                elif tool == "screen_capture":
                    cap = self.computer.capture_screen()
                    notes.append(f"Captured screen ({cap['width']}x{cap['height']}).")
                elif tool == "system_info":
                    notes.append(self.computer.system_info_summary())
                elif tool == "battery_status":
                    notes.append(str(self.computer.battery_status().get("detail", "")))
                elif tool == "execute_command" and args.get("command"):
                    r = self.computer.execute_command(str(args["command"]))
                    notes.append(str(r.get("output", "Executed."))[:180])
            except Exception as exc:
                notes.append(f"Action error: {exc}")

        cleaned = ACTION_TAG_RE.sub("", reply_text).strip()
        if notes and not cleaned:
            return " ".join(notes)
        if notes:
            return f"{cleaned} ({' '.join(notes)})"
        return cleaned

    # --- Streaming Local llama.cpp Inference (100% Offline, Zero Cloud APIs) ---
    def stream_llama_cpp(
        self,
        user_text: str,
        on_delta: Callable[[str], None] | None = None,
    ) -> str:
        bin_path = self.llama_completion_bin()
        model_path = self.active_gguf_path()
        if not bin_path or not model_path:
            msg = "Local llama.cpp binary or GGUF model is missing. Check models/installed/."
            if on_delta:
                on_delta(msg)
            return msg

        s = self.db.get_all_settings()
        personality = str(s.get("voice.personality", "Calm"))
        _, _, persona_directive = PERSONALITY_PROSODY.get(personality, PERSONALITY_PROSODY["Calm"])
        effort_mode = str(s.get("ai.effort_level", "balanced")).lower()
        eff_tokens, eff_temp, eff_directive = EFFORT_PROFILES.get(effort_mode, EFFORT_PROFILES["balanced"])
        max_tokens = int(s.get("ai.max_tokens", eff_tokens))

        mems = self.db.retrieve_memories(user_text, limit=5)
        mem_block = ("\nPersistent Memories:\n" + "\n".join(f"- {m['content']}" for m in mems) + "\n") if mems else ""
        rag_context = self.query_local_docs_rag(user_text, top_k=2)
        rag_block = f"\nRelevant Local Documents:\n{rag_context}\n" if rag_context else ""

        self.db.add_message("user", user_text)
        history = self.db.recent_messages(limit=6)

        prompt_parts = [
            "<|im_start|>system\n"
            "You are RAINA, a local autonomous AI robot and Windows computer agent created by Arinde Maurice. "
            "You run 100% locally via llama.cpp with zero external cloud AI APIs. "
            f"{persona_directive} {eff_directive}{mem_block}{rag_block}<|im_end|>\n"
        ]
        for turn in history:
            prompt_parts.append(f"<|im_start|>{turn['role']}\n{turn['content']}<|im_end|>\n")
        prompt_parts.append("<|im_start|>assistant\n")
        full_prompt = "".join(prompt_parts)

        tf = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
        tf.write(full_prompt)
        tf.close()

        threads = str(max(2, min(8, (os.cpu_count() or 4))))
        cmd = [
            str(bin_path),
            "-m", str(model_path),
            "-f", tf.name,
            "-c", "4096",
            "-t", threads,
            "-ngl", "0",
            "-n", str(max_tokens),
            "--temp", f"{eff_temp:.2f}",
            "--no-display-prompt",
            "-no-cnv",
            "--simple-io",
        ]

        acc = ""
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(bin_path.parent),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            with self._proc_lock:
                self._active_llama_proc = proc

            assert proc.stdout is not None
            pending = b""
            while True:
                if self.voice.is_interrupted():
                    proc.kill()
                    break
                chunk = proc.stdout.read(48)
                if not chunk:
                    break
                pending += chunk
                try:
                    piece = pending.decode("utf-8")
                    pending = b""
                except UnicodeDecodeError as e:
                    if e.start > 0:
                        piece = pending[: e.start].decode("utf-8", errors="ignore")
                        pending = pending[e.start :]
                    else:
                        continue

                for stop_tok in ("<|im_end|>", "<|endoftext|>", "[end of text]"):
                    if stop_tok in piece:
                        piece = piece.split(stop_tok, 1)[0]
                if piece:
                    acc += piece
                    if on_delta and "[ACTION:" not in acc:
                        on_delta(piece)

            proc.wait(timeout=3.0)
        finally:
            with self._proc_lock:
                self._active_llama_proc = None
            Path(tf.name).unlink(missing_ok=True)

        clean_reply = self._execute_ai_action_tags(acc.replace("[end of text]", "").strip())
        if clean_reply and not self.voice.is_interrupted():
            self.db.add_message("assistant", clean_reply)
            self.db.record_activity("ai", "llama_cpp_reply", f"Replied ({len(clean_reply)} chars)", "ok")
        return clean_reply

    def ask_sync(self, text: str) -> str:
        """Synchronous chat/command handler used by the Mobile Companion Wi-Fi PWA & APK."""
        direct = self.try_direct_os_command(text)
        if direct is not None:
            return direct
        return self.stream_llama_cpp(text, on_delta=None) or "Done."

    # --- PC Benchmark, Offline BM25 Document RAG & Smart Search ---
    def run_pc_benchmark(self) -> str:
        tel = self.sample_live_telemetry(include_cpu=True)
        bin_path = self.llama_completion_bin()
        model_path = self.active_gguf_path()
        if not bin_path or not model_path:
            return f"PC Scan: RAM {tel['ram_used_gb']}/{tel['ram_total_gb']} GB ({tel['ram_percent']}%), Disk {tel['disk_free_gb']} GB free."

        tf = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
        tf.write("<|im_start|>user\nCount from 1 to 20 concisely.<|im_end|>\n<|im_start|>assistant\n")
        tf.close()
        t0 = time.perf_counter()
        out_txt = ""
        try:
            res = subprocess.run(
                [
                    str(bin_path), "-m", str(model_path), "-f", tf.name,
                    "-c", "1024", "-t", "4", "-ngl", "0", "-n", "36",
                    "--temp", "0.1", "--no-display-prompt", "-no-cnv", "--simple-io",
                ],
                cwd=str(bin_path.parent),
                capture_output=True, text=True, encoding="utf-8", errors="ignore",
                timeout=20.0, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            out_txt = res.stdout or ""
        except Exception as exc:
            return f"Benchmark notice: {exc}"
        finally:
            Path(tf.name).unlink(missing_ok=True)

        elapsed = max(0.05, time.perf_counter() - t0)
        approx_tokens = max(8, int(len(out_txt.split()) * 1.33))
        tps = round(approx_tokens / elapsed, 1)
        summary = (
            f"PC Benchmark: {tps} tok/s on {model_path.name} (AVX2 Offline) | "
            f"RAM {tel['ram_used_gb']}/{tel['ram_total_gb']} GB | {tel['disk_free_gb']} GB SSD free."
        )
        self.db.record_activity("benchmark", "scan_pc", summary, "ok")
        return summary

    def index_local_folder_rag(self, folder: Path) -> int:
        exts = {".md", ".txt", ".py", ".rs", ".dart", ".json", ".toml", ".csv"}
        self._rag_chunks.clear()
        self._rag_df.clear()
        for root, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if d not in {".git", "target", "node_modules", "dist", "models", "__pycache__"}]
            for fname in files:
                p = Path(root) / fname
                if p.suffix.lower() not in exts:
                    continue
                try:
                    if p.stat().st_size > 384 * 1024:
                        continue
                    text = p.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                for raw_chunk in text.split("\n\n"):
                    chunk = raw_chunk.strip()
                    if len(chunk) < 30:
                        continue
                    toks = [w for w in re.split(r"[^a-z0-9_]+", chunk.lower()) if len(w) >= 3]
                    if not toks:
                        continue
                    freqs: dict[str, int] = {}
                    for tok in toks:
                        freqs[tok] = freqs.get(tok, 0) + 1
                    for tok in freqs:
                        self._rag_df[tok] = self._rag_df.get(tok, 0) + 1
                    self._rag_chunks.append((p.name, chunk[:520], freqs))
        self.db.record_activity("rag", "index_folder", f"Indexed {len(self._rag_chunks)} chunks from {folder.name}", "ok")
        return len(self._rag_chunks)

    def query_local_docs_rag(self, query: str, top_k: int = 2) -> str:
        if not self._rag_chunks:
            return ""
        q_toks = [w for w in re.split(r"[^a-z0-9_]+", query.lower()) if len(w) >= 3]
        if not q_toks:
            return ""
        n_docs = len(self._rag_chunks)
        scored: list[tuple[float, str, str]] = []
        for src_name, snippet, freqs in self._rag_chunks:
            sc = 0.0
            for qt in q_toks:
                tf = freqs.get(qt, 0)
                if tf:
                    df = self._rag_df.get(qt, 1)
                    sc += math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5)) * (tf / (tf + 1.2))
            if sc > 1.1:
                scored.append((sc, src_name, snippet))
        scored.sort(key=lambda x: x[0], reverse=True)
        return "\n".join(f"[{src}] {snip}" for _, src, snip in scored[:top_k])

    def smart_search_local_files(self, root_dir: Path, keyword: str, limit: int = 8) -> list[Path]:
        kw = keyword.strip().lower()
        matches: list[Path] = []
        if not kw or not root_dir.is_dir():
            return matches
        for root, dirs, files in os.walk(root_dir):
            dirs[:] = [d for d in dirs if d not in {".git", "target", "node_modules", "__pycache__"}]
            for fn in files:
                if kw in fn.lower():
                    matches.append(Path(root) / fn)
                    if len(matches) >= limit:
                        return matches
        return matches

"""RAINA Intelligent Local Llama Engine (`llama-server.exe` + `llama-completion.exe`), 8 Response Styles & Desktop Bridge.

Author: Arinde Maurice
100% Offline-First Architecture (Strictly ZERO External Cloud AI APIs):
  - Keeps a warm local `llama-server.exe` instance bound ONLY to `127.0.0.1` for <150ms first-token latency,
    clean SSE JSON token streaming (zero ANSI escape codes), `repeat_penalty=1.18`, and instant barge-in abort.
  - Discovers GGUF models in BOTH `models/installed/*.gguf` AND local `~/.ollama/models` GGUF blobs
    (auto-selecting `qwen2.5:3b` or `qwen2.5:1.5b` when available on the user's PC!).
  - Implements all 8 Conversational Response Styles + automatic objective-based style selection.
  - Eliminates repetitive self-introductions and never refuses questions about local AI, coding, or PC control.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import http.client
import json
import math
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Callable

from apps.desktop_companion.computer_control import RainaComputerController, safe_calculate
from apps.desktop_companion.database_store import RainaDatabase, strip_ansi
from apps.desktop_companion.runtime_paths import BUNDLE_ROOT, RUNTIME_ROOT, is_autostart_enabled, set_autostart
from apps.desktop_companion.voice_engine import RESPONSE_STYLES, RainaVoiceManager, resolve_style_name

EFFORT_PROFILES: dict[str, tuple[int, float, str]] = {
    "faster": (140, 0.35, "Keep responses focused and brisk."),
    "balanced": (280, 0.48, "Give clear, complete, and practical answers."),
    "genius": (520, 0.52, "Reason thoroughly and provide comprehensive depth and examples."),
}

ACTION_TAG_RE = re.compile(r"\[ACTION:\s*([a-zA-Z0-9_]+)\s*\((\{.*?\})?\)\s*\]", re.IGNORECASE | re.DOTALL)
MEMORY_TAG_RE = re.compile(r"\[MEMORY:\s*(.+?)\s*\]", re.IGNORECASE)
THINK_TAG_RE = re.compile(r"<think>[\s\S]*?</think>", re.IGNORECASE)

REPETITIVE_INTRO_RE = re.compile(
    r"(?:this is what i'?m able to do|not able to help you with local assistant|i'?m reno\b|i am reno\b|"
    r"i'?m raina\s*\(|i can calculate math|i can do coding.*tell you the time|tell you the time,\s*open apps)",
    re.IGNORECASE,
)

NON_NAME_WORDS = {
    "a", "an", "the", "new", "different", "someone", "somebody", "nobody", "here", "back", "ready",
    "tired", "good", "fine", "great", "okay", "ok", "well", "happy", "sad", "bored", "busy", "hungry",
    "sleepy", "curious", "confused", "stuck", "lost", "sure", "certain", "afraid", "glad", "sorry",
    "excited", "interested", "passionate", "working", "building", "coding", "programming", "learning",
    "studying", "trying", "looking", "asking", "testing", "using", "having", "doing", "going", "feeling",
    "thinking", "wondering", "writing", "reading", "debugging", "fixing", "running", "making", "creating",
    "just", "really", "very", "so", "still", "already", "done", "finished", "online", "offline", "not",
    "your", "my", "in", "on", "at", "from", "with", "about", "into", "for", "to", "raina", "ryna",
}


def _clean_candidate_person_name(raw_cand: str) -> str | None:
    """Validates and normalizes a human display name while rejecting adjectives/participles ('tired', 'working')."""
    cand = re.sub(r"\s+", " ", raw_cand).strip(" .,!?:;\"'")
    if not cand or len(cand) < 2 or len(cand) > 36:
        return None
    parts = cand.split(" ")
    if len(parts) > 2:
        return None
    for p in parts:
        clean_p = p.strip("-'")
        if len(clean_p) < 2 or not clean_p.isalpha():
            return None
        if clean_p.lower() in NON_NAME_WORDS:
            return None
    return " ".join(w[0].upper() + w[1:] if w.islower() else w for w in parts)


def select_response_style(user_text: str, configured_style: str = "Natural Conversation", auto_enabled: bool = True) -> str:
    """Automatically selects the most appropriate of RAINA's 8 response styles based on the user's objective."""
    resolved_cfg = resolve_style_name(configured_style)
    if not auto_enabled:
        return resolved_cfg

    low = user_text.strip().lower()
    if low.startswith(("open ", "launch ", "close ", "delete ", "move ", "run ", "set ", "turn ", "check my pc", "lock ", "mute")):
        return "Task Execution Mode"
    if any(k in low for k in ("briefly", "in short", "one sentence", "quick answer", "tl;dr", "keep it short")):
        return "Brief Mode"
    if any(k in low for k in ("help me learn", "quiz me", "study ", "test my understanding", "memorize", "practice ")):
        return "Learning Mode"
    if any(k in low for k in ("teach me", "explain ", "how does ", "how do ", "walk me through", "step by step", "why does ")):
        return "Teaching Mode"
    if any(
        k in low
        for k in (
            "python", "rust", "javascript", "typescript", "java", "c++", "sql", "code", "function",
            "algorithm", "debug", "bug", "traceback", "exception", "compile", "gguf", "llama", "api",
            "local assistant", "architecture", "troubleshoot", "powershell script", "regex",
        )
    ):
        return "Technical Mode"
    if any(k in low for k in ("brainstorm", "ideas for", "creative", "invent", "story", "imagine", "what if")):
        return "Creative Mode"
    if any(k in low for k in ("formal", "executive summary", "draft an email", "proposal", "business report", "professional")):
        return "Professional Mode"
    if any(k in low for k in ("open ", "launch ", "close ", "delete ", "move ", "run ", "set ", "turn ", "check my pc")):
        return "Task Execution Mode"
    return resolved_cfg


def _find_free_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class RainaSystemBridge:
    def __init__(self, project_root: Path, db: RainaDatabase, voice: RainaVoiceManager) -> None:
        self.project_root = project_root
        self.db = db
        self.voice = voice
        self.computer = RainaComputerController(project_root, db)
        self._active_llama_proc: subprocess.Popen[bytes] | None = None
        self._active_http_conn: http.client.HTTPConnection | None = None
        self._server_proc: subprocess.Popen[bytes] | None = None
        self._server_port: int = 0
        self._server_model: Path | None = None
        self._server_retry_after: float = 0.0
        self._server_lock = threading.Lock()
        self._proc_lock = threading.Lock()
        self.physical_launcher: Callable[[str], None] | None = None
        self._rag_chunks: list[tuple[str, str, dict[str, int]]] = []
        self._rag_df: dict[str, int] = {}
        self.last_active_style = str(db.get_setting("response.style", "Natural Conversation"))

    def _search_roots(self) -> list[Path]:
        roots: list[Path] = []
        for r in (self.project_root, RUNTIME_ROOT, BUNDLE_ROOT):
            if r not in roots:
                roots.append(r)
        return roots

    # --- Local GGUF Model Discovery (Workspace `models/installed/` + Local `~/.ollama/models` GGUF Blobs) ---
    def discover_local_models(self) -> list[dict[str, Any]]:
        """Discovers all local GGUF models without any internet access."""
        entries: list[dict[str, Any]] = []
        seen_paths: set[str] = set()

        # 1. Check local Ollama GGUF manifests/blobs if present on the user's machine (e.g. qwen2.5:3b, qwen2.5:1.5b)
        try:
            ollama_root = Path.home() / ".ollama" / "models"
            manifests_dir = ollama_root / "manifests" / "registry.ollama.ai" / "library"
            if manifests_dir.is_dir():
                for family_dir in sorted(manifests_dir.iterdir()):
                    if not family_dir.is_dir():
                        continue
                    for tag_file in sorted(family_dir.iterdir()):
                        if not tag_file.is_file():
                            continue
                        try:
                            manifest = json.loads(tag_file.read_text(encoding="utf-8"))
                            for layer in manifest.get("layers", []):
                                if "model" in str(layer.get("mediaType", "")):
                                    digest = str(layer.get("digest", "")).replace(":", "-")
                                    blob = ollama_root / "blobs" / digest
                                    if blob.is_file() and str(blob) not in seen_paths:
                                        seen_paths.add(str(blob))
                                        label = f"{family_dir.name}:{tag_file.name}"
                                        size_gb = round(blob.stat().st_size / (1024**3), 2)
                                        entries.append({"label": label, "path": blob, "size_gb": size_gb})
                        except Exception:
                            continue
        except OSError:
            pass

        # 2. Check `models/installed/*.gguf`
        for base in self._search_roots():
            models_dir = base / "models" / "installed"
            if models_dir.is_dir():
                for p in sorted(models_dir.glob("*.gguf"), key=lambda x: x.stat().st_size, reverse=True):
                    rp = str(p.resolve())
                    if rp not in seen_paths:
                        seen_paths.add(rp)
                        entries.append({
                            "label": p.name,
                            "path": p,
                            "size_gb": round(p.stat().st_size / (1024**3), 2),
                        })

        # Order intelligently: prefer non-thinking Qwen2.5 3B / 1.5B instruct models first for snappy voice & deep IQ
        def _rank(item: dict[str, Any]) -> tuple[int, float]:
            lbl = item["label"].lower()
            if "qwen2.5:3b" in lbl or "3b-instruct" in lbl:
                return (0, -item["size_gb"])
            if "qwen2.5:1.5b" in lbl or "1.5b-instruct" in lbl:
                return (1, -item["size_gb"])
            if "qwen3" in lbl:
                return (2, -item["size_gb"])
            return (3, -item["size_gb"])

        entries.sort(key=_rank)
        return entries

    def list_local_gguf_models(self) -> list[Path]:
        return [m["path"] for m in self.discover_local_models()]

    def list_local_model_labels(self) -> list[str]:
        return [f"{m['label']} ({m['size_gb']} GB)" for m in self.discover_local_models()]

    def active_model_info(self) -> dict[str, Any] | None:
        models = self.discover_local_models()
        if not models:
            return None
        chosen = str(self.db.get_setting("ai.local_gguf", "auto")).strip()
        if chosen and chosen.lower() != "auto":
            clean_chosen = chosen.split(" (")[0].strip()
            for m in models:
                if m["label"] == clean_chosen or m["path"].name == clean_chosen or str(m["path"]) == clean_chosen:
                    return m
        return models[0]

    def active_gguf_path(self) -> Path | None:
        info = self.active_model_info()
        return info["path"] if info else None

    def llama_server_bin(self) -> Path | None:
        names = ("llama-server.exe", "llama-server") if sys.platform == "win32" else ("llama-server",)
        for base in self._search_roots():
            for n in names:
                for cand in (base / "ai" / "llama_cpp" / "bin" / n, base / "bin" / n):
                    if cand.is_file():
                        return cand
        for sys_cand in (shutil.which("llama-server"), "/opt/homebrew/bin/llama-server", "/usr/local/bin/llama-server"):
            if sys_cand and os.path.isfile(sys_cand):
                return Path(sys_cand)
        return None

    def llama_completion_bin(self) -> Path | None:
        names = (
            ("llama-completion.exe", "llama-cli.exe")
            if sys.platform == "win32"
            else ("llama-completion", "llama-cli")
        )
        for base in self._search_roots():
            for name in names:
                for cand in (base / "ai" / "llama_cpp" / "bin" / name, base / "bin" / name):
                    if cand.is_file():
                        return cand
        for cmd in ("llama-completion", "llama-cli"):
            w = shutil.which(cmd)
            if w and os.path.isfile(w):
                return Path(w)
            for hb in (f"/opt/homebrew/bin/{cmd}", f"/usr/local/bin/{cmd}"):
                if os.path.isfile(hb):
                    return Path(hb)
        return None

    def _find_rust_bin(self, exe_name: str) -> Path | None:
        bin_name = exe_name[:-4] if (sys.platform != "win32" and exe_name.endswith(".exe")) else exe_name
        for base in self._search_roots():
            for sub in (base / "target" / "release" / bin_name, base / "bin" / bin_name, base / bin_name):
                if sub.is_file():
                    return sub
        return None

    # --- Persistent Warm Local `llama-server.exe` Lifecycle (127.0.0.1 Loopback Only!) ---
    def warm_up_llama_async(self) -> None:
        threading.Thread(target=self._ensure_llama_server, daemon=True).start()

    def _ensure_llama_server(self) -> int | None:
        if time.monotonic() < self._server_retry_after:
            return None
        srv_bin = self.llama_server_bin()
        mod_path = self.active_gguf_path()
        if not srv_bin or not mod_path:
            return None

        with self._server_lock:
            if (
                self._server_proc is not None
                and self._server_proc.poll() is None
                and self._server_model == mod_path
                and self._is_server_healthy(self._server_port)
            ):
                return self._server_port

            self._stop_llama_server_unlocked()
            try:
                port = _find_free_loopback_port()
            except OSError:
                self._server_retry_after = time.monotonic() + 120.0
                return None
            ctx_sz = str(max(2048, min(8192, int(self.db.get_setting("ai.context_size", 4096)))))
            ngl = str(max(0, int(self.db.get_setting("ai.gpu_layers", 0))))
            threads = str(max(2, min(8, (os.cpu_count() or 4))))

            cmd = [
                str(srv_bin),
                "-m", str(mod_path),
                "--host", "127.0.0.1",
                "--port", str(port),
                "-c", ctx_sz,
                "-t", threads,
                "-ngl", ngl,
            ]
            try:
                proc = subprocess.Popen(
                    cmd,
                    cwd=str(srv_bin.parent),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                self._server_proc = proc
                self._server_port = port
                self._server_model = mod_path
            except Exception:
                self._server_retry_after = time.monotonic() + 120.0
                return None

        deadline = time.monotonic() + 12.0
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                break
            if self._is_server_healthy(port):
                return port
            time.sleep(0.25)

        with self._server_lock:
            self._stop_llama_server_unlocked()
            self._server_retry_after = time.monotonic() + 120.0
        return None

    def _is_server_healthy(self, port: int) -> bool:
        if port <= 0:
            return False
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=0.6)
            conn.request("GET", "/health")
            resp = conn.getresponse()
            ok = resp.status == 200
            conn.close()
            return ok
        except Exception:
            return False

    def _stop_llama_server_unlocked(self) -> None:
        if self._server_proc is not None and self._server_proc.poll() is None:
            try:
                self._server_proc.terminate()
                self._server_proc.wait(timeout=2.0)
            except Exception:
                try:
                    self._server_proc.kill()
                except Exception:
                    pass
        self._server_proc = None
        self._server_port = 0
        self._server_model = None

    def shutdown(self) -> None:
        self.cancel_active_inference()
        with self._server_lock:
            self._stop_llama_server_unlocked()

    def cancel_active_inference(self) -> None:
        with self._proc_lock:
            conn = self._active_http_conn
            self._active_http_conn = None
            p = self._active_llama_proc
            self._active_llama_proc = None
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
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

    # --- Direct Local Computer, Hardware, Memory & Slash Command Router ---
    def try_direct_os_command(self, instruction: str) -> str | None:
        raw = strip_ansi(instruction)
        if not raw:
            return None

        # 0. Slash commands (/calc, /time, /diag, /find, /read, /note, /window, /screen, /open, /lan)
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
                if cmd == "/lan":
                    return self.computer.network_status()
                if cmd == "/find":
                    hits = self.computer.find_user_files(arg)
                    return f"Found {len(hits)} file(s): {', '.join(p.name for p in hits[:6])}." if hits else f"No files matching '{arg}'."
                if cmd == "/read":
                    p = Path(arg.strip("\"'"))
                    return p.read_text(encoding="utf-8", errors="replace")[:500] if p.is_file() else f"File not found: {arg}"
                if cmd == "/note":
                    self.db.create_note(arg[:48] or "Note", arg)
                    return f"Saved note locally: {arg[:80]}"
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
            r"^(?:(?:hey\s+raina|hi\s+raina|hello\s+raina|okay\s+raina|raina|please|can you|could you|i want you to|go and|go ahead and)\s*,?\s*)+",
            "",
            raw,
            flags=re.IGNORECASE,
        ).strip()
        low = stripped.lower().rstrip(".!?")

        # 1. Identity questions ("what is your name?", "who are you?") -> crisp, natural RAINA answer
        if re.match(r"^(?:what(?:'s| is) your name|who are you|introduce yourself)$", low):
            prof = self.db.get_user_profile()
            greet_name = f" {prof['display_name']}" if prof["display_name"] != "Guest" else ""
            return (
                f"Hey{greet_name}! I'm RAINA—your offline desktop AI companion. I keep independent profiles and memories "
                "for everyone who uses me, adapt to how you like to talk, answer questions, help with code, and run your PC."
            )

        # 1b. Independent Multi-User Profile Switching, Declarations, Inspection & Corrections
        user_cmd_reply = self._try_user_profile_command(stripped, low)
        if user_cmd_reply is not None:
            return user_cmd_reply

        # Learn communication habits gradually from every genuine user interaction
        self._learn_user_turn_once(stripped)

        # 1c. Spontaneous & Natural Humour ("tell me a joke", "make me laugh", "say something funny")
        if re.match(r"^(?:tell me (?:a |another )?(?:funny )?joke|make me laugh|say something funny|got any jokes)$", low):
            jokes = [
                "Why do programmers prefer dark mode? Because light attracts bugs—and honestly, my eyes look cooler in neon cyan anyway.",
                "A SQL query walks into a bar, spots two tables, and asks: 'Mind if I JOIN you?'",
                "There are 10 kinds of people in the world: those who understand binary, and those who weren't expecting a base-2 joke.",
                "I'd tell you a UDP joke, follow-up guaranteed… actually wait, I have no idea if you got it.",
                "Debugging is like being the detective in a mystery movie where you're also the culprit—don't worry, I won't snitch.",
            ]
            idx = int(self.db.get_user_profile().get("interaction_count", 0)) % len(jokes)
            chosen_joke = jokes[idx]
            self.db.add_message("user", stripped)
            self.db.add_message("assistant", chosen_joke)
            return chosen_joke

        # 2. Startup applications inspection ("list startup apps", "show startup programs", "manage startup")
        if any(k in low for k in ("list startup", "show startup", "startup apps", "startup programs", "what starts with windows")):
            apps = self.computer.list_startup_apps()
            if apps:
                reply = f"You have {len(apps)} startup entries configured: {', '.join(apps[:8])}."
            else:
                reply = "No custom user startup programs were found in your Run registry or Startup folder."
            self.db.record_activity("os", "startup_apps", reply[:120], "ok")
            return reply

        # 3. Rust Stage 3 Verified Multi-Step Autonomous Agent (`raina-agent.exe`)
        agent_exe = self._find_rust_bin("raina-agent.exe")
        if agent_exe and any(
            kw in low
            for kw in (
                "create project ", "scaffold project ", "organise folder ", "organize folder ",
                "quarantine file ", "check services", "find duplicates in ", "scan large files in ",
                "platform capabilities", "platform limit",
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

        # 4. LAN / IP / Network Status ("what's my pc lan", "what is my ip address", "check network")
        if re.search(r"\b(my (?:pc )?lan|my ip(?: address)?|local ip|ip address|network status|check network)\b", low):
            net = self.computer.network_status()
            self.db.record_activity("network", "lan_status", net, "ok")
            return net

        # 5. Time / Date / Safe Math (including "what is the date today" / "what day is today")
        if re.search(
            r"\b(what time is it|current time|check time|what('s| is) the time|what('s| is) (?:today'?s? )?date|date today|what day is (?:it|today)|tell me the (?:time|date))\b",
            low,
        ):
            now = datetime.now()
            reply = f"It's {now.strftime('%I:%M %p').lstrip('0')} on {now.strftime('%A, %B %d, %Y')}."
            self.db.record_activity("tool", "current_time", reply, "ok")
            return reply

        m_math = re.match(r"^(?:calculate|compute|what(?:'s| is))\s+([0-9\.\+\-\*\/\(\)\s%]+)$", low)
        if m_math and any(op in m_math.group(1) for op in ("+", "-", "*", "/", "%")):
            try:
                return f"The answer is {safe_calculate(m_math.group(1))}."
            except Exception:
                pass

        # 6. Battery, CPU/RAM/Disk Telemetry & System Diagnostics
        if re.match(r"^(?:what(?:'s| is) )?(?:my |the )?battery(?: level| status| percentage| life)?$|^how much battery(?: do i have| is left)?$", low):
            return str(self.computer.battery_status().get("detail", "AC / Desktop Power"))

        if any(
            p in low
            for p in (
                "diagnose my computer", "system health", "system info", "check my computer",
                "hardware status", "pc specs", "cpu usage", "ram usage", "memory usage",
                "disk space", "free disk", "how much ram", "how much disk",
            )
        ):
            summary = self.computer.system_info_summary()
            self.db.record_activity("hardware", "diagnostics", summary[:150], "ok")
            return summary

        if re.match(r"^(?:diagnose|analyze|check)\s+(?:errors?|logs?|issues?|problems?|software problems?)$|^what went wrong$|^system diagnostics$", low):
            return self.computer.diagnose_issues()

        # 7. Development Environments & Software Package Help
        m_dev = re.match(r"^(?:open|launch|start)\s+(?:my\s+)?(?:dev(?:elopment)?\s+environment|ide|coding\s+environment)(?:\s+in\s+(.+))?$", low)
        if m_dev:
            return self.computer.launch_dev_environment("vscode")

        m_pkg = re.match(r"^(?:help\s+(?:me\s+)?install|search\s+package|find\s+installer\s+for)\s+([\w\.\-\s]{2,40})$", low)
        if m_pkg:
            return self.computer.search_installable_software(m_pkg.group(1).strip())

        # 8. Screen OCR & Screenshot
        if re.match(r"^(?:read|scan|ocr)(?: all)?(?: the)?(?: text)? (?:on|from|in) (?:my |the )?screen$|^(?:read|scan|ocr) (?:my |the )?screen$", low):
            return self.read_screen_offline_ocr()

        if re.search(r"\b(take a screenshot|capture my screen|look at my screen|what'?s on my screen)\b", low):
            cap = self.computer.capture_screen()
            reply = f"Captured your screen ({cap['width']}x{cap['height']}). Active window is '{cap['active_window'] or 'Desktop'}'."
            self.db.record_activity("vision", "screen_capture", reply, "ok")
            return reply

        # 9. Timers & Reminders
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

        # 10. Safe Two-Step Power Control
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

        # 11. Honest Persistent Local Memory ("remember that ...", "what do you remember", "forget memories")
        m_mem = re.match(r"^(?:remember|don'?t forget|keep in mind|save to memory)\s+(?:that\s+)?(.+)$", stripped, re.IGNORECASE)
        if m_mem:
            try:
                saved = self.db.add_memory("personal", m_mem.group(1).strip().rstrip(".!"))
                if saved.get("verified_saved"):
                    self.db.record_activity("memory", "memory_saved", saved["content"][:90], "ok")
                    return f"Saved to my local memory: {saved['content']}."
                return "I couldn't verify saving that to local storage."
            except Exception as exc:
                return f"Memory notice: {exc}"

        if re.match(r"^(?:what do you remember|list my memories|show memories|what have you saved)$", low):
            mems = self.db.list_memories(limit=8)
            return "I don't have any saved memories yet." if not mems else "Saved in my local memory: " + "; ".join(m["content"] for m in mems) + "."

        if re.match(r"^(?:clear|forget)\s+(?:all\s+)?(?:your\s+|my\s+)?memories$", low):
            n = self.db.clear_memories()
            return f"Cleared {n} saved item(s) from my local memory."

        # 12. Volume, Brightness, Desktop Shortcuts & Windows Settings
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

        # 13. Folders, Local Storage Search, File Ops, Clipboard, Media & Weather
        m_fold = re.match(r"^(?:open|show|go to)\s+(?:my |the )?(this pc|my pc|my computer|recycle bin|trash|desktop|documents|downloads|pictures|workspace)(?: folder)?$", low)
        if m_fold:
            res = self.computer.open_folder(m_fold.group(1))
            self.db.record_activity("files", "open_folder", f"Opened {res.get('folder')}", "ok")
            return f"Opened {res.get('folder')}."

        m_flist = re.match(r"^(?:list|show)(?: me)?(?: the)?(?: files(?: in| on)?)?(?: my| the)?\s+(desktop|documents|downloads|pictures|workspace)(?: folder| files)?$", low)
        if m_flist:
            r = self.computer.list_user_folder(m_flist.group(1))
            return f"{m_flist.group(1).title()} has {r['total']} item(s): {', '.join(i['name'] for i in r['items'][:6])}." if r["total"] else f"Your {m_flist.group(1).title()} folder is empty."

        m_ffind = re.match(r"^(?:find|locate|search(?:\s+local\s+storage)?\s+for)\s+(?:my\s+|the\s+|a\s+)?(?:file|document|folder)?\s*(?:named|called)?\s*([\w .\-]{2,50})$", stripped, re.IGNORECASE)
        if m_ffind and not any(w in low for w in ("youtube", "spotify", "weather", "package", "meaning", "definition")):
            q = m_ffind.group(1).strip()
            hits = self.computer.find_user_files(q)
            return f"Found {len(hits)} local match(es) for '{q}': {', '.join(p.name for p in hits[:6])}." if hits else f"No files matching '{q}' found in your Desktop, Documents, Downloads, or Pictures folders."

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

        # 14. Installed Apps, Open App, Close App, Running Processes, Input & Authorized Terminal
        if re.match(r"^(?:list|show|what are)\s+(?:my |the |installed )?(?:installed )?apps?$|^what apps can you open$", low):
            apps = self.computer.list_installed_apps()
            return f"I found {len(apps)} installed apps, including {', '.join(a['name'] for a in apps[:8])}."

        m_open = re.match(r"^(?:open|launch|start)\s+(?:my\s+|the\s+)?([\w .&()'+\-]{1,45}?)(?:\s+app|\s+application)?$", low)
        if m_open:
            app_name = m_open.group(1).strip()
            if (
                app_name not in ("up", "it", "that", "this", "a", "the", "walking", "listening", "settings", "conversation")
                and not any(w in app_name for w in (" and ", " how ", " what ", " why "))
            ):
                if not bool(self.db.get_setting("computer.allow_app_launch", True)):
                    return "App launching is disabled in RAINA Settings. Right-click me to enable 'Allow App Launching'."
                if self.physical_launcher and bool(self.db.get_setting("robot.physical_app_search", True)):
                    self.physical_launcher(app_name)
                else:
                    self.computer.launch_application(app_name)
                self.db.record_activity("apps", "launch_app", f"Launched '{app_name}'", "ok")
                return f"Opening {app_name} now."

        m_close = re.match(r"^(?:close|quit|exit)\s+(?:my\s+|the\s+)?([\w .&()'+\-]{2,45}?)(?:\s+(?:app|application|program|window))?$", low)
        if m_close:
            target_app = m_close.group(1).strip()
            if target_app not in {"it", "that", "this", "everything", "all", "raina", "settings", "panel"}:
                try:
                    closed = self.computer.close_application(target_app)
                    self.db.record_activity("apps", "close_app", f"Closed {closed}", "ok")
                    return f"Closed {closed}."
                except Exception as exc:
                    return f"Couldn't close {target_app}: {exc}"

        if re.match(r"^(?:list|show|what are|check)(?: the| my)?(?: running)? (?:processes|tasks|programs|running apps)$", low):
            procs = self.computer.list_processes(8)
            return "Top running processes by memory: " + ", ".join(procs) + "." if procs else "Checked running processes."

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

        m_cmd = re.match(r"^(?:run\s+(?:command|powershell|cmd|script)|execute\s+command|powershell)\s+(.+)$", stripped, re.IGNORECASE)
        if m_cmd:
            res = self.computer.execute_command(m_cmd.group(1))
            out = str(res.get("output") or "Command completed.").strip()
            self.db.record_activity("os", "execute_command", m_cmd.group(1)[:80], "ok" if res.get("success") else "warn")
            return out[:320]

        return None

    def _execute_ai_tags(self, reply_text: str) -> str:
        """Executes any `[ACTION: tool_name({...})]` and `[MEMORY: fact]` tags emitted by local Llama."""
        notes: list[str] = []

        # Verified local memory tags (`[MEMORY: ...]`) -> only saved if SQLite commit succeeds!
        for mem_match in MEMORY_TAG_RE.finditer(reply_text):
            fact = mem_match.group(1).strip()
            if fact:
                try:
                    self.db.add_memory("preference", fact, "learned_context")
                except Exception:
                    pass

        for match in ACTION_TAG_RE.finditer(reply_text):
            tool = match.group(1).strip().lower()
            raw_json = (match.group(2) or "{}").strip()
            try:
                args = json.loads(raw_json) if raw_json else {}
            except Exception:
                args = {}
            try:
                if tool == "open_application" and args.get("app"):
                    self.computer.launch_application(str(args["app"]))
                    notes.append(f"Opened {args['app']}.")
                elif tool == "close_application" and args.get("app"):
                    self.computer.close_application(str(args["app"]))
                    notes.append(f"Closed {args['app']}.")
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
                notes.append(f"Action notice: {exc}")

        cleaned = MEMORY_TAG_RE.sub("", ACTION_TAG_RE.sub("", reply_text)).strip()
        if notes and not cleaned:
            return " ".join(notes)
        if notes:
            return f"{cleaned} ({' '.join(notes)})"
        return cleaned

    def _try_user_profile_command(self, stripped: str, low: str) -> str | None:
        """Handles multi-user profile creation/switching, user identity queries, and learned-preference corrections."""
        # A. "Who am I?" / "Whose profile is active?" / "What have you learned about me?"
        if re.match(
            r"^(?:who am i|what(?:'s| is) my name|whose profile is (?:this|active)|which user (?:am i|is active)|what have you learned about me|how do i communicate)$",
            low,
        ):
            prof = self.db.get_user_profile()
            if prof["user_id"] == "default" and prof["display_name"] == "Guest":
                return (
                    "You're currently on the Guest profile—I never assume everyone is Maurice! "
                    "Tell me your name anytime (for example, 'Hi, I'm Sarah') and I'll set up your own personal profile."
                )
            hum_lbl = "loves humour & wit" if prof["humour_score"] >= 0.62 else ("straightforward / low-joke" if prof["humour_score"] <= 0.30 else "balanced & playful")
            form_lbl = "casual & friendly" if prof["formality_score"] <= 0.35 else ("polished & professional" if prof["formality_score"] >= 0.68 else "warm & clear")
            verb_lbl = "short & punchy" if prof["verbosity_score"] <= 0.35 else ("thorough & detailed" if prof["verbosity_score"] >= 0.68 else "adaptive length")
            ints = f" Interests: {', '.join(prof['interests'][:5])}." if prof.get("interests") else ""
            mems_n = len(self.db.list_memories(limit=50))
            return (
                f"You're {prof['display_name']}! Your personal profile has {mems_n} private memory item(s), "
                f"and I've adapted to your style ({form_lbl}, {verb_lbl}, {hum_lbl}).{ints}"
            )

        # B. List all independent user profiles
        if re.match(r"^(?:list|show)\s+(?:all\s+)?(?:user\s+profiles|users|profiles)|^who (?:all )?uses you$", low):
            uprofs = self.db.list_user_profiles()
            active_uid = self.db.active_user_id()
            labels = [f"{u['display_name']} (active)" if u["user_id"] == active_uid else u["display_name"] for u in uprofs]
            return "Independent user profiles on this device: " + ", ".join(labels) + ". Each user's memories and chats stay completely separate."

        # C. Explicit user corrections ("Correction: ...", "Correct that: ...", "Update my preference: ...", "Actually, I prefer ...", "Forget that I ...")
        if re.match(
            r"^(?:correction\s*[:\-]|correct\s+that\s*[:\-]?|update\s+my\s+(?:profile|preference)s?\s*[:\-]?|forget\s+that\s+i\s+|delete\s+that\s+i\s+|actually\s*,?\s+i\s+(?:prefer|like|love|hate|don'?t\s+like|am\s+not)|actually\s*,?\s+my\s+)",
            low,
        ):
            msg = self.db.correct_learned_info(stripped)
            self.db.record_activity("profile", "user_correction", msg[:120], "ok")
            return msg

        # D. Anonymous "I am a new user" / "I'm not Maurice" / "I'm someone else" (without naming themselves yet)
        if re.match(
            r"^(?:(?:hi|hello|hey)\s*,?\s*)?(?:i(?:'m| am)\s+(?:a\s+new\s+user|a\s+different\s+(?:person|user)|someone\s+else|not\s+maurice)|switch\s+to\s+guest|guest\s+mode)$",
            low,
        ):
            self.db.switch_or_create_user("Guest")
            self.db.record_activity("profile", "switch_guest", "Switched to isolated Guest profile", "ok")
            return "Switched to a fresh, separate profile! What's your name so I can create your own personal space?"

        # E. Explicit profile switch or new-user declaration WITH a name
        declared_name: str | None = None
        trailing_fact: str = ""

        explicit_patterns = (
            r"^(?:switch|change)\s+(?:user|profile|person)\s+(?:to\s+)?([A-Za-z][A-Za-z\s\-']{1,34})$",
            r"^(?:new\s+user|create\s+(?:user|profile)(?:\s+for)?)\s*[:\-]?\s*([A-Za-z][A-Za-z\s\-']{1,34})$",
            r"^(?:(?:hi|hello|hey)\s*,?\s*)?(?:i(?:'m| am)\s+(?:not\s+\w+\s*,?\s*)?(?:a\s+new\s+user|a\s+different\s+person)\s*(?:,\s*|\s+and\s+|\s+named\s+|\s*[:\-]\s*)?(?:i(?:'m| am)|my\s+name\s+is)?\s*)([A-Za-z][A-Za-z\s\-']{1,34})$",
        )
        for pat in explicit_patterns:
            m_ex = re.match(pat, stripped, flags=re.IGNORECASE)
            if m_ex:
                declared_name = _clean_candidate_person_name(m_ex.group(1))
                break

        # F. Natural self-introduction ("My name is Sarah", "Hi, I'm Sarah", "This is Alex speaking", "Call me Sam")
        if declared_name is None:
            m_intro = re.match(
                r"^(?:(?:hi|hello|hey|greetings|good\s+(?:morning|afternoon|evening))\s*[!,.\-]?\s*)?"
                r"(?:i\s+am\s+not\s+[a-z]+\s*[,.]\s*)?"
                r"(?:my\s+name\s+is|call\s+me|this\s+is|it(?:'s| is)\s+me\s*,?|i(?:'m| am))"
                r"\s+([A-Za-z][A-Za-z\-']{1,20}(?:\s+[A-Za-z][A-Za-z\-']{1,20})?)"
                r"(?:\s+speaking|\s+here)?"
                r"(?:\s*(?:,|\.|and\s+i\b|—|-)\s*(.*))?$",
                stripped,
                flags=re.IGNORECASE,
            )
            if m_intro:
                cand_raw = m_intro.group(1).strip()
                rest_raw = (m_intro.group(2) or "").strip()
                # Prevent two-word capture where word 2 is a verb/conjunction ("Sarah and", "Alex working")
                cand_words = cand_raw.split()
                if len(cand_words) == 2 and cand_words[1].lower() in NON_NAME_WORDS:
                    rest_raw = f"{cand_words[1]} {rest_raw}".strip()
                    cand_raw = cand_words[0]
                declared_name = _clean_candidate_person_name(cand_raw)
                trailing_fact = rest_raw

        if declared_name:
            prof = self.db.switch_or_create_user(declared_name)
            if trailing_fact:
                norm_fact = trailing_fact if trailing_fact.lower().startswith("i ") else f"I {trailing_fact}"
                self.db.learn_communication_habits(norm_fact, prof["user_id"])
                if len(norm_fact) >= 6:
                    try:
                        self.db.add_memory("personal", norm_fact.rstrip(".!"), user_id=prof["user_id"])
                    except Exception:
                        pass
            self.db.record_activity(
                "profile",
                "user_created" if prof.get("created_new") else "user_switched",
                f"Active user -> {prof['display_name']} ({prof['user_id']})",
                "ok",
            )
            if prof.get("created_new"):
                return (
                    f"Great to meet you, {prof['display_name']}! I've created your own independent profile—your memories, "
                    "conversations, and communication preferences stay completely yours. What are we up to today?"
                )
            mems_cnt = len(self.db.list_memories(limit=50, user_id=prof["user_id"]))
            mem_hint = f" I have your {mems_cnt} personal memory note(s) loaded." if mems_cnt else ""
            return f"Welcome back, {prof['display_name']}! Switched to your personal profile.{mem_hint} How can I help?"

        return None

    def _build_messages_payload(self, user_text: str, active_style: str, strict_direct: bool = False) -> list[dict[str, str]]:
        _, _, style_directive = RESPONSE_STYLES.get(active_style, RESPONSE_STYLES["Natural Conversation"])
        effort_mode = str(self.db.get_setting("ai.effort_level", "balanced")).lower()
        _, _, eff_directive = EFFORT_PROFILES.get(effort_mode, EFFORT_PROFILES["balanced"])

        persona_brief = self.db.describe_user_persona_prompt()
        mems = self.db.retrieve_memories(user_text, limit=6)
        mem_block = ("\nActive User's Private Saved Memories:\n" + "\n".join(f"- {m['content']}" for m in mems)) if mems else ""
        rag_context = self.query_local_docs_rag(user_text, top_k=2)
        rag_block = f"\nRelevant Local Documents:\n{rag_context}" if rag_context else ""

        sys_text = (
            "Your name is RAINA (never call yourself Reno, Rainer, Trainer, or RYNA).\n"
            f"{persona_brief}\n"
            "Core Operating Rules:\n"
            "1. Answer the user's actual question, topic, or task DIRECTLY right from the first sentence.\n"
            "2. NEVER assume everyone talking to you is Maurice—address only the Active User shown above, and NEVER mix another user's facts.\n"
            "3. NEVER repeat a scripted self-introduction ('I'm RAINA, a local AI...') unless specifically asked who you are.\n"
            "4. Be genuinely conversational, expressive, and natural—never sound like a stiff command terminal. When appropriate "
            "for this user's humour preference, feel free to drop an occasional witty remark, playful reaction, or light joke naturally without overdoing it.\n"
            "5. You ARE fully able and happy to help with local AI assistants, programming, teaching, troubleshooting, "
            "computer hardware, desktop automation, and general knowledge.\n"
            "6. Never claim you permanently saved something to memory unless the user asked you to remember it.\n"
            f"Active Conversational Mode ({active_style}): {style_directive} {eff_directive}"
            f"{mem_block}{rag_block}"
        )
        if strict_direct:
            sys_text += "\nIMPORTANT: Do NOT introduce yourself. Directly answer the user's exact prompt below."

        messages: list[dict[str, str]] = [{"role": "system", "content": sys_text}]
        if not strict_direct:
            for turn in self.db.recent_messages(limit=6):
                messages.append({"role": turn["role"], "content": turn["content"]})
        messages.append({"role": "user", "content": user_text})
        return messages

    def _postprocess_reply(self, raw_reply: str) -> str:
        txt = strip_ansi(raw_reply)
        txt = THINK_TAG_RE.sub("", txt)
        txt = txt.replace("[end of text]", "").replace("<|im_end|>", "").replace("<|endoftext|>", "")
        txt = re.sub(r"\bI(?:'m| am)\s+(?:Reno|Rainer|Trainer|Ryna)\b", "I'm RAINA", txt, flags=re.IGNORECASE)
        txt = re.sub(r"\bmy name is\s+(?:Reno|Rainer|Trainer|Ryna)\b", "my name is RAINA", txt, flags=re.IGNORECASE)
        return self._execute_ai_tags(txt).strip()

    def _learn_user_turn_once(self, text: str) -> dict[str, Any]:
        uid = self.db.active_user_id()
        now = time.monotonic()
        prev = getattr(self, "_last_learned_sig", ("", "", 0.0))
        if prev[0] == uid and prev[1] == text and (now - prev[2]) < 2.5:
            return self.db.get_user_profile(uid)
        self._last_learned_sig = (uid, text, now)
        return self.db.learn_communication_habits(text, uid)

    # --- Streaming Local Inference (`llama-server.exe` SSE primary + `llama-completion.exe` fallback) ---
    def stream_llama_cpp(
        self,
        user_text: str,
        on_delta: Callable[[str], None] | None = None,
    ) -> str:
        clean_user = strip_ansi(user_text).strip()
        if not clean_user:
            return ""

        uprof = self._learn_user_turn_once(clean_user)
        s = self.db.get_all_settings()
        active_style = select_response_style(
            clean_user,
            configured_style=str(s.get("response.style", "Natural Conversation")),
            auto_enabled=bool(s.get("response.auto_style", True)),
        )
        self.last_active_style = active_style

        effort_mode = str(s.get("ai.effort_level", "balanced")).lower()
        eff_tokens, eff_temp, _ = EFFORT_PROFILES.get(effort_mode, EFFORT_PROFILES["balanced"])
        if float(uprof.get("humour_score", 0.5)) >= 0.62 and active_style == "Natural Conversation":
            eff_temp = min(0.68, eff_temp + 0.08)
        max_tokens = int(s.get("ai.max_tokens", eff_tokens))
        if active_style == "Brief Mode" or float(uprof.get("verbosity_score", 0.5)) <= 0.30:
            max_tokens = min(max_tokens, 110)
        elif active_style in ("Teaching Mode", "Technical Mode") or float(uprof.get("verbosity_score", 0.5)) >= 0.70:
            max_tokens = max(max_tokens, 360)

        prev_msgs = self.db.recent_messages(limit=2)
        last_assistant = prev_msgs[-1]["content"].strip().lower() if prev_msgs and prev_msgs[-1]["role"] == "assistant" else ""

        messages = self._build_messages_payload(clean_user, active_style, strict_direct=False)
        reply = self._generate_from_local_engine(messages, max_tokens=max_tokens, temperature=eff_temp, on_delta=on_delta)
        clean_reply = self._postprocess_reply(reply)

        # Anti-repetition / anti-refusal guard: if small model echoed last turn or emitted old canned refusal, retry directly
        if not self.voice.is_interrupted() and (
            REPETITIVE_INTRO_RE.search(clean_reply)
            or (last_assistant and len(clean_reply) > 30 and clean_reply.lower() == last_assistant)
        ):
            direct_msgs = self._build_messages_payload(clean_user, active_style, strict_direct=True)
            retry = self._generate_from_local_engine(direct_msgs, max_tokens=max_tokens, temperature=min(0.7, eff_temp + 0.15), on_delta=None)
            clean_retry = self._postprocess_reply(retry)
            if clean_retry:
                clean_reply = clean_retry

        if clean_reply and not self.voice.is_interrupted():
            self.db.add_message("user", clean_user)
            self.db.add_message("assistant", clean_reply)
            self.db.record_activity("ai", "llama_reply", f"[{active_style}] {clean_reply[:110]}", "ok")
        return clean_reply

    def _generate_from_local_engine(
        self,
        messages: list[dict[str, str]],
        max_tokens: int,
        temperature: float,
        on_delta: Callable[[str], None] | None,
    ) -> str:
        port = self._ensure_llama_server()
        if port is not None:
            out = self._stream_via_llama_server(port, messages, max_tokens, temperature, on_delta)
            if out:
                return out
        return self._stream_via_llama_completion(messages, max_tokens, temperature, on_delta)

    def _stream_via_llama_server(
        self,
        port: int,
        messages: list[dict[str, str]],
        max_tokens: int,
        temperature: float,
        on_delta: Callable[[str], None] | None,
    ) -> str:
        payload = json.dumps({
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "repeat_penalty": 1.18,
            "presence_penalty": 0.30,
            "stream": True,
        }).encode("utf-8")

        acc = ""
        in_think = False
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=45.0)
        with self._proc_lock:
            self._active_http_conn = conn
        try:
            conn.request("POST", "/v1/chat/completions", body=payload, headers={"Content-Type": "application/json"})
            resp = conn.getresponse()
            if resp.status != 200:
                return ""
            while True:
                if self.voice.is_interrupted():
                    break
                raw_line = resp.fp.readline()
                if not raw_line:
                    break
                line = raw_line.decode("utf-8", errors="ignore").strip()
                if not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    ev = json.loads(data_str)
                    delta = ((ev.get("choices") or [{}])[0].get("delta") or {}).get("content") or ""
                except Exception:
                    continue
                if not delta:
                    continue
                acc += delta
                if "<think>" in acc and "</think>" not in acc:
                    in_think = True
                    continue
                if in_think and "</think>" in acc:
                    in_think = False
                    continue
                if on_delta and "[ACTION:" not in acc and "[MEMORY:" not in acc:
                    on_delta(delta)
        except Exception:
            pass
        finally:
            with self._proc_lock:
                self._active_http_conn = None
            try:
                conn.close()
            except Exception:
                pass
        return acc

    def _stream_via_llama_completion(
        self,
        messages: list[dict[str, str]],
        max_tokens: int,
        temperature: float,
        on_delta: Callable[[str], None] | None,
    ) -> str:
        bin_path = self.llama_completion_bin()
        model_path = self.active_gguf_path()
        if not bin_path or not model_path:
            msg = "Local Llama engine or GGUF model is missing. Place a .gguf model in models/installed/."
            if on_delta:
                on_delta(msg)
            return msg

        prompt_parts = [f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in messages]
        prompt_parts.append("<|im_start|>assistant\n")
        tf = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
        tf.write("".join(prompt_parts))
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
            "--temp", f"{temperature:.2f}",
            "--repeat-penalty", "1.18",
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
                piece = strip_ansi(piece)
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
            try:
                if proc.stdout:
                    proc.stdout.close()
            except Exception:
                pass
            Path(tf.name).unlink(missing_ok=True)
        return acc

    def ask_sync(self, text: str) -> str:
        direct = self.try_direct_os_command(text)
        if direct is not None:
            return direct
        return self.stream_llama_cpp(text, on_delta=None) or "Done."

    # --- PC Benchmark, Offline BM25 Document RAG & Smart Search ---
    def run_pc_benchmark(self) -> str:
        tel = self.sample_live_telemetry(include_cpu=True)
        info = self.active_model_info()
        if not info:
            return f"PC Scan: RAM {tel['ram_used_gb']}/{tel['ram_total_gb']} GB ({tel['ram_percent']}%), Disk {tel['disk_free_gb']} GB free."
        t0 = time.perf_counter()
        out_txt = self._generate_from_local_engine(
            [{"role": "user", "content": "Count from 1 to 20 concisely."}],
            max_tokens=40,
            temperature=0.1,
            on_delta=None,
        )
        elapsed = max(0.05, time.perf_counter() - t0)
        approx_tokens = max(8, int(len(out_txt.split()) * 1.33))
        tps = round(approx_tokens / elapsed, 1)
        summary = (
            f"PC Benchmark: {tps} tok/s on {info['label']} (Offline Llama) | "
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

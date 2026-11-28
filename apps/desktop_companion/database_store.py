"""Thread-safe Local SQLite Store for RAINA (Settings, Profiles, `.rainapkg`, Memories, Notes/Timers & Activity).

Author: Arinde Maurice
Combines full RYNA v1.0.0 persistence (WAL mode, persistent memories with secret redaction,
notes & due reminders/timers, activity log, hot backup) with RAINA's SHA-256 `.rainapkg` profiles.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import threading
import uuid
from typing import Any

SECRET_PATTERNS = [
    re.compile(r"\b(password|passwd|pwd|secret|token|api[_\s-]?key|private[_\s-]?key)\s*[:=]\s*\S+", re.IGNORECASE),
    re.compile(r"\b(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z\-_]{20,}|AKIA[0-9A-Z]{16})\b"),
    re.compile(r"-----BEGIN [A-Z ]+PRIVATE KEY-----"),
]

DEFAULT_SETTINGS: dict[str, Any] = {
    # Robot Avatar & Appearance (Exact RYNA defaults + RAINA multi-format & custom colors)
    "robot.format": "ryna_classic",  # ryna_classic | astra_hover_pod | aero_bipedal | cyber_analyst | vector_*
    "robot.accessory": "none",
    "robot.material": "cosmic_nebula",
    "robot.position_mode": "floating",
    "robot.size": 170,
    "robot.x": -1,
    "robot.y": -1,
    "robot.transparency": 0.98,
    "robot.always_on_top": True,
    "robot.walk_enabled": True,
    "robot.physical_app_search": True,
    "robot.startup_enabled": False,
    "robot.left_click_settings": True,
    "desktop.accent_color": "original",
    "desktop.chassis_hue_shift": 0,
    "colors.primary_shell": "#F6F9FF",
    "colors.secondary_trim": "#1A2352",
    "colors.eye_glow": "#22D3EE",
    "colors.core_aura": "#7B61FF",
    "colors.holo_hud": "#22D3EE",
    # Voice & Personality (100% Offline SAPI / Piper + faster-whisper)
    "voice.enabled": True,
    "voice.auto_speak": True,
    "voice.mode": "push_to_talk",  # push_to_talk | continuous
    "voice.wake_word": "Hey RAINA",
    "voice.selected_voice": "Microsoft Zira Desktop",
    "voice.pitch": 0,
    "voice.speech_speed": 1.0,
    "voice.volume": 95,
    "voice.personality": "Calm",
    # Behaviour & Full Windows Device Control (from updated RYNA)
    "behaviour.quiet_mode": False,
    "computer.allowed_root": ".",
    "computer.allow_app_launch": True,
    "computer.allow_screen_vision": True,
    "computer.allow_input_control": True,
    "computer.allow_full_device_access": True,
    "permissions.full_device_access": True,
    "memory.enabled": True,
    "privacy.redact_secrets": True,
    # Local AI (llama.cpp GGUF — zero cloud APIs!)
    "ai.local_gguf": "auto",
    "ai.effort_level": "balanced",
    "ai.max_tokens": 180,
    "profile.active": "Default",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def contains_secret(text: str) -> bool:
    return any(p.search(text) for p in SECRET_PATTERNS)


class RainaDatabase:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.executescript(
                """
                PRAGMA journal_mode = WAL;
                PRAGMA busy_timeout = 5000;

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS profiles (
                    name TEXT PRIMARY KEY,
                    settings_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    category TEXT NOT NULL,
                    memory_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    normalized_hash TEXT NOT NULL,
                    confidence REAL NOT NULL DEFAULT 0.85,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_memories_hash ON memories(normalized_hash);

                CREATE TABLE IF NOT EXISTS notes (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    remind_at TEXT,
                    completed INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS activity_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            now = utc_now()
            for k, v in DEFAULT_SETTINGS.items():
                self._conn.execute(
                    "INSERT OR IGNORE INTO settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                    (k, json.dumps(v), now),
                )
            self._conn.execute(
                "INSERT OR IGNORE INTO profiles(name, settings_json, updated_at) VALUES (?, ?, ?)",
                ("Default", json.dumps(DEFAULT_SETTINGS), now),
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass

    def backup_to(self, destination: Path) -> Path:
        dest = Path(destination)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            dst = sqlite3.connect(str(dest))
            try:
                self._conn.backup(dst)
            finally:
                dst.close()
        return dest

    # --- Settings ---
    def get_setting(self, key: str, default: Any = None) -> Any:
        with self._lock:
            row = self._conn.execute("SELECT value_json FROM settings WHERE key = ?", (key,)).fetchone()
            return json.loads(row["value_json"]) if row else default

    def get_all_settings(self) -> dict[str, Any]:
        with self._lock:
            rows = self._conn.execute("SELECT key, value_json FROM settings").fetchall()
            out = dict(DEFAULT_SETTINGS)
            for r in rows:
                out[r["key"]] = json.loads(r["value_json"])
            return out

    def set_setting(self, key: str, value: Any) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                (key, json.dumps(value), utc_now()),
            )
            self._conn.commit()

    def update_settings(self, updates: dict[str, Any]) -> None:
        now = utc_now()
        with self._lock:
            for k, v in updates.items():
                self._conn.execute(
                    "INSERT OR REPLACE INTO settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                    (k, json.dumps(v), now),
                )
            self._conn.commit()

    def reset_to_defaults(self) -> None:
        self.update_settings(DEFAULT_SETTINGS)

    # --- Profiles & SHA-256 Verified .rainapkg ---
    def list_profiles(self) -> list[str]:
        with self._lock:
            rows = self._conn.execute("SELECT name FROM profiles ORDER BY name ASC").fetchall()
            names = [r["name"] for r in rows]
            return names or ["Default"]

    def save_profile(self, name: str) -> None:
        snap = self.get_all_settings()
        snap["profile.active"] = name
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO profiles(name, settings_json, updated_at) VALUES (?, ?, ?)",
                (name, json.dumps(snap, sort_keys=True), utc_now()),
            )
            self._conn.commit()

    def load_profile(self, name: str) -> bool:
        with self._lock:
            row = self._conn.execute("SELECT settings_json FROM profiles WHERE name = ?", (name,)).fetchone()
        if not row:
            return False
        data = json.loads(row["settings_json"])
        if isinstance(data, dict):
            self.update_settings(data)
            return True
        return False

    def export_rainapkg_file(self, target_file: Path, profile_name: str | None = None) -> str:
        snap = self.get_all_settings()
        pname = (profile_name or str(snap.get("profile.active", "Default"))).strip() or "Default"
        snap["profile.active"] = pname
        canonical_payload = json.dumps(snap, sort_keys=True, separators=(",", ":"))
        sha256_hex = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()
        envelope = {
            "schema": "raina.profile.v1",
            "author": "Arinde Maurice",
            "profile_name": pname,
            "sha256": sha256_hex,
            "settings": snap,
        }
        target_file.parent.mkdir(parents=True, exist_ok=True)
        target_file.write_text(json.dumps(envelope, indent=2, sort_keys=True), encoding="utf-8")
        return sha256_hex

    def import_rainapkg_file(self, pkg_file: Path) -> str:
        raw = json.loads(pkg_file.read_text(encoding="utf-8"))
        if raw.get("schema") != "raina.profile.v1" or not isinstance(raw.get("settings"), dict):
            raise ValueError("Invalid .rainapkg schema")
        settings = raw["settings"]
        expected_sha = str(raw.get("sha256", ""))
        canonical_payload = json.dumps(settings, sort_keys=True, separators=(",", ":"))
        actual_sha = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()
        if actual_sha != expected_sha:
            raise ValueError("SHA-256 integrity mismatch: .rainapkg file was modified or corrupted")
        pname = str(raw.get("profile_name") or settings.get("profile.active") or "Imported").strip()
        settings["profile.active"] = pname
        self.update_settings(settings)
        self.save_profile(pname)
        return pname

    # --- Persistent Memories (from RYNA MemoryEngine) ---
    def add_memory(self, category: str, content: str, memory_type: str = "confirmed_fact") -> dict[str, Any]:
        cleaned = content.strip()
        if not cleaned:
            raise ValueError("Memory content cannot be empty.")
        if bool(self.get_setting("privacy.redact_secrets", True)) and contains_secret(cleaned):
            raise ValueError("Refused to store password, API key, or secret in memory.")
        norm = re.sub(r"\s+", " ", cleaned.lower())
        nhash = hashlib.sha256(f"{category}:{norm}".encode("utf-8")).hexdigest()
        now = utc_now()
        with self._lock:
            existing = self._conn.execute("SELECT * FROM memories WHERE normalized_hash = ?", (nhash,)).fetchone()
            if existing:
                self._conn.execute("UPDATE memories SET updated_at = ? WHERE id = ?", (now, existing["id"]))
                self._conn.commit()
                return dict(existing)
            mid = f"mem_{uuid.uuid4().hex[:10]}"
            self._conn.execute(
                "INSERT INTO memories(id, category, memory_type, content, normalized_hash, confidence, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 0.9, ?, ?)",
                (mid, category, memory_type, cleaned, nhash, now, now),
            )
            self._conn.commit()
            return {"id": mid, "category": category, "memory_type": memory_type, "content": cleaned}

    def retrieve_memories(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        if not bool(self.get_setting("memory.enabled", True)):
            return []
        q_toks = set(re.findall(r"[a-z0-9]{2,}", query.lower()))
        with self._lock:
            rows = [dict(r) for r in self._conn.execute("SELECT * FROM memories ORDER BY updated_at DESC LIMIT 200").fetchall()]
        scored: list[tuple[int, dict[str, Any]]] = []
        for r in rows:
            toks = set(re.findall(r"[a-z0-9]{2,}", r["content"].lower()))
            ov = len(q_toks & toks)
            if ov > 0 or (not q_toks) or r["category"] == "personal":
                scored.append((ov, r))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [x[1] for x in scored[:limit]]

    # --- Notes, Timers & Reminders (from RYNA) ---
    def create_note(self, title: str, content: str, remind_at: str | None = None) -> dict[str, Any]:
        nid = f"note_{uuid.uuid4().hex[:10]}"
        now = utc_now()
        with self._lock:
            self._conn.execute(
                "INSERT INTO notes(id, title, content, remind_at, completed, created_at, updated_at) VALUES (?, ?, ?, ?, 0, ?, ?)",
                (nid, title.strip() or "Note", content, remind_at, now, now),
            )
            self._conn.commit()
        return {"id": nid, "title": title, "content": content, "remind_at": remind_at, "completed": False}

    def list_notes(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM notes ORDER BY updated_at DESC LIMIT ?", (limit,)).fetchall()
            return [{**dict(r), "completed": bool(r["completed"])} for r in rows]

    def check_due_reminders(self) -> list[dict[str, Any]]:
        now_iso = utc_now()
        due: list[dict[str, Any]] = []
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM notes WHERE completed = 0 AND remind_at IS NOT NULL AND remind_at <= ?",
                (now_iso,),
            ).fetchall()
            for r in rows:
                self._conn.execute("UPDATE notes SET completed = 1, updated_at = ? WHERE id = ?", (now_iso, r["id"]))
                due.append(dict(r))
            if due:
                self._conn.commit()
        return due

    # --- Messages & Activity ---
    def add_message(self, role: str, content: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO messages(role, content, created_at) VALUES (?, ?, ?)",
                (role, content, utc_now()),
            )
            self._conn.commit()

    def recent_messages(self, limit: int = 8) -> list[dict[str, str]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT role, content, created_at FROM messages ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in reversed(rows)]

    def record_activity(self, category: str, event_type: str, summary: str, status: str = "ok") -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO activity_logs(category, event_type, summary, status, created_at) VALUES (?, ?, ?, ?, ?)",
                (category, event_type, summary, status, utc_now()),
            )
            self._conn.commit()

    def list_activity(self, limit: int = 12) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT category, event_type, summary, status, created_at FROM activity_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def stats(self) -> dict[str, int]:
        with self._lock:
            msgs = int(self._conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0])
            logs = int(self._conn.execute("SELECT COUNT(*) FROM activity_logs").fetchone()[0])
            profs = int(self._conn.execute("SELECT COUNT(*) FROM profiles").fetchone()[0])
            mems = int(self._conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0])
            notes = int(self._conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0])
            return {"messages": msgs, "activity_logs": logs, "profiles": profs, "memories": mems, "notes": notes}

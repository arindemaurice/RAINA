"""Thread-safe Local SQLite Store for RAINA (Multi-User Isolated Profiles, Communication Learning, `.rainapkg`, Memories, Notes/Timers & History).

Author: Arinde Maurice
Provides:
- Independent per-user profiles (`user_profiles`) with strict `user_id` isolation across `memories`, `messages`, and `notes`
  so one person's memories, preferences, and conversations NEVER leak into another user's profile.
- Adaptive per-user communication-style learning (humour appetite, casual vs professional formality, concise vs detailed
  verbosity, interests, and favorite expressions) + explicit user correction support (`correct_learned_info`).
- WAL-mode local SQLite persistence, SHA-256 `.rainapkg` profiles, secret-redacted local memory CRUD, and anti-echo history.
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

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[a-zA-Z]")

SECRET_PATTERNS = [
    re.compile(r"\b(password|passwd|pwd|secret|token|api[_\s-]?key|private[_\s-]?key)\s*[:=]\s*\S+", re.IGNORECASE),
    re.compile(r"\b(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z\-_]{20,}|AKIA[0-9A-Z]{16})\b"),
    re.compile(r"-----BEGIN [A-Z ]+PRIVATE KEY-----"),
]

DEFAULT_SETTINGS: dict[str, Any] = {
    # Robot Avatar & Appearance (100% RAINA identity)
    "robot.format": "raina_classic",
    "robot.accessory": "none",
    "robot.material": "cosmic_nebula",
    "robot.position_mode": "floating",
    "robot.size": 176,
    "robot.x": -1,
    "robot.y": -1,
    "robot.transparency": 0.98,
    "robot.always_on_top": True,
    "robot.walk_enabled": True,
    "robot.physical_app_search": True,
    "robot.startup_enabled": False,
    # Interaction: Left-Click = Speak/Talk, Right-Click = Settings Panel
    "robot.left_click_talk": True,
    "desktop.accent_color": "original",
    "desktop.chassis_hue_shift": 0,
    "colors.primary_shell": "#F6F9FF",
    "colors.secondary_trim": "#1A2352",
    "colors.eye_glow": "#22D3EE",
    "colors.core_aura": "#7B61FF",
    "colors.holo_hud": "#22D3EE",
    # Conversational Response Style (8 Styles + Auto Selection)
    "response.style": "Natural Conversation",
    "response.auto_style": True,
    # Voice, Always-On Local Wake Word, Microphone & Speaker Selection (100% Offline)
    "voice.enabled": True,
    "voice.auto_speak": True,
    "voice.wake_word_enabled": True,
    "voice.wake_word": "Hello RAINA",
    "voice.wake_sensitivity": "balanced",
    "voice.focus_mode": True,
    "voice.stt_model": "auto",
    "voice.continuous_session": True,
    "voice.mode": "continuous",
    "voice.noise_suppression": True,
    "mobile.bridge_enabled": False,
    "voice.selected_voice": "Microsoft Zira Desktop",
    "voice.mic_device": "default",
    "voice.speaker_device": "default",
    "voice.pitch": 0,
    "voice.speech_speed": 1.0,
    "voice.volume": 95,
    # Behaviour & Desktop Permissions
    "behaviour.quiet_mode": False,
    "computer.allowed_root": ".",
    "computer.allow_app_launch": True,
    "computer.allow_screen_vision": True,
    "computer.allow_input_control": True,
    "computer.allow_terminal_commands": True,
    "computer.allow_file_management": True,
    "permissions.confirm_destructive": True,
    "memory.enabled": True,
    "privacy.redact_secrets": True,
    # Local Llama Engine Configuration (Zero Cloud APIs!)
    "ai.local_gguf": "auto",
    "ai.effort_level": "balanced",
    "ai.max_tokens": 280,
    "ai.context_size": 4096,
    "ai.gpu_layers": 0,
    "ai.temperature": 0.52,
    # Active Visual/Settings Profile & Active Independent User Identity (Never assumes Maurice!)
    "profile.active": "Default",
    "user.active_id": "default",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def strip_ansi(text: str) -> str:
    return ANSI_ESCAPE_RE.sub("", str(text or "")).strip()


def contains_secret(text: str) -> bool:
    return any(p.search(text) for p in SECRET_PATTERNS)


def normalize_user_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", str(name or "").strip().lower()).strip("_")
    return slug or "default"


def _clamp(val: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return round(max(lo, min(hi, float(val))), 3)


class RainaDatabase:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        self._sanitize_legacy_data()

    def _ensure_column(self, table: str, column: str, ddl: str) -> None:
        cols = {r["name"] for r in self._conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            self._conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")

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

                CREATE TABLE IF NOT EXISTS user_profiles (
                    user_id TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL,
                    identity_bio TEXT NOT NULL DEFAULT '',
                    interests_json TEXT NOT NULL DEFAULT '[]',
                    expressions_json TEXT NOT NULL DEFAULT '[]',
                    humour_score REAL NOT NULL DEFAULT 0.50,
                    formality_score REAL NOT NULL DEFAULT 0.42,
                    verbosity_score REAL NOT NULL DEFAULT 0.50,
                    preferred_style TEXT NOT NULL DEFAULT 'auto',
                    interaction_count INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL DEFAULT 'default',
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL DEFAULT 'default',
                    category TEXT NOT NULL,
                    memory_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    normalized_hash TEXT NOT NULL,
                    confidence REAL NOT NULL DEFAULT 0.90,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_memories_hash ON memories(normalized_hash);

                CREATE TABLE IF NOT EXISTS notes (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL DEFAULT 'default',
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
            # Safely upgrade existing pre-multi-user databases in place
            self._ensure_column("messages", "user_id", "TEXT NOT NULL DEFAULT 'default'")
            self._ensure_column("memories", "user_id", "TEXT NOT NULL DEFAULT 'default'")
            self._ensure_column("notes", "user_id", "TEXT NOT NULL DEFAULT 'default'")
            self._conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_user ON messages(user_id, id)")
            self._conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_user ON memories(user_id, updated_at)")
            self._conn.execute("CREATE INDEX IF NOT EXISTS idx_notes_user ON notes(user_id, remind_at)")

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
            # Neutral default profile — never assumes the speaker is Maurice until introduced!
            self._conn.execute(
                """
                INSERT OR IGNORE INTO user_profiles(
                    user_id, display_name, identity_bio, interests_json, expressions_json,
                    humour_score, formality_score, verbosity_score, preferred_style, interaction_count,
                    created_at, updated_at
                ) VALUES (?, ?, '', '[]', '[]', 0.52, 0.40, 0.50, 'auto', 0, ?, ?)
                """,
                ("default", "Guest", now, now),
            )
            self._conn.commit()

    def _sanitize_legacy_data(self) -> None:
        """Automatically heals legacy DB entries containing ANSI codes, wrong name ('Reno'), or legacy wake words."""
        with self._lock:
            row = self._conn.execute("SELECT value_json FROM settings WHERE key = 'robot.format'").fetchone()
            if row and "ryna" in row["value_json"].lower():
                self._conn.execute(
                    "UPDATE settings SET value_json = ?, updated_at = ? WHERE key = 'robot.format'",
                    (json.dumps("raina_classic"), utc_now()),
                )
            ww = self._conn.execute("SELECT value_json FROM settings WHERE key = 'voice.wake_word'").fetchone()
            if ww and "ryna" in ww["value_json"].lower():
                self._conn.execute(
                    "UPDATE settings SET value_json = ?, updated_at = ? WHERE key = 'voice.wake_word'",
                    (json.dumps("Hello RAINA"), utc_now()),
                )
            self._conn.execute(
                """
                DELETE FROM messages
                WHERE content LIKE '%' || CHAR(27) || '%'
                   OR content LIKE '%I''m Reno%'
                   OR content LIKE '%not able to help you with local assistant%'
                   OR content = 'Thank you for watching!'
                """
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

    # --- Independent Multi-User Profiles & Communication-Habit Learning ---
    def active_user_id(self) -> str:
        uid = str(self.get_setting("user.active_id", "default") or "default").strip()
        return normalize_user_slug(uid)

    def _row_to_user_profile(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        try:
            d["interests"] = json.loads(d.pop("interests_json", "[]") or "[]")
        except Exception:
            d["interests"] = []
        try:
            d["expressions"] = json.loads(d.pop("expressions_json", "[]") or "[]")
        except Exception:
            d["expressions"] = []
        return d

    def get_user_profile(self, user_id: str | None = None) -> dict[str, Any]:
        uid = normalize_user_slug(user_id or self.active_user_id())
        with self._lock:
            row = self._conn.execute("SELECT * FROM user_profiles WHERE user_id = ?", (uid,)).fetchone()
            if row is None:
                now = utc_now()
                disp = "Guest" if uid == "default" else uid.replace("_", " ").title()
                self._conn.execute(
                    """
                    INSERT INTO user_profiles(
                        user_id, display_name, identity_bio, interests_json, expressions_json,
                        humour_score, formality_score, verbosity_score, preferred_style, interaction_count,
                        created_at, updated_at
                    ) VALUES (?, ?, '', '[]', '[]', 0.52, 0.40, 0.50, 'auto', 0, ?, ?)
                    """,
                    (uid, disp, now, now),
                )
                self._conn.commit()
                row = self._conn.execute("SELECT * FROM user_profiles WHERE user_id = ?", (uid,)).fetchone()
            assert row is not None
            return self._row_to_user_profile(row)

    def list_user_profiles(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM user_profiles ORDER BY CASE WHEN user_id = 'default' THEN 1 ELSE 0 END, display_name ASC"
            ).fetchall()
            return [self._row_to_user_profile(r) for r in rows]

    def switch_or_create_user(self, display_name: str) -> dict[str, Any]:
        clean_name = re.sub(r"\s+", " ", strip_ansi(display_name)).strip(" .,!?\"'")
        if not clean_name or clean_name.lower() in ("default", "guest", "anonymous"):
            uid = "default"
            disp = "Guest"
        else:
            uid = normalize_user_slug(clean_name)
            disp = clean_name[0].upper() + clean_name[1:] if clean_name.islower() else clean_name

        now = utc_now()
        created = False
        with self._lock:
            existing = self._conn.execute("SELECT * FROM user_profiles WHERE user_id = ?", (uid,)).fetchone()
            if existing is None:
                created = True
                self._conn.execute(
                    """
                    INSERT INTO user_profiles(
                        user_id, display_name, identity_bio, interests_json, expressions_json,
                        humour_score, formality_score, verbosity_score, preferred_style, interaction_count,
                        created_at, updated_at
                    ) VALUES (?, ?, '', '[]', '[]', 0.52, 0.40, 0.50, 'auto', 0, ?, ?)
                    """,
                    (uid, disp, now, now),
                )
            elif disp != "Guest":
                self._conn.execute(
                    "UPDATE user_profiles SET display_name = ?, updated_at = ? WHERE user_id = ?",
                    (disp, now, uid),
                )
            self._conn.execute(
                "INSERT OR REPLACE INTO settings(key, value_json, updated_at) VALUES ('user.active_id', ?, ?)",
                (json.dumps(uid), now),
            )
            self._conn.commit()

        prof = self.get_user_profile(uid)
        prof["created_new"] = created
        return prof

    def delete_user_profile(self, user_id: str) -> bool:
        uid = normalize_user_slug(user_id)
        if uid == "default":
            return False
        with self._lock:
            self._conn.execute("DELETE FROM memories WHERE user_id = ?", (uid,))
            self._conn.execute("DELETE FROM messages WHERE user_id = ?", (uid,))
            self._conn.execute("DELETE FROM notes WHERE user_id = ?", (uid,))
            cur = self._conn.execute("DELETE FROM user_profiles WHERE user_id = ?", (uid,))
            if self.active_user_id() == uid:
                self._conn.execute(
                    "INSERT OR REPLACE INTO settings(key, value_json, updated_at) VALUES ('user.active_id', ?, ?)",
                    (json.dumps("default"), utc_now()),
                )
            self._conn.commit()
            return cur.rowcount > 0

    def update_user_traits(
        self,
        user_id: str | None = None,
        *,
        identity_bio: str | None = None,
        humour_score: float | None = None,
        formality_score: float | None = None,
        verbosity_score: float | None = None,
        preferred_style: str | None = None,
        add_interest: str | None = None,
        add_expression: str | None = None,
    ) -> dict[str, Any]:
        prof = self.get_user_profile(user_id)
        uid = prof["user_id"]
        bio = prof["identity_bio"] if identity_bio is None else strip_ansi(identity_bio)[:240]
        hum = prof["humour_score"] if humour_score is None else _clamp(humour_score)
        form = prof["formality_score"] if formality_score is None else _clamp(formality_score)
        verb = prof["verbosity_score"] if verbosity_score is None else _clamp(verbosity_score)
        pstyle = prof["preferred_style"] if preferred_style is None else str(preferred_style)

        interests: list[str] = list(prof.get("interests", []))
        if add_interest:
            clean_i = strip_ansi(add_interest).strip(" .,!?")[:60]
            if clean_i and clean_i.lower() not in {x.lower() for x in interests}:
                interests = ([clean_i] + interests)[:12]

        exprs: list[str] = list(prof.get("expressions", []))
        if add_expression:
            clean_e = strip_ansi(add_expression).strip(" .,!?")[:40]
            if clean_e and clean_e.lower() not in {x.lower() for x in exprs}:
                exprs = ([clean_e] + exprs)[:10]

        with self._lock:
            self._conn.execute(
                """
                UPDATE user_profiles
                SET identity_bio = ?, interests_json = ?, expressions_json = ?,
                    humour_score = ?, formality_score = ?, verbosity_score = ?,
                    preferred_style = ?, updated_at = ?
                WHERE user_id = ?
                """,
                (bio, json.dumps(interests), json.dumps(exprs), hum, form, verb, pstyle, utc_now(), uid),
            )
            self._conn.commit()
        return self.get_user_profile(uid)

    def learn_communication_habits(self, user_text: str, user_id: str | None = None) -> dict[str, Any]:
        """Gradually adapts the active user's communication profile from their phrasing, feedback, and interests."""
        clean = strip_ansi(user_text).strip()
        if not clean:
            return self.get_user_profile(user_id)

        prof = self.get_user_profile(user_id)
        uid = prof["user_id"]
        low = clean.lower()

        hum = float(prof["humour_score"])
        form = float(prof["formality_score"])
        verb = float(prof["verbosity_score"])
        add_int: str | None = None
        add_exp: str | None = None

        # 1. Humour & playfulness signals
        if any(p in low for p in ("no jokes", "stop joking", "be serious", "don't joke", "dont joke", "not funny", "stay serious")):
            hum = _clamp(hum - 0.28)
        elif any(p in low for p in ("tell me a joke", "make a joke", "be funnier", "more humor", "more humour", "haha", "lol", "lmao", "funny", "playful", "witty")):
            hum = _clamp(hum + 0.14)

        # 2. Casual vs Professional formality signals
        if any(p in low for p in ("be casual", "talk casually", "chill", "relax", "laid back", "like a friend", "less formal")):
            form = _clamp(form - 0.22)
        elif re.search(r"\b(yo|sup|bro|dude|mate|gonna|wanna|ya)\b", low):
            form = _clamp(form - 0.06)

        if any(p in low for p in ("be professional", "more formal", "formal tone", "executive", "strictly professional", "business tone")):
            form = _clamp(form + 0.28)
        elif any(p in low for p in ("kindly", "elaborate formally", "proposal", "memorandum")):
            form = _clamp(form + 0.07)

        # 3. Short/Concise vs Detailed verbosity signals
        if any(p in low for p in ("keep it short", "shorter answers", "be brief", "too long", "one sentence", "concise", "short answers")):
            verb = _clamp(verb - 0.24)
        elif any(p in low for p in ("more detail", "detailed answers", "in depth", "elaborate", "thoroughly", "longer explanation")):
            verb = _clamp(verb + 0.20)

        # 4. Interests & personal expressions
        m_int = re.search(
            r"\b(?:i (?:really )?(?:love|enjoy|like)|i(?:'m| am) (?:really )?(?:into|interested in|passionate about)|my hobby is)\s+([a-zA-Z0-9\s\-\+#]{3,42})",
            clean,
            re.IGNORECASE,
        )
        if m_int and not any(neg in low for neg in ("don't like", "dont like", "not into", "no jokes")):
            cand = m_int.group(1).split(" and ")[0].strip(" .,!?")
            if cand.lower() not in ("short answers", "detailed answers", "it"):
                add_int = cand

        for expr in ("cheers", "awesome", "sweet", "dope", "brilliant", "spot on", "legend", "howdy", "boss"):
            if re.search(rf"\b{re.escape(expr)}\b", low):
                add_exp = expr
                break

        updated = self.update_user_traits(
            uid,
            humour_score=hum,
            formality_score=form,
            verbosity_score=verb,
            add_interest=add_int,
            add_expression=add_exp,
        )
        with self._lock:
            self._conn.execute(
                "UPDATE user_profiles SET interaction_count = interaction_count + 1, updated_at = ? WHERE user_id = ?",
                (utc_now(), uid),
            )
            self._conn.commit()
        return self.get_user_profile(uid)

    def correct_learned_info(self, correction_text: str, user_id: str | None = None) -> str:
        """Allows the active user to correct, replace, or delete learned memories and communication traits."""
        prof = self.get_user_profile(user_id)
        uid = prof["user_id"]
        clean = strip_ansi(correction_text).strip()
        clean_body = re.sub(
            r"^(?:correction\s*[:\-]?|correct\s+that\s*[:\-]?|update\s+my\s+(?:profile|preference)s?\s*[:\-]?|actually\s*,?\s*)",
            "",
            clean,
            flags=re.IGNORECASE,
        ).strip()
        low = clean_body.lower()

        # Forget / remove specific topic from this user's memories & interests
        m_forget = re.match(r"^(?:forget|delete|remove)\s+(?:that\s+)?(?:i\s+)?(.+)$", clean_body, re.IGNORECASE)
        if m_forget:
            topic = m_forget.group(1).strip(" .,!?").lower()
            toks = [t for t in re.findall(r"[a-z0-9]{3,}", topic) if t not in {"the", "that", "about", "like", "love", "prefer"}]
            removed = 0
            with self._lock:
                rows = self._conn.execute("SELECT id, content FROM memories WHERE user_id = ?", (uid,)).fetchall()
                for r in rows:
                    cl = r["content"].lower()
                    if topic in cl or (toks and all(t in cl for t in toks)):
                        self._conn.execute("DELETE FROM memories WHERE id = ? AND user_id = ?", (r["id"], uid))
                        removed += 1
                kept_interests = [i for i in prof.get("interests", []) if topic not in i.lower() and not (toks and all(t in i.lower() for t in toks))]
                self._conn.execute(
                    "UPDATE user_profiles SET interests_json = ?, updated_at = ? WHERE user_id = ?",
                    (json.dumps(kept_interests), utc_now(), uid),
                )
                self._conn.commit()
            return f"Updated {prof['display_name']}'s profile—removed {removed} matching memory item(s) about '{topic}'."

        # Apply communication trait adjustments inside the correction AND save corrected fact
        self.learn_communication_habits(clean_body, uid)

        # If replacing an earlier fact ("my favorite X is Y, not Z" or "I prefer X instead of Y"), prune the contradicted old fact
        m_not = re.search(r"[,;\s]+\b(?:not|instead of)\s+([a-zA-Z0-9\s\-\+#]{2,30})$", clean_body, re.IGNORECASE)
        pruned = 0
        fact_to_save = clean_body
        if m_not:
            old_term = m_not.group(1).strip(" .,!?").lower()
            fact_to_save = clean_body[: m_not.start()].strip(" ,.;:-")
            if len(old_term) >= 2:
                with self._lock:
                    cur = self._conn.execute(
                        "DELETE FROM memories WHERE user_id = ? AND lower(content) LIKE ?",
                        (uid, f"%{old_term}%"),
                    )
                    pruned = int(cur.rowcount)
                    self._conn.commit()

        saved = self.add_memory("preference", fact_to_save or clean_body, memory_type="user_correction", user_id=uid)
        extra = f" (replaced {pruned} older note)" if pruned else ""
        return f"Got it, {prof['display_name']}—I've updated what I know about you: {saved['content']}{extra}."

    def describe_user_persona_prompt(self, user_id: str | None = None) -> str:
        """Builds the active user's personalized identity + adaptive communication-style briefing for RAINA."""
        prof = self.get_user_profile(user_id)
        name = prof["display_name"]
        hum = float(prof["humour_score"])
        form = float(prof["formality_score"])
        verb = float(prof["verbosity_score"])

        who_line = (
            "Active User: Unidentified / Guest (do NOT assume this user is Maurice or anyone else unless they tell you their name)."
            if prof["user_id"] == "default" and name == "Guest"
            else f"Active User Profile: {name} (strictly keep {name}'s conversation and memories separate from any other user)."
        )

        if hum >= 0.62:
            hum_desc = "This user enjoys humour and playful wit—feel free to weave in an occasional clever remark, light joke, or spontaneous reaction naturally when it fits."
        elif hum <= 0.30:
            hum_desc = "This user prefers straightforward, non-joking responses—keep humour minimal and stay focused."
        else:
            hum_desc = "Be warm, expressive, and genuinely conversational—occasionally add a light playful touch or natural reaction when something is interesting, without overdoing it."

        if form <= 0.35:
            form_desc = "Use a relaxed, friendly, casual tone (natural contractions, warm phrasing, zero stiff corporate language)."
        elif form >= 0.62:
            form_desc = "Use a polished, respectful, well-structured professional tone."
        else:
            form_desc = "Balance approachable warmth with clear, intelligent phrasing."

        if verb <= 0.35:
            verb_desc = "Keep answers crisp, punchy, and concise (1–3 sentences unless they ask for code or steps)."
        elif verb >= 0.68:
            verb_desc = "Provide thorough, well-explained answers with helpful context and examples."
        else:
            verb_desc = "Match answer length naturally to the question—snappy for quick chat, thorough for deep questions."

        extras: list[str] = []
        if prof.get("identity_bio"):
            extras.append(f"User Bio: {prof['identity_bio']}")
        if prof.get("interests"):
            extras.append(f"Known Interests: {', '.join(prof['interests'][:6])}")
        if prof.get("expressions"):
            extras.append(f"Familiar Expressions: {', '.join(prof['expressions'][:5])}")

        extra_str = ("\n" + "\n".join(extras)) if extras else ""
        return f"{who_line}\nLearned Communication Adaptation: {hum_desc} {form_desc} {verb_desc}{extra_str}"

    # --- Visual/Settings Profiles & SHA-256 Verified .rainapkg ---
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

    # --- Honest Persistent Per-User Local Memories (Strictly Isolated by user_id!) ---
    def add_memory(
        self,
        category: str,
        content: str,
        memory_type: str = "confirmed_fact",
        user_id: str | None = None,
    ) -> dict[str, Any]:
        cleaned = strip_ansi(content)
        if not cleaned:
            raise ValueError("Memory content cannot be empty.")
        if bool(self.get_setting("privacy.redact_secrets", True)) and contains_secret(cleaned):
            raise ValueError("Refused to store password, API key, or secret in memory.")
        uid = normalize_user_slug(user_id or self.active_user_id())
        norm = re.sub(r"\s+", " ", cleaned.lower())
        nhash = hashlib.sha256(f"{uid}:{category}:{norm}".encode("utf-8")).hexdigest()
        now = utc_now()
        with self._lock:
            existing = self._conn.execute(
                "SELECT * FROM memories WHERE user_id = ? AND normalized_hash = ?",
                (uid, nhash),
            ).fetchone()
            if existing:
                self._conn.execute("UPDATE memories SET updated_at = ? WHERE id = ?", (now, existing["id"]))
                self._conn.commit()
                return {**dict(existing), "verified_saved": True}
            mid = f"mem_{uuid.uuid4().hex[:10]}"
            self._conn.execute(
                """
                INSERT INTO memories(id, user_id, category, memory_type, content, normalized_hash, confidence, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 0.92, ?, ?)
                """,
                (mid, uid, category, memory_type, cleaned, nhash, now, now),
            )
            self._conn.commit()
            check = self._conn.execute("SELECT id FROM memories WHERE id = ? AND user_id = ?", (mid, uid)).fetchone()
            return {
                "id": mid,
                "user_id": uid,
                "category": category,
                "memory_type": memory_type,
                "content": cleaned,
                "verified_saved": bool(check is not None),
            }

    def list_memories(self, limit: int = 50, user_id: str | None = None) -> list[dict[str, Any]]:
        uid = normalize_user_slug(user_id or self.active_user_id())
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT id, user_id, category, memory_type, content, created_at, updated_at
                FROM memories
                WHERE user_id = ?
                ORDER BY updated_at DESC LIMIT ?
                """,
                (uid, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_memory(self, memory_id: str, user_id: str | None = None) -> bool:
        uid = normalize_user_slug(user_id or self.active_user_id())
        with self._lock:
            cur = self._conn.execute("DELETE FROM memories WHERE id = ? AND user_id = ?", (memory_id, uid))
            self._conn.commit()
            return cur.rowcount > 0

    def clear_memories(self, user_id: str | None = None) -> int:
        uid = normalize_user_slug(user_id or self.active_user_id())
        with self._lock:
            cur = self._conn.execute("DELETE FROM memories WHERE user_id = ?", (uid,))
            self._conn.commit()
            return int(cur.rowcount)

    def retrieve_memories(self, query: str, limit: int = 6, user_id: str | None = None) -> list[dict[str, Any]]:
        if not bool(self.get_setting("memory.enabled", True)):
            return []
        uid = normalize_user_slug(user_id or self.active_user_id())
        q_toks = set(re.findall(r"[a-z0-9]{2,}", query.lower()))
        with self._lock:
            rows = [
                dict(r)
                for r in self._conn.execute(
                    "SELECT * FROM memories WHERE user_id = ? ORDER BY updated_at DESC LIMIT 200",
                    (uid,),
                ).fetchall()
            ]
        scored: list[tuple[int, dict[str, Any]]] = []
        for r in rows:
            toks = set(re.findall(r"[a-z0-9]{2,}", r["content"].lower()))
            ov = len(q_toks & toks)
            if ov > 0 or (not q_toks) or r["category"] in ("personal", "preference", "learning"):
                scored.append((ov, r))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [x[1] for x in scored[:limit]]

    # --- Per-User Notes, Timers & Reminders ---
    def create_note(self, title: str, content: str, remind_at: str | None = None, user_id: str | None = None) -> dict[str, Any]:
        uid = normalize_user_slug(user_id or self.active_user_id())
        nid = f"note_{uuid.uuid4().hex[:10]}"
        now = utc_now()
        with self._lock:
            self._conn.execute(
                "INSERT INTO notes(id, user_id, title, content, remind_at, completed, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 0, ?, ?)",
                (nid, uid, title.strip() or "Note", content, remind_at, now, now),
            )
            self._conn.commit()
        return {"id": nid, "user_id": uid, "title": title, "content": content, "remind_at": remind_at, "completed": False}

    def list_notes(self, limit: int = 50, user_id: str | None = None) -> list[dict[str, Any]]:
        uid = normalize_user_slug(user_id or self.active_user_id())
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM notes WHERE user_id = ? ORDER BY updated_at DESC LIMIT ?",
                (uid, limit),
            ).fetchall()
            return [{**dict(r), "completed": bool(r["completed"])} for r in rows]

    def check_due_reminders(self, user_id: str | None = None) -> list[dict[str, Any]]:
        uid = normalize_user_slug(user_id or self.active_user_id())
        now_iso = utc_now()
        due: list[dict[str, Any]] = []
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM notes WHERE user_id = ? AND completed = 0 AND remind_at IS NOT NULL AND remind_at <= ?",
                (uid, now_iso),
            ).fetchall()
            for r in rows:
                self._conn.execute("UPDATE notes SET completed = 1, updated_at = ? WHERE id = ?", (now_iso, r["id"]))
                due.append(dict(r))
            if due:
                self._conn.commit()
        return due

    # --- Per-User Clean, Anti-Echo Conversation History ---
    def add_message(self, role: str, content: str, user_id: str | None = None) -> None:
        cleaned = strip_ansi(content)
        if not cleaned:
            return
        uid = normalize_user_slug(user_id or self.active_user_id())
        with self._lock:
            self._conn.execute(
                "INSERT INTO messages(user_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (uid, role, cleaned, utc_now()),
            )
            self._conn.commit()

    def clear_messages(self, user_id: str | None = None) -> int:
        uid = normalize_user_slug(user_id or self.active_user_id())
        with self._lock:
            cur = self._conn.execute("DELETE FROM messages WHERE user_id = ?", (uid,))
            self._conn.commit()
            return int(cur.rowcount)

    def recent_messages(self, limit: int = 8, user_id: str | None = None) -> list[dict[str, str]]:
        """Returns clean recent messages ONLY for the active user, collapsing any consecutive duplicate assistant replies."""
        uid = normalize_user_slug(user_id or self.active_user_id())
        with self._lock:
            rows = self._conn.execute(
                "SELECT role, content, created_at FROM messages WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (uid, limit * 2),
            ).fetchall()
        chron = [dict(r) for r in reversed(rows)]
        deduped: list[dict[str, str]] = []
        last_assistant = ""
        for msg in chron:
            txt = strip_ansi(msg.get("content", ""))
            if not txt:
                continue
            if msg["role"] == "assistant":
                norm = txt.lower().strip()
                if norm == last_assistant:
                    continue
                last_assistant = norm
            deduped.append({"role": msg["role"], "content": txt, "created_at": msg["created_at"]})
        return deduped[-limit:]

    def record_activity(self, category: str, event_type: str, summary: str, status: str = "ok") -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO activity_logs(category, event_type, summary, status, created_at) VALUES (?, ?, ?, ?, ?)",
                (category, event_type, strip_ansi(summary), status, utc_now()),
            )
            self._conn.commit()

    def list_activity(self, limit: int = 12) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT category, event_type, summary, status, created_at FROM activity_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def stats(self, user_id: str | None = None) -> dict[str, int]:
        uid = normalize_user_slug(user_id or self.active_user_id())
        with self._lock:
            msgs = int(self._conn.execute("SELECT COUNT(*) FROM messages WHERE user_id = ?", (uid,)).fetchone()[0])
            logs = int(self._conn.execute("SELECT COUNT(*) FROM activity_logs").fetchone()[0])
            uprofs = int(self._conn.execute("SELECT COUNT(*) FROM user_profiles").fetchone()[0])
            mems = int(self._conn.execute("SELECT COUNT(*) FROM memories WHERE user_id = ?", (uid,)).fetchone()[0])
            notes = int(self._conn.execute("SELECT COUNT(*) FROM notes WHERE user_id = ?", (uid,)).fetchone()[0])
            return {"messages": msgs, "activity_logs": logs, "profiles": uprofs, "memories": mems, "notes": notes}

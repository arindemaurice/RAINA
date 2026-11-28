"""Automated Verification Suite for RAINA Desktop Robot, RYNA Parity, Custom Colors, Voice & Device Control.

Author: Arinde Maurice
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import inspect
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from apps.desktop_companion.chassis_renderer import apply_ryna_accent_tint, render_pose_set
from apps.desktop_companion.computer_control import RainaComputerController, safe_calculate
from apps.desktop_companion.database_store import RainaDatabase
from apps.desktop_companion.robot_window import RainaDesktopRobot, time_of_day_weights
from apps.desktop_companion.system_bridge import RainaSystemBridge
from apps.desktop_companion.voice_engine import RainaVoiceManager


class TestRainaRobotVoiceAndSettings(unittest.TestCase):
    def test_all_seven_robot_formats_accessories_and_ryna_themes(self) -> None:
        assets_dir = PROJECT_ROOT / "robot" / "appearance" / "assets"
        for fmt in (
            "ryna_classic",
            "astra_hover_pod",
            "aero_bipedal",
            "cyber_analyst",
            "vector_hover_pod",
            "vector_bipedal",
            "vector_analyst",
        ):
            poses = render_pose_set(
                fmt=fmt,
                size_px=184,
                assets_dir=assets_dir,
                shell_hex="#F5E6C8",
                trim_hex="#1F242D",
                eyes_hex="#FFB703",
                core_hex="#FB8500",
                hud_hex="#22D3EE",
                accessory="holo_halo",
                material="cosmic_nebula",
                for_tk_window=True,
                accent_color="#00E5FF",
            )
            for p_name in ("walk_a", "walk_mid", "walk_b", "stand", "think", "sit", "sleep", "blink", "speak"):
                self.assertIn(p_name, poses)
                self.assertEqual(poses[p_name].mode, "RGBA")
                self.assertGreater(poses[p_name].width, 80)

        # Verify RYNA Original vs Colored tint helper
        orig_stand = render_pose_set(
            "ryna_classic", 170, assets_dir, "#F6F9FF", "#1A2352", "#22D3EE", "#7B61FF", "#22D3EE", accent_color="original"
        )["stand"]
        gold_stand = apply_ryna_accent_tint(orig_stand, "#FFAB00")
        self.assertEqual(gold_stand.size, orig_stand.size)

    def test_rainapkg_export_import_profile_isolation_and_tamper_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            db = RainaDatabase(tmp_p / "pkg_test.db")
            db.update_settings({
                "robot.format": "cyber_analyst",
                "robot.accessory": "cyber_headphones",
                "robot.material": "matte_stealth",
                "colors.eye_glow": "#00FFAA",
                "voice.pitch": -3,
            })
            pkg_file = tmp_p / "CyberPro.rainapkg"
            sha = db.export_rainapkg_file(pkg_file, profile_name="CyberPro")
            self.assertEqual(len(sha), 64)

            db.reset_to_defaults()
            self.assertEqual(db.get_setting("robot.format"), "ryna_classic")

            imported_name = db.import_rainapkg_file(pkg_file)
            self.assertEqual(imported_name, "CyberPro")
            self.assertEqual(db.get_setting("robot.format"), "cyber_analyst")
            self.assertEqual(db.get_setting("robot.accessory"), "cyber_headphones")
            self.assertEqual(db.get_setting("colors.eye_glow"), "#00FFAA")

            tampered = pkg_file.read_text(encoding="utf-8").replace("#00FFAA", "#FF0000")
            bad_file = tmp_p / "Tampered.rainapkg"
            bad_file.write_text(tampered, encoding="utf-8")
            with self.assertRaises(ValueError):
                db.import_rainapkg_file(bad_file)
            db.close()

    def test_memories_secret_redaction_and_due_timers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = RainaDatabase(Path(tmp) / "mem_timer.db")
            m = db.add_memory("personal", "My favourite IDE is Antigravity")
            self.assertIn("Antigravity", m["content"])
            hits = db.retrieve_memories("favourite IDE")
            self.assertEqual(len(hits), 1)

            # Secret redaction guard
            with self.assertRaises(ValueError):
                db.add_memory("personal", "password = super_secret_value_123")

            # Due reminder / timer check
            past_iso = (datetime.now(timezone.utc) - timedelta(seconds=2)).isoformat()
            db.create_note("Timer: 5-second timer", "Your 5-second timer is done.", remind_at=past_iso)
            due = db.check_due_reminders()
            self.assertEqual(len(due), 1)
            self.assertEqual(db.check_due_reminders(), [])
            db.close()

    def test_computer_controller_and_natural_router(self) -> None:
        self.assertEqual(safe_calculate("(12 * 8) + 4"), 100)
        self.assertEqual(time_of_day_weights(23)[0], "NIGHT")
        self.assertEqual(time_of_day_weights(9)[0], "MORNING")

        with tempfile.TemporaryDirectory() as tmp:
            db = RainaDatabase(Path(tmp) / "router.db")
            vm = RainaVoiceManager(db, PROJECT_ROOT)
            bridge = RainaSystemBridge(PROJECT_ROOT, db, vm)
            ctrl = RainaComputerController(PROJECT_ROOT, db)
            tel = ctrl.sample_telemetry()
            self.assertIn("ram_total_gb", tel)

            self.assertIn("25", bridge.try_direct_os_command("/calc 5 * 5") or "")
            self.assertIn("Timer set", bridge.try_direct_os_command("set a 2 minutes timer") or "")
            self.assertIn("remember", bridge.try_direct_os_command("remember that I drink black coffee") or "")
            self.assertIn("confirm shutdown", bridge.try_direct_os_command("shut down my computer") or "")
            self.assertIn("cancelled", bridge.try_direct_os_command("cancel shutdown") or "")
            db.close()

    def test_voice_ssml_and_left_click_settings_panel(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = RainaDatabase(Path(tmp) / "voice_test.db")
            vm = RainaVoiceManager(db, PROJECT_ROOT)
            ssml = vm.build_ssml(
                sentence="Hello, I am RAINA using llama.cpp!",
                voice_name="Microsoft Zira Desktop",
                pitch=3,
                speed=1.2,
                volume=88,
                personality="Friendly",
            )
            self.assertIn('pitch="+4st"', ssml)
            self.assertIn('volume="88"', ssml)
            self.assertIn("Rayna", ssml)
            self.assertIn("lama C P P", ssml)
            db.close()

        src = inspect.getsource(RainaDesktopRobot._on_release_left)
        self.assertIn("if not self._dragged:", src)
        self.assertIn("self.open_settings_panel()", src)


if __name__ == "__main__":
    unittest.main()

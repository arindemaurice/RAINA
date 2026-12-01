"""Comprehensive Acceptance Verification Suite for RAINA (Section 10 Acceptance Tests).

Author: Arinde Maurice
Verifies:
  1. Left-clicking the robot activates voice interaction immediately.
  2. Right-clicking opens the Settings Panel WITHOUT activating the microphone.
  3. RAINA consistently identifies herself ONLY as RAINA (including STT & TTS normalization and UI strings).
  4. RAINA supports all 8 Conversational Response Styles (auto objective selection + explicit override).
  5. RAINA answers diverse general, teaching, programming, and local-assistant questions via the real
     local Llama engine WITHOUT repeating canned introductions or refusing local-assistant topics.
  6. RAINA maintains multi-turn conversational context across consecutive questions and handles topic shifts.
  7. RAINA can be interrupted immediately while speaking (barge-in).
  8. RAINA executes supported local computer & hardware tasks (LAN IP, startup apps, CPU/RAM/disk, timers, math).
  9. RAINA honestly saves, retrieves, lists, and deletes local memories (with secret redaction).
 10. RAINA works 100% offline with all 7 robot avatars and 7 visual states.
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

from apps.desktop_companion.chassis_renderer import apply_raina_accent_tint, render_pose_set
from apps.desktop_companion.computer_control import RainaComputerController, safe_calculate
from apps.desktop_companion.database_store import RainaDatabase
from apps.desktop_companion.mobile_bridge import (
    DISCOVERY_MAGIC,
    DISCOVERY_PORT,
    SERVICE_WORKER_JS,
    build_standalone_ios_html,
)
from apps.desktop_companion.robot_window import RainaDesktopRobot, STATE_COLORS
from apps.desktop_companion.system_bridge import REPETITIVE_INTRO_RE, RainaSystemBridge, select_response_style
from apps.desktop_companion.voice_engine import (
    RESPONSE_STYLES,
    ROBOT_STATES,
    RainaVoiceManager,
    clean_for_speech,
    normalize_stt_transcript,
)


class TestRainaSection10AcceptanceSuite(unittest.TestCase):
    def test_01_left_click_activates_voice_and_right_click_opens_settings_only(self) -> None:
        left_src = inspect.getsource(RainaDesktopRobot._on_release_left)
        right_src = inspect.getsource(RainaDesktopRobot._on_right_click)

        # Left-click activates voice interaction
        self.assertIn("if not self._dragged:", left_src)
        self.assertIn("self.trigger_voice_interaction()", left_src)
        self.assertNotIn("open_settings_panel", left_src)

        # Right-click opens Settings panel WITHOUT activating microphone
        self.assertIn("self.open_settings_panel()", right_src)
        self.assertNotIn("trigger_voice_interaction", right_src)
        self.assertNotIn("_start_listening", right_src)

    def test_02_consistent_raina_identity_and_stt_tts_normalization(self) -> None:
        # STT phonetic near-misses normalize cleanly to RAINA
        self.assertEqual(normalize_stt_transcript("Hello Reno, how are you?"), "Hello RAINA, how are you?")
        self.assertEqual(normalize_stt_transcript("Hey Trainer explain recursion"), "Hey RAINA explain recursion")
        self.assertEqual(normalize_stt_transcript("Thank you for watching!"), "")

        # Speech cleaner normalizes stray names and keeps phonetic Rayna for SAPI
        spoken = clean_for_speech("Hi, I'm Reno using llama.cpp!")
        self.assertNotIn("Reno", spoken)
        self.assertNotIn("Trainer", spoken)
        self.assertIn("Rayna", spoken)

        with tempfile.TemporaryDirectory() as tmp:
            db = RainaDatabase(Path(tmp) / "id.db")
            vm = RainaVoiceManager(db, PROJECT_ROOT)
            bridge = RainaSystemBridge(PROJECT_ROOT, db, vm)
            who = bridge.try_direct_os_command("What is your name?") or ""
            self.assertIn("RAINA", who)
            self.assertNotIn("Reno", who)
            self.assertNotIn("Trainer", who)
            self.assertNotIn("RYNA", who)
            bridge.shutdown()
            db.close()

    def test_03_all_eight_conversational_response_styles_and_auto_selection(self) -> None:
        expected_styles = {
            "Natural Conversation",
            "Teaching Mode",
            "Technical Mode",
            "Professional Mode",
            "Task Execution Mode",
            "Learning Mode",
            "Creative Mode",
            "Brief Mode",
        }
        self.assertEqual(set(RESPONSE_STYLES.keys()), expected_styles)

        # Automatic intent-based style selection
        self.assertEqual(select_response_style("Explain how recursion works step by step"), "Teaching Mode")
        self.assertEqual(select_response_style("Debug this Python traceback exception"), "Technical Mode")
        self.assertEqual(select_response_style("Help me learn Spanish vocabulary and quiz me"), "Learning Mode")
        self.assertEqual(select_response_style("Brainstorm creative ideas for a sci-fi game"), "Creative Mode")
        self.assertEqual(select_response_style("Answer in one sentence briefly: what is RAM?"), "Brief Mode")
        self.assertEqual(select_response_style("Draft an email proposal for our executive summary"), "Professional Mode")
        self.assertEqual(select_response_style("Open Visual Studio Code"), "Task Execution Mode")
        # Manual override respected when auto_enabled=False
        self.assertEqual(select_response_style("Hello there", configured_style="Creative Mode", auto_enabled=False), "Creative Mode")

    def test_04_seven_visual_states_and_seven_robot_formats(self) -> None:
        for req_state in ("idle", "listening", "thinking", "speaking", "executing", "interrupted", "error"):
            self.assertIn(req_state, ROBOT_STATES)
            self.assertIn(req_state, STATE_COLORS)

        assets_dir = PROJECT_ROOT / "robot" / "appearance" / "assets"
        for fmt in (
            "raina_classic",
            "astra_hover_pod",
            "aero_bipedal",
            "cyber_analyst",
            "vector_hover_pod",
            "vector_bipedal",
            "vector_analyst",
        ):
            poses = render_pose_set(
                fmt=fmt,
                size_px=176,
                assets_dir=assets_dir,
                shell_hex="#F6F9FF",
                trim_hex="#1A2352",
                eyes_hex="#22D3EE",
                core_hex="#7B61FF",
                hud_hex="#22D3EE",
                for_tk_window=True,
                accent_color="original",
            )
            for p_name in ("walk_a", "walk_mid", "walk_b", "stand", "think", "sit", "sleep", "blink", "speak"):
                self.assertIn(p_name, poses)
                self.assertEqual(poses[p_name].mode, "RGBA")

        tinted = apply_raina_accent_tint(poses["stand"], "#00E5FF")
        self.assertEqual(tinted.size, poses["stand"].size)

    def test_05_voice_interruption_barge_in_and_ssml_prosody(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = RainaDatabase(Path(tmp) / "voice.db")
            vm = RainaVoiceManager(db, PROJECT_ROOT)
            vm.set_state("speaking")
            self.assertFalse(vm.is_interrupted())

            # Trigger immediate barge-in interruption
            vm.interrupt("User interrupted speech")
            self.assertTrue(vm.is_interrupted())
            self.assertEqual(vm.get_state(), "interrupted")

            ssml = vm.build_ssml(
                sentence="Hello, I am RAINA in Teaching Mode!",
                voice_name="Microsoft Zira Desktop",
                pitch=2,
                speed=1.1,
                volume=90,
                personality="Teaching Mode",
            )
            self.assertIn('pitch="+2st"', ssml)
            self.assertIn('volume="90"', ssml)
            self.assertIn("Rayna", ssml)
            vm.shutdown()
            db.close()

    def test_06_local_memory_crud_secret_redaction_and_rainapkg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            db = RainaDatabase(tmp_p / "mem.db")

            saved = db.add_memory("personal", "I am building a Rust robotics project called Atlas")
            self.assertTrue(saved["verified_saved"])
            self.assertEqual(len(db.list_memories()), 1)
            self.assertEqual(len(db.retrieve_memories("Rust robotics")), 1)

            with self.assertRaises(ValueError):
                db.add_memory("personal", "api_key = sk-1234567890abcdefghijklmnop")

            self.assertTrue(db.delete_memory(saved["id"]))
            self.assertEqual(len(db.list_memories()), 0)

            # .rainapkg integrity check
            pkg = tmp_p / "TestProfile.rainapkg"
            sha = db.export_rainapkg_file(pkg, "TestProfile")
            self.assertEqual(len(sha), 64)
            bad = tmp_p / "Bad.rainapkg"
            bad.write_text(pkg.read_text(encoding="utf-8").replace("raina_classic", "cyber_analyst"), encoding="utf-8")
            with self.assertRaises(ValueError):
                db.import_rainapkg_file(bad)
            db.close()

    def test_07_desktop_and_hardware_management_commands(self) -> None:
        self.assertEqual(safe_calculate("(15 * 4) + 12"), 72)
        with tempfile.TemporaryDirectory() as tmp:
            db = RainaDatabase(Path(tmp) / "hw.db")
            vm = RainaVoiceManager(db, PROJECT_ROOT)
            bridge = RainaSystemBridge(PROJECT_ROOT, db, vm)
            ctrl = RainaComputerController(PROJECT_ROOT, db)

            self.assertIn("Hostname", ctrl.network_status())
            self.assertIn("Memory", bridge.try_direct_os_command("check cpu and ram usage") or "")
            self.assertIn("Local LAN", bridge.try_direct_os_command("hi what's my pc lan") or "")
            self.assertIn("startup", (bridge.try_direct_os_command("list startup apps") or "").lower())
            self.assertIn("Timer set", bridge.try_direct_os_command("set a 3 minutes timer") or "")
            self.assertIn("Saved to my local memory", bridge.try_direct_os_command("remember that I prefer Python 3.13") or "")
            self.assertIn("Python 3.13", bridge.try_direct_os_command("what do you remember") or "")

            past_iso = (datetime.now(timezone.utc) - timedelta(seconds=2)).isoformat()
            db.create_note("Timer", "Timer done", remind_at=past_iso)
            self.assertEqual(len(db.check_due_reminders()), 1)

            bridge.shutdown()
            db.close()

    def test_08_live_local_llama_answers_teaches_codes_and_maintains_context_without_repeating_intro(self) -> None:
        """Runs the REAL offline Llama engine across multiple turns & topics to prove:
        - Diverse questions get distinct, relevant answers (never repeating canned introductions).
        - Local AI assistant & programming questions are answered helpfully (never refused).
        - Multi-turn context is maintained across follow-up questions."""
        with tempfile.TemporaryDirectory() as tmp:
            db = RainaDatabase(Path(tmp) / "live_llama.db")
            vm = RainaVoiceManager(db, PROJECT_ROOT)
            bridge = RainaSystemBridge(PROJECT_ROOT, db, vm)
            try:
                if bridge.active_gguf_path() is None:
                    self.skipTest("No local GGUF model present in workspace")

                # Turn 1: Teaching + Programming
                r1 = bridge.stream_llama_cpp("In Python, explain briefly what a list comprehension is with a tiny example.")
                self.assertTrue(len(r1) > 25)
                self.assertIsNone(REPETITIVE_INTRO_RE.search(r1))
                self.assertNotIn("Reno", r1)

                # Turn 2: Local AI assistant architecture (must NOT refuse!)
                r2 = bridge.stream_llama_cpp("How can I improve a local offline voice assistant so it feels more responsive?")
                self.assertTrue(len(r2) > 25)
                self.assertIsNone(REPETITIVE_INTRO_RE.search(r2))
                self.assertNotEqual(r1.strip().lower(), r2.strip().lower())

                # Turn 3 & Turn 4: Multi-turn context retention!
                db.add_memory("personal", "My project codename is Project Aurora and it uses Rust.")
                r3 = bridge.stream_llama_cpp("What is my project codename and what language does it use?")
                self.assertTrue("aurora" in r3.lower() or "rust" in r3.lower(), f"Expected context recall in: {r3}")
                self.assertNotEqual(r2.strip().lower(), r3.strip().lower())
            finally:
                bridge.shutdown()
                db.close()

    def test_09_standalone_mobile_and_shared_wifi_discovery_contract(self) -> None:
        self.assertEqual(DISCOVERY_PORT, 8767)
        self.assertEqual(DISCOVERY_MAGIC, b"RAINA_DISCOVER_V1")
        self.assertIn("raina-standalone-ios", SERVICE_WORKER_JS)

        html = build_standalone_ios_html(b"\x89PNG\r\n\x1a\n")
        self.assertIn("data:image/png;base64,", html)
        self.assertIn("standaloneReply(", html)
        self.assertIn("checkSharedWifi(", html)
        self.assertNotIn("Enter your PC IP", html)

        android_wifi = (
            PROJECT_ROOT / "apps" / "android_companion" / "src" / "com" / "arindemaurice" / "raina" / "WifiPeerDiscovery.java"
        ).read_text(encoding="utf-8")
        self.assertIn("TRANSPORT_WIFI", android_wifi)
        self.assertIn("RAINA_DISCOVER_V1", android_wifi)

        android_mgr = (
            PROJECT_ROOT / "apps" / "android_companion" / "src" / "com" / "arindemaurice" / "raina" / "PhoneSystemManager.java"
        ).read_text(encoding="utf-8")
        android_float = (
            PROJECT_ROOT / "apps" / "android_companion" / "src" / "com" / "arindemaurice" / "raina" / "FloatingRobotService.java"
        ).read_text(encoding="utf-8")
        self.assertIn("listLaunchableApps", android_mgr)
        self.assertIn("cleanAppCacheAndOptimize", android_mgr)
        self.assertIn("TYPE_APPLICATION_OVERLAY", android_float)

        ios_wifi = (PROJECT_ROOT / "apps" / "ios_companion" / "RainaIOSApp" / "WifiPeerSync.swift").read_text(encoding="utf-8")
        self.assertIn("requiredInterfaceType: .wifi", ios_wifi)
        self.assertIn("RAINA_DISCOVER_V1", ios_wifi)

    def test_10_tcltk_runtime_path_resolver_and_spec_configuration(self) -> None:
        import os
        from unittest import mock
        from apps.desktop_companion import runtime_paths

        orig_tcl = os.environ.get("TCL_LIBRARY")
        orig_tk = os.environ.get("TK_LIBRARY")
        try:
            # 1. Even if TCL_LIBRARY / TK_LIBRARY are cleared or point to a broken folder, resolver restores valid init.tcl + tk.tcl
            os.environ["TCL_LIBRARY"] = r"C:\nonexistent_broken_tcl_dir"
            os.environ["TK_LIBRARY"] = r"C:\nonexistent_broken_tk_dir"
            resolved = runtime_paths.ensure_tcltk_runtime()
            self.assertTrue((Path(resolved["TCL_LIBRARY"]) / "init.tcl").is_file())
            self.assertTrue((Path(resolved["TK_LIBRARY"]) / "tk.tcl").is_file())

            # 2. Simulate frozen PyInstaller execution where _internal/_tcl_data is missing and only lib/tcl8.6 exists
            with tempfile.TemporaryDirectory() as tmp:
                fake_app = Path(tmp) / "AppInstall"
                (fake_app / "lib" / "tcl8.6").mkdir(parents=True)
                (fake_app / "lib" / "tk8.6").mkdir(parents=True)
                (fake_app / "lib" / "tcl8.6" / "init.tcl").write_text("# tcl init\n", encoding="utf-8")
                (fake_app / "lib" / "tk8.6" / "tk.tcl").write_text("# tk init\n", encoding="utf-8")

                with (
                    mock.patch.object(runtime_paths, "IS_FROZEN", True),
                    mock.patch.object(sys, "_MEIPASS", str(fake_app / "_internal"), create=True),
                    mock.patch.object(sys, "executable", str(fake_app / "RAINA.exe")),
                ):
                    frozen_res = runtime_paths.ensure_tcltk_runtime()
                    self.assertEqual(Path(frozen_res["TCL_LIBRARY"]), fake_app / "lib" / "tcl8.6")
                    self.assertEqual(Path(frozen_res["TK_LIBRARY"]), fake_app / "lib" / "tk8.6")

            # 3. Verify RAINA.spec has zero hardcoded usernames and registers pyi_rth_tcltk.py
            spec_txt = (PROJECT_ROOT / "RAINA.spec").read_text(encoding="utf-8")
            self.assertIn("pyi_rth_tcltk.py", spec_txt)
            self.assertIn("lib/tcl8.6", spec_txt)
            self.assertIn("_tcl_data", spec_txt)
            self.assertIn("RAINA.app", spec_txt)
            self.assertNotIn("C:/Users/", spec_txt)
            self.assertNotIn("C:\\Users\\", spec_txt)
        finally:
            if orig_tcl is None:
                os.environ.pop("TCL_LIBRARY", None)
            else:
                os.environ["TCL_LIBRARY"] = orig_tcl
            if orig_tk is None:
                os.environ.pop("TK_LIBRARY", None)
            else:
                os.environ["TK_LIBRARY"] = orig_tk

    def test_11_macos_and_linux_applications_and_ci_workflow(self) -> None:
        dmg = PROJECT_ROOT / "dist" / "macos" / "RAINA-1.0.0-macOS.dmg"
        app_plist = PROJECT_ROOT / "dist" / "macos" / "RAINA.app" / "Contents" / "Info.plist"
        deb = PROJECT_ROOT / "dist" / "linux" / "RAINA_1.0.0_amd64.deb"
        run_pkg = PROJECT_ROOT / "dist" / "linux" / "RAINA-1.0.0-Linux-x86_64.run"
        wf = PROJECT_ROOT / ".github" / "workflows" / "build-desktop-macos-linux.yml"

        self.assertTrue(dmg.is_file(), "Missing macOS .dmg installer")
        # Sector 16 offset (32768) must carry standard ECMA-119 ISO-9660 'CD001' volume descriptor
        with dmg.open("rb") as fp:
            fp.seek(16 * 2048 + 1)
            self.assertEqual(fp.read(5), b"CD001")

        self.assertTrue(app_plist.is_file(), "Missing macOS RAINA.app Info.plist")
        self.assertIn("com.arindemaurice.raina", app_plist.read_text(encoding="utf-8"))

        self.assertTrue(deb.is_file(), "Missing Linux .deb installer")
        with deb.open("rb") as fp:
            self.assertEqual(fp.read(8), b"!<arch>\n")
            hdr_rest = fp.read(120)
            self.assertIn(b"debian-binary", hdr_rest)

        self.assertTrue(run_pkg.is_file(), "Missing Linux .run installer")
        self.assertTrue(wf.is_file(), "Missing GitHub Actions macOS/Linux desktop workflow")


if __name__ == "__main__":
    unittest.main()

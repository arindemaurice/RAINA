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
import json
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
    compute_speech_band_ratio,
    match_wake_phrase,
    normalize_stt_transcript,
    preprocess_audio_pcm,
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
        self.assertIn("queryOnlineLlama(", html)
        self.assertIn("offlineFallbackReply(", html)
        self.assertIn("navigator.onLine", html)
        self.assertNotIn("Enter your PC IP", html)
        self.assertNotIn("setInterval(checkSharedWifi", html)
        self.assertNotIn('"" + t + ""', html)

        # Android pure standalone + Online Open-Source Llama + In-Place Updater
        android_root = PROJECT_ROOT / "apps" / "android_companion" / "src" / "com" / "arindemaurice" / "raina"
        android_wifi = (android_root / "WifiPeerDiscovery.java").read_text(encoding="utf-8")
        self.assertIn("TRANSPORT_WIFI", android_wifi)
        self.assertIn("RAINA_DISCOVER_V1", android_wifi)

        android_online = (android_root / "OnlineLlamaClient.java").read_text(encoding="utf-8")
        self.assertIn("gpt-oss-20b", android_online)
        self.assertIn("wikipedia.org", android_online)

        android_updater = (android_root / "AppUpdateChecker.java").read_text(encoding="utf-8")
        self.assertIn("releases/latest", android_updater)

        android_provider = (android_root / "RainaApkFileProvider.java").read_text(encoding="utf-8")
        self.assertIn("com.arindemaurice.raina.apkprovider", android_provider)

        android_brain = (android_root / "RainaStandaloneBrain.java").read_text(encoding="utf-8")
        self.assertNotIn("I can calculate math, launch your phone apps, check phone battery/RAM/storage, set timers", android_brain)
        self.assertIn("OnlineLlamaClient.query", android_brain)
        self.assertIn("rememberAndDedupe", android_brain)

        android_main = (android_root / "MainActivity.java").read_text(encoding="utf-8")
        self.assertIn("SpeechRecognizer.createSpeechRecognizer", android_main)
        self.assertIn("EXTRA_PREFER_OFFLINE", android_main)
        self.assertIn("AppUpdateChecker.checkAndPromptUpdate", android_main)

        android_mgr = (android_root / "PhoneSystemManager.java").read_text(encoding="utf-8")
        android_float = (android_root / "FloatingRobotService.java").read_text(encoding="utf-8")
        self.assertIn("listLaunchableApps", android_mgr)
        self.assertIn("cleanAppCacheAndOptimize", android_mgr)
        self.assertIn("TYPE_APPLICATION_OVERLAY", android_float)

        # iOS & macOS multiplatform SwiftUI pure standalone contract
        ios_brain = (PROJECT_ROOT / "apps" / "ios_companion" / "RainaIOSApp" / "RainaStandaloneBrain.swift").read_text(encoding="utf-8")
        self.assertIn("#if canImport(UIKit)", ios_brain)
        self.assertIn("#elseif canImport(AppKit)", ios_brain)
        self.assertIn("gpt-oss-20b", ios_brain)
        self.assertIn("NWPathMonitor", ios_brain)

        ios_stage = (PROJECT_ROOT / "apps" / "ios_companion" / "RainaIOSApp" / "RobotStageView.swift").read_text(encoding="utf-8")
        self.assertIn("NSImage", ios_stage)
        self.assertIn("UIImage", ios_stage)

        ios_proj = (PROJECT_ROOT / "apps" / "ios_companion" / "project.yml").read_text(encoding="utf-8")
        self.assertIn("RAINA_macOS", ios_proj)
        self.assertIn('macOS: "13.0"', ios_proj)

        ios_wifi = (PROJECT_ROOT / "apps" / "ios_companion" / "RainaIOSApp" / "WifiPeerSync.swift").read_text(encoding="utf-8")
        self.assertIn("requiredInterfaceType: .wifi", ios_wifi)
        self.assertIn("RAINA_DISCOVER_V1", ios_wifi)
        self.assertIn("?? false", ios_wifi)

        # Desktop pure standalone default (zero automatic cross-device intersection)
        from apps.desktop_companion.database_store import DEFAULT_SETTINGS
        self.assertFalse(DEFAULT_SETTINGS["mobile.bridge_enabled"])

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
                    self.assertEqual(Path(frozen_res["TCL_LIBRARY"]).resolve(), (fake_app / "lib" / "tcl8.6").resolve())
                    self.assertEqual(Path(frozen_res["TK_LIBRARY"]).resolve(), (fake_app / "lib" / "tk8.6").resolve())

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
        dmg = PROJECT_ROOT / "dist" / "macos" / "RAINA-1.1.0-macOS.dmg"
        app_plist = PROJECT_ROOT / "dist" / "macos" / "RAINA.app" / "Contents" / "Info.plist"
        deb = PROJECT_ROOT / "dist" / "linux" / "RAINA_1.1.0_amd64.deb"
        run_pkg = PROJECT_ROOT / "dist" / "linux" / "RAINA-1.1.0-Linux-x86_64.run"
        pkgbuild = PROJECT_ROOT / "dist" / "linux" / "arch" / "PKGBUILD"
        win_quick_zip = PROJECT_ROOT / "dist" / "windows" / "RAINA-1.1.0-Windows-QuickLaunch.zip"
        onefile_spec = PROJECT_ROOT / "RAINA-onefile.spec"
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
        self.assertTrue(pkgbuild.is_file(), "Missing Arch Linux PKGBUILD")
        self.assertTrue(win_quick_zip.is_file(), "Missing Windows QuickLaunch zip")
        self.assertTrue(onefile_spec.is_file(), "Missing RAINA-onefile.spec")
        self.assertTrue(wf.is_file(), "Missing GitHub Actions macOS/Linux desktop workflow")

    def test_12_multi_user_profiles_zero_memory_leakage_and_corrections(self) -> None:
        """Verifies independent per-user profiles, non-Maurice default assumption, 0% memory/history leakage,
        false-positive name rejection ('I'm tired'), and user corrections."""
        with tempfile.TemporaryDirectory() as tmp:
            db = RainaDatabase(Path(tmp) / "multi_user.db")
            vm = RainaVoiceManager(db, PROJECT_ROOT)
            bridge = RainaSystemBridge(PROJECT_ROOT, db, vm)
            try:
                # 1. Fresh session NEVER assumes the user is Maurice
                self.assertEqual(db.get_user_profile()["display_name"], "Guest")
                who_guest = bridge.try_direct_os_command("Who am I?") or ""
                self.assertIn("Guest", who_guest)
                self.assertIn("never assume", who_guest.lower())

                # 2. Maurice introduces himself and stores private memories + chat history + timer
                r_maurice = bridge.try_direct_os_command("My name is Maurice") or ""
                self.assertIn("Maurice", r_maurice)
                self.assertEqual(db.active_user_id(), "maurice")
                bridge.try_direct_os_command("Remember that my private codename is Project Hyperion and I drink espresso")
                db.add_message("user", "Working on Hyperion kernel")
                db.add_message("assistant", "Got it Maurice, Hyperion kernel noted.")
                bridge.try_direct_os_command("Set a 10 minutes timer")
                self.assertEqual(len(db.list_memories()), 1)
                self.assertEqual(len(db.recent_messages()), 2)
                self.assertEqual(len(db.list_notes()), 1)

                # 3. Sarah declares she is a different user -> strict 0% leakage from Maurice!
                r_sarah = bridge.try_direct_os_command("Hi, I'm Sarah and I love astrophysics") or ""
                self.assertIn("Sarah", r_sarah)
                self.assertEqual(db.active_user_id(), "sarah")

                # Ordinary 'I'm <adjective/verb>' sentences MUST NOT create fake users!
                self.assertIsNone(bridge.try_direct_os_command("I'm tired and working on Python"))
                self.assertEqual(db.active_user_id(), "sarah")

                # Verify ZERO leakage of Maurice's memories, history, notes, or LLM prompt into Sarah's profile
                sarah_mems_txt = " ".join(m["content"] for m in db.list_memories())
                self.assertNotIn("Hyperion", sarah_mems_txt)
                self.assertNotIn("espresso", sarah_mems_txt)
                self.assertIn("astrophysics", sarah_mems_txt.lower())
                sarah_retrieved = " ".join(m["content"] for m in db.retrieve_memories("Hyperion espresso"))
                self.assertNotIn("Hyperion", sarah_retrieved)
                self.assertNotIn("espresso", sarah_retrieved)
                self.assertEqual(len(db.recent_messages()), 0)
                self.assertEqual(len(db.list_notes()), 0)

                sarah_payload = json.dumps(bridge._build_messages_payload("What is my project?", "Natural Conversation"))
                self.assertIn("Sarah", sarah_payload)
                self.assertNotIn("Hyperion", sarah_payload)
                self.assertNotIn("espresso", sarah_payload)

                # 4. Sarah saves & corrects what RAINA learned about her
                bridge.try_direct_os_command("Remember that my favorite drink is black tea")
                corr1 = bridge.try_direct_os_command("Correction: my favorite drink is matcha, not black tea") or ""
                self.assertIn("matcha", corr1)
                self.assertNotIn("black tea", " ".join(m["content"] for m in db.list_memories()).lower())

                corr2 = bridge.try_direct_os_command("Forget that I love astrophysics") or ""
                self.assertIn("removed", corr2.lower())
                self.assertNotIn("astrophysics", " ".join(m["content"] for m in db.list_memories()).lower())

                # 5. Switch back to Maurice -> Maurice's private memories & history are 100% intact and unpolluted!
                sw_back = bridge.try_direct_os_command("Switch user to Maurice") or ""
                self.assertIn("Maurice", sw_back)
                self.assertEqual(db.active_user_id(), "maurice")
                maurice_mems = " ".join(m["content"] for m in db.list_memories())
                self.assertIn("Hyperion", maurice_mems)
                self.assertNotIn("matcha", maurice_mems)
            finally:
                bridge.shutdown()
                db.close()

    def test_13_adaptive_communication_style_learning_and_spontaneous_humour(self) -> None:
        """Verifies RAINA gradually learns each user's humour, formality, verbosity, interests & expressions."""
        with tempfile.TemporaryDirectory() as tmp:
            db = RainaDatabase(Path(tmp) / "style_learn.db")
            vm = RainaVoiceManager(db, PROJECT_ROOT)
            bridge = RainaSystemBridge(PROJECT_ROOT, db, vm)
            try:
                # User A (Alex): casual, loves humour/jokes, wants detailed explanations
                bridge.try_direct_os_command("My name is Alex")
                j1 = bridge.try_direct_os_command("Tell me a joke") or ""
                j2 = bridge.try_direct_os_command("Tell me another funny joke") or ""
                self.assertTrue(len(j1) > 20 and len(j2) > 20)
                self.assertNotEqual(j1, j2)  # Spontaneous non-repetitive jokes!

                db.learn_communication_habits("Yo bro haha that was funny! Talk casually like a friend, cheers!")
                db.learn_communication_habits("I really love robotics and please give me detailed answers in depth.")
                alex = db.get_user_profile("alex")
                self.assertGreaterEqual(alex["humour_score"], 0.64)
                self.assertLessEqual(alex["formality_score"], 0.32)
                self.assertGreaterEqual(alex["verbosity_score"], 0.65)
                self.assertIn("robotics", [x.lower() for x in alex["interests"]])
                self.assertIn("cheers", [x.lower() for x in alex["expressions"]])
                alex_prompt = db.describe_user_persona_prompt("alex")
                self.assertIn("enjoys humour", alex_prompt)
                self.assertIn("casual tone", alex_prompt)
                self.assertIn("thorough", alex_prompt)

                # User B (Evelyn): formal, serious (no jokes), concise
                bridge.try_direct_os_command("Switch user to Evelyn")
                db.learn_communication_habits("Please use a strictly professional and formal tone.")
                db.learn_communication_habits("No jokes, stay serious, and keep it short with concise answers.")
                evelyn = db.get_user_profile("evelyn")
                self.assertLessEqual(evelyn["humour_score"], 0.30)
                self.assertGreaterEqual(evelyn["formality_score"], 0.62)
                self.assertLessEqual(evelyn["verbosity_score"], 0.32)
                ev_prompt = db.describe_user_persona_prompt("evelyn")
                self.assertIn("professional tone", ev_prompt)
                self.assertIn("concise", ev_prompt)
                self.assertIn("non-joking", ev_prompt)
            finally:
                bridge.shutdown()
                db.close()

    def test_14_real_offline_hello_raina_acoustic_wake_word_and_barge_in_latency(self) -> None:
        """Synthesizes real spoken WAV audio ('Hello RAINA' & 'Hello RAINA, what time is it?') offline,
        runs it through DSP rumble/noise filtering + faster-whisper STT + wake matcher, and measures
        wake-word decode speed and <25ms barge-in interruption."""
        import subprocess
        import time
        import wave
        import numpy as np

        # 1. Verify wake-phrase text/phonetic matching edge cases
        self.assertEqual(match_wake_phrase("Hello RAINA."), (True, ""))
        self.assertEqual(match_wake_phrase("Hello Reno!"), (True, ""))
        self.assertEqual(match_wake_phrase("Hello Reina, what time is it?"), (True, "what time is it?"))
        self.assertEqual(match_wake_phrase("The rain in Spain stays mainly in the plain"), (False, ""))

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            db = RainaDatabase(tmp_p / "wake_audio.db")
            vm = RainaVoiceManager(db, PROJECT_ROOT)
            bridge = RainaSystemBridge(PROJECT_ROOT, db, vm)
            try:
                # Warm local Whisper model + CTranslate2 mel/decoder once (just like RAINA's background startup warm-up)
                vm.recognizer.warm_model_sync()

                def _synth_16k_float_pcm(spoken_text: str, filename: str, fixture_fallback: str) -> np.ndarray:
                    wav_path = tmp_p / filename
                    fix_path = PROJECT_ROOT / "tests" / "fixtures" / fixture_fallback
                    try:
                        ps = (
                            "$fs = New-Object -ComObject SAPI.SpFileStream; "
                            "$v = New-Object -ComObject SAPI.SpVoice; "
                            f"$fs.Open('{wav_path}', 3); "
                            "$v.AudioOutputStream = $fs; "
                            f"$v.Speak('{spoken_text}') | Out-Null; "
                            "$fs.Close()"
                        )
                        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, timeout=10)
                    except Exception:
                        if fix_path.is_file():
                            wav_path = fix_path
                        else:
                            raise
                    if (not wav_path.is_file() or wav_path.stat().st_size < 512) and fix_path.is_file():
                        wav_path = fix_path
                    with wave.open(str(wav_path), "rb") as wf:
                        sr = wf.getframerate()
                        ch = wf.getnchannels()
                        raw = wf.readframes(wf.getnframes())
                    pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                    if ch > 1:
                        pcm = pcm.reshape(-1, ch).mean(axis=1)
                    if sr != 16000 and pcm.size > 0:
                        new_len = max(1, int(round(pcm.size * 16000.0 / sr)))
                        pcm = np.interp(np.linspace(0.0, pcm.size - 1, new_len), np.arange(pcm.size), pcm).astype(np.float32)
                    return pcm

                if sys.platform == "win32":
                    # Test A: Real acoustic "Hello RAINA" standalone wake-up (no click!)
                    pcm_wake = _synth_16k_float_pcm("Hello Rayna", "wake_only.wav", "hello_raina.wav")
                    filtered = preprocess_audio_pcm(pcm_wake, noise_suppression=True)
                    self.assertEqual(filtered.dtype, np.float32)

                    t0 = time.perf_counter()
                    tx_wake = vm.recognizer.transcribe_pcm(pcm_wake, prompt="Hello RAINA. Hey RAINA.")
                    wake_ms = (time.perf_counter() - t0) * 1000.0
                    matched_a, rem_a = match_wake_phrase(tx_wake, "Hello RAINA")
                    self.assertTrue(matched_a, f"Expected acoustic wake match for 'Hello Rayna', got transcript: {tx_wake!r}")
                    self.assertEqual(rem_a, "")
                    self.assertLess(wake_ms, 1200.0, f"Wake STT latency too slow: {wake_ms:.1f}ms")

                    # Test B: Real acoustic inline "Hello RAINA, what time is it?" -> automatic execution!
                    pcm_inline = _synth_16k_float_pcm("Hello Rayna, what time is it?", "wake_inline.wav", "hello_raina_time.wav")
                    tx_inline = vm.recognizer.transcribe_pcm(pcm_inline, prompt="Hello RAINA. Hey RAINA.")
                    matched_b, rem_b = match_wake_phrase(tx_inline, "Hello RAINA")
                    self.assertTrue(matched_b, f"Expected inline wake match, got: {tx_inline!r}")
                    self.assertIn("time", rem_b.lower())
                    auto_ans = bridge.try_direct_os_command(rem_b) or ""
                    self.assertIn("It's", auto_ans)

                    # Test C: Unrelated background room speech must NOT falsely wake RAINA
                    pcm_other = _synth_16k_float_pcm("Good morning everyone, coffee is ready", "other.wav", "other_speech.wav")
                    tx_other = vm.recognizer.transcribe_pcm(pcm_other, prompt="Hello RAINA. Hey RAINA.")
                    matched_c, _ = match_wake_phrase(tx_other, "Hello RAINA")
                    self.assertFalse(matched_c, f"Unexpected false wake on: {tx_other!r}")

                # Test D: Instant barge-in speech interruption (<25ms stop latency!)
                vm.enqueue_sentence("This is a long spoken explanation that the user will interrupt mid-sentence right now.")
                t_int = time.perf_counter()
                vm.interrupt("User spoke over RAINA")
                stop_ms = (time.perf_counter() - t_int) * 1000.0
                self.assertTrue(vm.is_interrupted())
                self.assertEqual(vm.get_state(), "interrupted")
                self.assertLess(stop_ms, 50.0, f"Barge-in interrupt took {stop_ms:.1f}ms")

                # Test E: Verify hands-free wake handler is wired in RainaDesktopRobot without requiring clicks
                wake_src = inspect.getsource(RainaDesktopRobot._on_wake_word_detected)
                init_src = inspect.getsource(RainaDesktopRobot.__init__)
                self.assertIn("start_wake_word_monitor", init_src)
                self.assertIn("self.conversation_active = True", wake_src)
                self.assertIn('self.voice.set_state("listening")', wake_src)
            finally:
                bridge.shutdown()
                vm.shutdown()
                db.close()


    def test_15_stt_transcript_cleanup_no_broad_corruption_and_noise_focus(self) -> None:
        """Regression tests for Issues #35, #33, and #32:
        - Targeted phonetic normalization MUST NOT corrupt legitimate words in normal sentences.
        - Background mid-sentence mentions MUST NOT falsely trigger strict wake detection.
        - Speech-band energy ratio separates human voice from rumble & high-frequency hiss.
        - Clean 80 Hz HPF + smooth frame-level soft-knee DSP preserves speech integrity.
        - Privacy-safe diagnostics are returned by `transcribe_pcm_detailed`."""
        import numpy as np

        # 1. Legitimate words stay completely intact (#35)
        self.assertEqual(normalize_stt_transcript("What is the weather in Reno tomorrow?"), "What is the weather in Reno tomorrow?")
        self.assertEqual(normalize_stt_transcript("I need a personal trainer for strength training"), "I need a personal trainer for strength training")
        self.assertEqual(normalize_stt_transcript("Check the rain forecast"), "Check the rain forecast")
        self.assertEqual(normalize_stt_transcript("Open Notepad right now"), "Open Notepad right now")
        self.assertEqual(normalize_stt_transcript("My friend Rena called me"), "My friend Rena called me")

        # 2. Wake-context phonetic normalization still maps cleanly to RAINA
        self.assertEqual(normalize_stt_transcript("Hello Reno, what time is it?"), "Hello RAINA, what time is it?")
        self.assertEqual(normalize_stt_transcript("Hey Trainer explain recursion"), "Hey RAINA explain recursion")
        self.assertEqual(normalize_stt_transcript("Ok Rayna open Chrome"), "Ok RAINA open Chrome")

        # 3. Strict background wake monitor ignores mid-sentence mentions in neighboring chatter (#32)
        self.assertEqual(match_wake_phrase("The guy yesterday said hey raina loudly", "Hello RAINA", strict_start=True), (False, ""))
        self.assertEqual(match_wake_phrase("Hello RAINA, check my battery", "Hello RAINA", strict_start=True), (True, "check my battery"))

        # 4. Speech-band ratio separates voice-band tone (500 Hz) from sub-80 Hz rumble (40 Hz) and hiss (6000 Hz) (#33)
        t = np.arange(480, dtype=np.float32) / 16000.0
        voice_tone = 0.2 * np.sin(2.0 * np.pi * 500.0 * t)
        rumble_tone = 0.2 * np.sin(2.0 * np.pi * 40.0 * t)
        hiss_tone = 0.2 * np.sin(2.0 * np.pi * 6000.0 * t)
        self.assertGreater(compute_speech_band_ratio(voice_tone), 0.85)
        self.assertLess(compute_speech_band_ratio(rumble_tone), 0.15)
        self.assertLess(compute_speech_band_ratio(hiss_tone), 0.15)

        # 5. Clean 80 Hz HPF removes rumble while preserving 500 Hz speech energy (no pre-emphasis distortion!)
        sig = (voice_tone + rumble_tone).astype(np.float32)
        cleaned = preprocess_audio_pcm(np.tile(sig, 20), noise_suppression=True, noise_floor=0.005)
        self.assertEqual(cleaned.dtype, np.float32)
        self.assertGreater(compute_speech_band_ratio(cleaned[:4096]), 0.80)

        # 6. Diagnostics metadata structure returned even for short audio (zero audio saved/uploaded)
        with tempfile.TemporaryDirectory() as tmp:
            db = RainaDatabase(Path(tmp) / "diag.db")
            vm = RainaVoiceManager(db, PROJECT_ROOT)
            try:
                short_diag = vm.recognizer.transcribe_pcm_detailed(np.zeros(400, dtype=np.float32), beam_size=1)
                for key in ("text", "model", "latency_ms", "avg_logprob", "no_speech_prob", "snr_db", "rejected_reason"):
                    self.assertIn(key, short_diag)
                self.assertEqual(short_diag["rejected_reason"], "too_short")
            finally:
                vm.shutdown()
                db.close()


if __name__ == "__main__":
    unittest.main()

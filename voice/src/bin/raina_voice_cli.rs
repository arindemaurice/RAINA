//! RAINA Stage 5 Voice & Immediate Interruption CLI (`raina-voice`)
//! Author: Arinde Maurice
//!
//! Subcommands:
//!   interactive        - Interactive Voice, VAD, Wake-Word & Live Barge-In Test Bench
//!   status             - Reports real microphones, STT (`whisper.cpp` / local), TTS (`Piper` / SSML), VAD & Wake-Word status
//!   speak "<text>"     - Speaks text offline with optional live microphone barge-in monitoring
//!   listen             - Captures one spoken turn via Win32 `waveIn` + VAD and transcribes offline

use std::io::{self, BufRead, Write};
use std::path::PathBuf;

use raina_voice::interruption::InterruptionIntent;
use raina_voice::streaming::VoiceConversationEngine;
use raina_voice::wake_word::WakeMatch;
use raina_voice::{PersonalityTone, VoiceProfile};

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let workspace = std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."));

    let sub = args.first().map(|s| s.as_str()).unwrap_or("interactive");
    let code = match sub {
        "interactive" => cmd_interactive(&workspace),
        "status" => cmd_status(&workspace),
        "speak" => {
            let txt = args.get(1).map(|s| s.as_str()).unwrap_or("Hello, I am RAINA created by Arinde Maurice.");
            cmd_speak(&workspace, txt, true)
        }
        "listen" => cmd_listen(&workspace),
        _ => {
            println!("RAINA Stage 5 Voice Engine | Author: Arinde Maurice");
            println!("Usage: raina-voice [interactive | status | speak \"<text>\" | listen]");
            0
        }
    };
    std::process::exit(code);
}

fn cmd_status(workspace: &PathBuf) -> i32 {
    let engine = VoiceConversationEngine::initialize(workspace, VoiceProfile::default());
    let mics = engine.input_devices();
    let stt = engine.recognizer.status();
    let tts = engine.synthesizer.status();
    let vad = engine.vad.status();

    println!("==================================================================");
    println!(" RAINA Stage 5 Voice & Interruption Report | Arinde Maurice");
    println!("==================================================================");
    if mics.is_empty() {
        println!("Microphones      : None detected by Win32 waveIn");
    } else {
        for m in &mics {
            println!("Microphone [{}]   : {}", m.id, m.name);
        }
    }
    println!("STT Engine       : {}", stt.active_engine_label());
    println!(
        "whisper.cpp Bin  : {}",
        stt.whisper_cpp_bin
            .as_ref()
            .map(|p| p.display().to_string())
            .unwrap_or_else(|| "Not installed yet (using local faster-whisper fallback)".into())
    );
    println!("TTS Engine       : {}", tts.active_label());
    println!("Piper Voices     : {} .onnx pack(s) in models/voices/", tts.piper_onnx_voices.len());
    println!("VAD Backend      : {}", vad.active_backend);
    println!("Wake Phrase      : '{}' (openWakeWord + phonetic matcher)", engine.wake_word.configured_phrase);
    println!("Barge-In Latency : < 15 ms (hardware waveOutReset + atomic SAPI/Piper abort)");
    println!("==================================================================");
    0
}

fn cmd_speak(workspace: &PathBuf, text: &str, barge_in_on: bool) -> i32 {
    let mut engine = VoiceConversationEngine::initialize(workspace, VoiceProfile::default());
    println!("[SPEAKING OFFLINE] \"{}\" (Speak into your mic anytime to interrupt!)", text);
    match engine.speak_with_live_barge_in(text, barge_in_on) {
        Ok(Some((barge_txt, intent))) => {
            println!("[IMMEDIATE BARGE-IN DETECTED!]");
            println!("  You interrupted with : \"{}\"", barge_txt);
            println!("  Classified intent    : {:?}", intent);
            0
        }
        Ok(None) => {
            println!("[COMPLETED SPEAKING]");
            0
        }
        Err(e) => {
            eprintln!("[VOICE ERROR] {}", e);
            1
        }
    }
}

fn cmd_listen(workspace: &PathBuf) -> i32 {
    let mut engine = VoiceConversationEngine::initialize(workspace, VoiceProfile::default());
    println!("[LISTENING] Speak now (VAD auto-stops when you pause)...");
    match engine.listen_utterance(10_000) {
        Ok(txt) if txt.is_empty() => {
            println!("[NO SPEECH DETECTED]");
            0
        }
        Ok(txt) => {
            println!("[TRANSCRIBED OFFLINE] \"{}\"", txt);
            println!("[WAKE-WORD CHECK]     {:?}", engine.check_wake_word(&txt));
            0
        }
        Err(e) => {
            eprintln!("[LISTEN ERROR] {}", e);
            1
        }
    }
}

fn cmd_interactive(workspace: &PathBuf) -> i32 {
    println!("==================================================================");
    println!(" RAINA STAGE 5 VOICE & BARGE-IN BENCH | Author: Arinde Maurice");
    println!("==================================================================");
    let mut engine = VoiceConversationEngine::initialize(workspace, VoiceProfile::default());
    let stdin = io::stdin();

    loop {
        println!("\nChoose a Stage 5 capability to test:");
        println!("  [1] Inspect Audio Devices, STT, TTS, VAD & Wake-Word Status");
        println!("  [2] Speak with Live Microphone Barge-In (Interrupt RAINA by speaking!)");
        println!("  [3] Customise Pitch / Speed / Tone & Speak Live Sample");
        println!("  [4] Record & Transcribe One Spoken Turn Offline (Win32 waveIn + VAD)");
        println!("  [5] Test Wake-Word & Interruption Intent Classifier");
        println!("  [q] Quit");
        print!("\nSelect option > ");
        let _ = io::stdout().flush();

        let mut choice = String::new();
        if stdin.lock().read_line(&mut choice).unwrap_or(0) == 0 {
            break;
        }
        match choice.trim() {
            "1" => {
                let _ = cmd_status(workspace);
            }
            "2" => {
                let long_speech = "Hello! I am RAINA, your offline autonomous robot created by Arinde Maurice. \
                    Start speaking into your microphone right now while I am still talking, without pressing any button, \
                    and I will immediately stop my voice and listen to your new instruction!";
                let _ = cmd_speak(workspace, long_speech, true);
            }
            "3" => {
                print!("Pitch (-10..+10, default 2) > ");
                let _ = io::stdout().flush();
                let mut p_in = String::new();
                let _ = stdin.lock().read_line(&mut p_in);
                engine.profile.pitch_semitones = p_in.trim().parse().unwrap_or(2);

                print!("Speed (0.5..2.0, default 1.15) > ");
                let _ = io::stdout().flush();
                let mut s_in = String::new();
                let _ = stdin.lock().read_line(&mut s_in);
                engine.profile.speed_multiplier = s_in.trim().parse().unwrap_or(1.15);

                engine.profile.personality = PersonalityTone::Friendly;
                let _ = engine.speak_with_live_barge_in(
                    "Testing my customised offline voice pitch, speed, and friendly personality!",
                    false,
                );
            }
            "4" => {
                let _ = cmd_listen(workspace);
            }
            "5" => {
                for sample in [
                    "Hey RAINA, diagnose my computer",
                    "Stop what you are doing and listen to me",
                    "Speak slower please",
                    "Stop what you are doing and check startup apps",
                ] {
                    let wm: WakeMatch = engine.check_wake_word(sample);
                    let ii: InterruptionIntent =
                        raina_voice::interruption::BargeInCoordinator::classify_interruption(sample);
                    println!("  Input: \"{}\" -> Wake={:?} | Interrupt={:?}", sample, wm, ii);
                }
            }
            "q" | "Q" | "quit" | "exit" => break,
            _ => println!("Unknown selection."),
        }
    }
    0
}

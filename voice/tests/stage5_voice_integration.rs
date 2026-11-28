//! Stage 5 Offline Voice, WAV Codec, VAD, Wake-Word & Immediate Barge-In Integration Suite
//! Author: Arinde Maurice

use std::fs;
use std::path::Path;

use raina_voice::audio_capture::write_wav_16k_mono;
use raina_voice::audio_output::decode_wav_pcm16;
use raina_voice::interruption::{BargeInCoordinator, InterruptionIntent};
use raina_voice::recognition::filter_whisper_hallucinations;
use raina_voice::streaming::VoiceConversationEngine;
use raina_voice::vad::{VadEvent, VoiceActivityDetector};
use raina_voice::wake_word::WakeMatch;
use raina_voice::VoiceProfile;

#[test]
fn test_wav_16k_pcm16_roundtrip_and_hallucination_filter() {
    let wav_path = std::env::temp_dir().join(format!("raina_s5_wav_{}.wav", std::process::id()));
    let original: Vec<i16> = (0..1600)
        .map(|i| (((i as f32) * 0.12).sin() * 12000.0) as i16)
        .collect();

    write_wav_16k_mono(&wav_path, &original).expect("encode wav");
    let raw_bytes = fs::read(&wav_path).expect("read wav");
    let (sr, decoded) = decode_wav_pcm16(&raw_bytes).expect("decode wav");

    assert_eq!(sr, 16000);
    assert_eq!(decoded.len(), original.len());
    assert_eq!(decoded[42], original[42]);
    let _ = fs::remove_file(&wav_path);

    assert_eq!(filter_whisper_hallucinations("[BLANK_AUDIO]"), "");
    assert_eq!(filter_whisper_hallucinations("Thank you."), "");
    assert_eq!(
        filter_whisper_hallucinations("Diagnose my computer right now."),
        "Diagnose my computer right now."
    );
}

#[test]
fn test_full_duplex_barge_in_wake_word_and_voice_modification_pipeline() {
    let mut engine = VoiceConversationEngine::initialize(Path::new("."), VoiceProfile::default());

    // 1. Wake-word detection & command extraction
    assert_eq!(
        engine.check_wake_word("Hey Rayna, check my network connection"),
        WakeMatch::WokenWithCommand("check my network connection".into())
    );

    // 2. VAD speech-onset triggers immediate barge-in abort flag
    let mut vad = VoiceActivityDetector::new(Path::new("."));
    let voiced_frame: Vec<i16> = (0..480)
        .map(|i| (((i as f32) * 0.09).sin() * 8000.0) as i16)
        .collect();
    let _ = vad.process_frame(&voiced_frame);
    let (ev, _) = vad.process_frame(&voiced_frame);
    assert_eq!(ev, VadEvent::SpeechOnset);

    engine.barge_in.trigger_immediate_barge_in();
    assert!(
        engine
            .barge_in
            .speech_abort_handle()
            .load(std::sync::atomic::Ordering::SeqCst)
    );

    // 3. Classify user barge-in speech & apply live voice speed/pitch adjustment
    let mod_intent = BargeInCoordinator::classify_interruption("Speak faster");
    assert!(matches!(mod_intent, InterruptionIntent::ModifyVoiceSetting { .. }));
    engine.apply_voice_modification_if_any(&mod_intent);
    assert!(engine.profile.speed_multiplier > 1.15);

    // 4. Compound task redirection ("Stop what you are doing and ...")
    let redir = BargeInCoordinator::classify_interruption(
        "Stop what you are doing and organise my documents",
    );
    assert_eq!(
        redir,
        InterruptionIntent::RedirectObjective {
            new_instruction: "organise my documents".into()
        }
    );
}

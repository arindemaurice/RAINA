//! Native Local Microphone Capture & RIFF/WAV 16kHz Encoder (`voice/audio_capture`).
//! Author: Arinde Maurice
//!
//! Uses Win32 `winmm.dll` (`waveIn*`) directly on Windows for zero-dependency 16kHz 16-bit mono PCM capture.

use std::fs::File;
use std::io::Write;
use std::path::Path;
use std::sync::atomic::{AtomicBool, Ordering};

#[derive(Debug, Clone)]
pub struct AudioInputDevice {
    pub id: u32,
    pub name: String,
}

/// Enumerates real local microphone input devices exposed by the OS.
#[cfg(target_os = "windows")]
pub fn list_input_devices() -> Vec<AudioInputDevice> {
    #[repr(C)]
    struct WaveInCapsW {
        mid: u16,
        pid: u16,
        driver_version: u32,
        pname: [u16; 32],
        formats: u32,
        channels: u16,
        reserved: u16,
    }

    #[link(name = "winmm")]
    extern "system" {
        fn waveInGetNumDevs() -> u32;
        fn waveInGetDevCapsW(u_device_id: usize, pwic: *mut WaveInCapsW, cbwic: u32) -> u32;
    }

    let mut out = Vec::new();
    unsafe {
        let count = waveInGetNumDevs();
        for id in 0..count {
            let mut caps = WaveInCapsW {
                mid: 0,
                pid: 0,
                driver_version: 0,
                pname: [0u16; 32],
                formats: 0,
                channels: 0,
                reserved: 0,
            };
            if waveInGetDevCapsW(id as usize, &mut caps, std::mem::size_of::<WaveInCapsW>() as u32) == 0 {
                let end = caps.pname.iter().position(|&c| c == 0).unwrap_or(caps.pname.len());
                let name = String::from_utf16_lossy(&caps.pname[..end]).trim().to_string();
                out.push(AudioInputDevice { id, name });
            }
        }
    }
    out
}

#[cfg(not(target_os = "windows"))]
pub fn list_input_devices() -> Vec<AudioInputDevice> {
    Vec::new()
}

/// Captures 16 kHz 16-bit mono PCM frames in 30 ms (`480`-sample) chunks via Win32 `waveIn`,
/// invoking `on_frame(&[i16]) -> bool` (return `false` to stop recording immediately).
#[cfg(target_os = "windows")]
pub fn capture_pcm16_stream<F>(
    max_duration_ms: u32,
    stop_flag: &AtomicBool,
    mut on_frame: F,
) -> Result<Vec<i16>, String>
where
    F: FnMut(&[i16]) -> bool,
{
    const WAVE_MAPPER: u32 = 0xFFFF_FFFF;
    const WAVE_FORMAT_PCM: u16 = 1;
    const CALLBACK_NULL: u32 = 0;
    const WHDR_DONE: u32 = 0x0000_0001;

    #[repr(C)]
    struct WaveFormatEx {
        w_format_tag: u16,
        n_channels: u16,
        n_samples_per_sec: u32,
        n_avg_bytes_per_sec: u32,
        n_block_align: u16,
        w_bits_per_sample: u16,
        cb_size: u16,
    }

    #[repr(C)]
    struct WaveHdr {
        lp_data: *mut u8,
        dw_buffer_length: u32,
        dw_bytes_recorded: u32,
        dw_user: usize,
        dw_flags: u32,
        dw_loops: u32,
        lp_next: *mut WaveHdr,
        reserved: usize,
    }

    #[link(name = "winmm")]
    extern "system" {
        fn waveInOpen(
            phwi: *mut *mut core::ffi::c_void,
            u_device_id: u32,
            pwfx: *const WaveFormatEx,
            dw_callback: usize,
            dw_instance: usize,
            fdw_open: u32,
        ) -> u32;
        fn waveInPrepareHeader(hwi: *mut core::ffi::c_void, pwh: *mut WaveHdr, cbwh: u32) -> u32;
        fn waveInUnprepareHeader(hwi: *mut core::ffi::c_void, pwh: *mut WaveHdr, cbwh: u32) -> u32;
        fn waveInAddBuffer(hwi: *mut core::ffi::c_void, pwh: *mut WaveHdr, cbwh: u32) -> u32;
        fn waveInStart(hwi: *mut core::ffi::c_void) -> u32;
        fn waveInReset(hwi: *mut core::ffi::c_void) -> u32;
        fn waveInClose(hwi: *mut core::ffi::c_void) -> u32;
    }

    let sample_rate = 16000u32;
    let frame_samples = 480usize; // 30 ms frame for VAD
    let frame_bytes = frame_samples * 2;

    let fmt = WaveFormatEx {
        w_format_tag: WAVE_FORMAT_PCM,
        n_channels: 1,
        n_samples_per_sec: sample_rate,
        n_avg_bytes_per_sec: sample_rate * 2,
        n_block_align: 2,
        w_bits_per_sample: 16,
        cb_size: 0,
    };

    unsafe {
        let mut hwi: *mut core::ffi::c_void = std::ptr::null_mut();
        let rc = waveInOpen(&mut hwi, WAVE_MAPPER, &fmt, 0, 0, CALLBACK_NULL);
        if rc != 0 || hwi.is_null() {
            return Err(format!("Win32 waveInOpen failed (MMRESULT={}) — check microphone privacy settings.", rc));
        }

        // Triple-buffered 30ms capture blocks so zero audio samples drop
        let mut bufs: Vec<Vec<i16>> = (0..4).map(|_| vec![0i16; frame_samples]).collect();
        let mut hdrs: Vec<WaveHdr> = Vec::with_capacity(4);
        let hdr_sz = std::mem::size_of::<WaveHdr>() as u32;

        for b in &mut bufs {
            let mut h = WaveHdr {
                lp_data: b.as_mut_ptr() as *mut u8,
                dw_buffer_length: frame_bytes as u32,
                dw_bytes_recorded: 0,
                dw_user: 0,
                dw_flags: 0,
                dw_loops: 0,
                lp_next: std::ptr::null_mut(),
                reserved: 0,
            };
            if waveInPrepareHeader(hwi, &mut h, hdr_sz) != 0 {
                let _ = waveInClose(hwi);
                return Err("waveInPrepareHeader failed".into());
            }
            hdrs.push(h);
        }

        for h in &mut hdrs {
            let _ = waveInAddBuffer(hwi, h, hdr_sz);
        }
        let _ = waveInStart(hwi);

        let mut all_samples = Vec::with_capacity((sample_rate as usize) * 6);
        let start = std::time::Instant::now();
        let mut idx = 0usize;

        while start.elapsed().as_millis() < max_duration_ms as u128 && !stop_flag.load(Ordering::SeqCst) {
            if (hdrs[idx].dw_flags & WHDR_DONE) != 0 {
                let recorded_samples = (hdrs[idx].dw_bytes_recorded as usize) / 2;
                if recorded_samples > 0 {
                    let slice = &bufs[idx][..recorded_samples];
                    all_samples.extend_from_slice(slice);
                    if !on_frame(slice) {
                        break;
                    }
                }
                hdrs[idx].dw_bytes_recorded = 0;
                hdrs[idx].dw_flags &= !WHDR_DONE;
                let _ = waveInAddBuffer(hwi, &mut hdrs[idx], hdr_sz);
                idx = (idx + 1) % hdrs.len();
            } else {
                std::thread::sleep(std::time::Duration::from_millis(6));
            }
        }

        let _ = waveInReset(hwi);
        for h in &mut hdrs {
            let _ = waveInUnprepareHeader(hwi, h, hdr_sz);
        }
        let _ = waveInClose(hwi);
        Ok(all_samples)
    }
}

#[cfg(not(target_os = "windows"))]
pub fn capture_pcm16_stream<F>(
    _max_duration_ms: u32,
    _stop_flag: &AtomicBool,
    _on_frame: F,
) -> Result<Vec<i16>, String>
where
    F: FnMut(&[i16]) -> bool,
{
    Err("Native waveIn capture requires Windows (ALSA/CoreAudio planned for Stages 7-8).".into())
}

/// Encodes 16-bit mono PCM samples into a standard RIFF/WAV file for `whisper.cpp`.
pub fn write_wav_16k_mono(path: &Path, samples: &[i16]) -> Result<(), String> {
    let data_bytes = (samples.len() * 2) as u32;
    let riff_size = 36u32.saturating_add(data_bytes);
    let sample_rate = 16000u32;

    let mut f = File::create(path).map_err(|e| format!("Failed creating WAV '{}': {}", path.display(), e))?;
    f.write_all(b"RIFF").map_err(|e| e.to_string())?;
    f.write_all(&riff_size.to_le_bytes()).map_err(|e| e.to_string())?;
    f.write_all(b"WAVEfmt ").map_err(|e| e.to_string())?;
    f.write_all(&16u32.to_le_bytes()).map_err(|e| e.to_string())?; // PCM fmt chunk len
    f.write_all(&1u16.to_le_bytes()).map_err(|e| e.to_string())?; // AudioFormat = 1 (PCM)
    f.write_all(&1u16.to_le_bytes()).map_err(|e| e.to_string())?; // NumChannels = 1
    f.write_all(&sample_rate.to_le_bytes()).map_err(|e| e.to_string())?;
    f.write_all(&(sample_rate * 2).to_le_bytes()).map_err(|e| e.to_string())?; // ByteRate
    f.write_all(&2u16.to_le_bytes()).map_err(|e| e.to_string())?; // BlockAlign
    f.write_all(&16u16.to_le_bytes()).map_err(|e| e.to_string())?; // BitsPerSample
    f.write_all(b"data").map_err(|e| e.to_string())?;
    f.write_all(&data_bytes.to_le_bytes()).map_err(|e| e.to_string())?;

    let mut raw = Vec::with_capacity(samples.len() * 2);
    for &s in samples {
        raw.extend_from_slice(&s.to_le_bytes());
    }
    f.write_all(&raw).map_err(|e| e.to_string())?;
    Ok(())
}

//! Real GGUF v1/v2/v3 binary header and KV metadata parser.
//! Author: Arinde Maurice
//!
//! Reads actual GGUF files directly from disk without external crates or simulated metadata.

use std::collections::HashMap;
use std::fs::File;
use std::io::{BufReader, Read};
use std::path::Path;

pub const GGUF_MAGIC: &[u8; 4] = b"GGUF";

#[derive(Debug, Clone)]
pub enum GgufValue {
    UInt8(u8),
    Int8(i8),
    UInt16(u16),
    Int16(i16),
    UInt32(u32),
    Int32(i32),
    Float32(f32),
    Bool(bool),
    String(String),
    ArrayLen(usize),
    UInt64(u64),
    Int64(i64),
    Float64(f64),
}

impl GgufValue {
    pub fn as_u64(&self) -> Option<u64> {
        match self {
            GgufValue::UInt8(v) => Some(*v as u64),
            GgufValue::UInt16(v) => Some(*v as u64),
            GgufValue::UInt32(v) => Some(*v as u64),
            GgufValue::UInt64(v) => Some(*v),
            GgufValue::Int32(v) if *v >= 0 => Some(*v as u64),
            GgufValue::Int64(v) if *v >= 0 => Some(*v as u64),
            _ => None,
        }
    }

    pub fn as_str(&self) -> Option<&str> {
        match self {
            GgufValue::String(s) => Some(s.as_str()),
            _ => None,
        }
    }
}

/// Extracted architectural & quantisation metadata from a real local `.gguf` file.
#[derive(Debug, Clone)]
pub struct GgufMetadata {
    pub gguf_version: u32,
    pub tensor_count: u64,
    pub metadata_kv_count: u64,
    pub file_size_bytes: u64,
    pub architecture: String,
    pub model_name: String,
    pub quantisation_label: String,
    pub file_type_code: Option<u32>,
    pub context_length: u32,
    pub block_count: u32,
    pub embedding_length: u32,
    pub head_count: u32,
    pub head_count_kv: u32,
}

impl GgufMetadata {
    /// Estimates runtime KV-cache footprint (FP16 K+V) for a given context size `n_ctx`.
    pub fn estimate_kv_cache_bytes(&self, n_ctx: u32) -> u64 {
        let layers = (self.block_count.max(1)) as u64;
        let embd = (self.embedding_length.max(512)) as u64;
        let heads = (self.head_count.max(1)) as u64;
        let heads_kv = (self.head_count_kv.max(1).min(self.head_count.max(1))) as u64;
        let head_dim = (embd / heads).max(64);
        // 2 (K & V) * 2 bytes (FP16) * layers * n_ctx * heads_kv * head_dim
        4u64.saturating_mul(layers)
            .saturating_mul(n_ctx as u64)
            .saturating_mul(heads_kv)
            .saturating_mul(head_dim)
    }

    /// Estimates total peak memory required (weights + KV cache + compute scratch buffer).
    pub fn estimate_total_memory_bytes(&self, n_ctx: u32) -> u64 {
        let kv = self.estimate_kv_cache_bytes(n_ctx);
        let compute_scratch: u64 = if self.embedding_length <= 2048 {
            160 * 1024 * 1024 // ~160 MiB scratch for compact 0.5B-3B models
        } else {
            352 * 1024 * 1024 // ~352 MiB scratch for 7B+ models
        };
        self.file_size_bytes
            .saturating_add(kv)
            .saturating_add(compute_scratch)
    }
}

pub fn inspect_gguf_file(path: &Path) -> Result<GgufMetadata, String> {
    let meta_fs = std::fs::metadata(path)
        .map_err(|e| format!("Cannot stat GGUF file '{}': {}", path.display(), e))?;
    let file_size_bytes = meta_fs.len();

    let file = File::open(path)
        .map_err(|e| format!("Cannot open GGUF file '{}': {}", path.display(), e))?;
    let mut r = BufReader::with_capacity(64 * 1024, file);

    let mut magic = [0u8; 4];
    r.read_exact(&mut magic)
        .map_err(|e| format!("Failed reading GGUF magic from '{}': {}", path.display(), e))?;
    if &magic != GGUF_MAGIC {
        return Err(format!(
            "File '{}' is not a valid GGUF model (invalid magic {:02x?})",
            path.display(),
            magic
        ));
    }

    let version = read_u32(&mut r)?;
    if !(1..=3).contains(&version) {
        return Err(format!(
            "Unsupported GGUF version {} in '{}'",
            version,
            path.display()
        ));
    }

    let tensor_count = if version == 1 {
        read_u32(&mut r)? as u64
    } else {
        read_u64(&mut r)?
    };
    let kv_count = if version == 1 {
        read_u32(&mut r)? as u64
    } else {
        read_u64(&mut r)?
    };

    if kv_count > 100_000 {
        return Err(format!("Corrupt GGUF KV count {} in '{}'", kv_count, path.display()));
    }

    let mut kv_map: HashMap<String, GgufValue> = HashMap::new();
    for _ in 0..kv_count {
        let key = read_gguf_string(&mut r, version)?;
        let val_type = read_u32(&mut r)?;
        let val = read_gguf_value(&mut r, val_type, version)?;
        kv_map.insert(key, val);
    }

    let arch = kv_map
        .get("general.architecture")
        .and_then(|v| v.as_str())
        .unwrap_or("llama")
        .to_string();

    let default_name = path
        .file_stem()
        .and_then(|s| s.to_str())
        .unwrap_or("unknown-gguf")
        .to_string();
    let model_name = kv_map
        .get("general.name")
        .and_then(|v| v.as_str())
        .unwrap_or(&default_name)
        .to_string();

    let file_type_code = kv_map
        .get("general.file_type")
        .and_then(|v| v.as_u64())
        .map(|v| v as u32);
    let quantisation_label = match file_type_code {
        Some(code) => file_type_to_quant_name(code).to_string(),
        None => infer_quant_from_filename(&default_name),
    };

    let lookup_arch_u32 = |suffix: &str, fallback: u32| -> u32 {
        let key = format!("{}.{}", arch, suffix);
        kv_map
            .get(&key)
            .and_then(|v| v.as_u64())
            .map(|v| v as u32)
            .unwrap_or(fallback)
    };

    let context_length = lookup_arch_u32("context_length", 4096);
    let block_count = lookup_arch_u32("block_count", 32);
    let embedding_length = lookup_arch_u32("embedding_length", 4096);
    let head_count = lookup_arch_u32("attention.head_count", 32);
    let head_count_kv = lookup_arch_u32("attention.head_count_kv", head_count);

    Ok(GgufMetadata {
        gguf_version: version,
        tensor_count,
        metadata_kv_count: kv_count,
        file_size_bytes,
        architecture: arch,
        model_name,
        quantisation_label,
        file_type_code,
        context_length,
        block_count,
        embedding_length,
        head_count,
        head_count_kv,
    })
}

fn file_type_to_quant_name(ft: u32) -> &'static str {
    match ft {
        0 => "F32",
        1 => "F16",
        2 => "Q4_0",
        3 => "Q4_1",
        7 => "Q8_0",
        8 => "Q5_0",
        9 => "Q5_1",
        10 => "Q2_K",
        11 => "Q3_K_S",
        12 => "Q3_K_M",
        13 => "Q3_K_L",
        14 => "Q4_K_S",
        15 => "Q4_K_M",
        16 => "Q5_K_S",
        17 => "Q5_K_M",
        18 => "Q6_K",
        19 => "IQ2_XXS",
        20 => "IQ2_XS",
        21 => "IQ3_XXS",
        22 => "IQ1_S",
        23 => "IQ4_NL",
        24 => "IQ3_S",
        25 => "IQ2_S",
        26 => "IQ4_XS",
        30 => "BF16",
        _ => "QUANT_CUSTOM",
    }
}

fn infer_quant_from_filename(stem: &str) -> String {
    let upper = stem.to_uppercase();
    for tag in &[
        "Q4_K_M", "Q4_K_S", "Q5_K_M", "Q5_K_S", "Q6_K", "Q8_0", "Q3_K_M", "Q2_K", "IQ4_XS", "F16", "BF16",
    ] {
        if upper.contains(tag) {
            return (*tag).to_string();
        }
    }
    "UNKNOWN".to_string()
}

fn read_u8<R: Read>(r: &mut R) -> Result<u8, String> {
    let mut b = [0u8; 1];
    r.read_exact(&mut b).map_err(|e| format!("EOF reading u8: {}", e))?;
    Ok(b[0])
}

fn read_u16<R: Read>(r: &mut R) -> Result<u16, String> {
    let mut b = [0u8; 2];
    r.read_exact(&mut b).map_err(|e| format!("EOF reading u16: {}", e))?;
    Ok(u16::from_le_bytes(b))
}

fn read_u32<R: Read>(r: &mut R) -> Result<u32, String> {
    let mut b = [0u8; 4];
    r.read_exact(&mut b).map_err(|e| format!("EOF reading u32: {}", e))?;
    Ok(u32::from_le_bytes(b))
}

fn read_u64<R: Read>(r: &mut R) -> Result<u64, String> {
    let mut b = [0u8; 8];
    r.read_exact(&mut b).map_err(|e| format!("EOF reading u64: {}", e))?;
    Ok(u64::from_le_bytes(b))
}

fn read_len<R: Read>(r: &mut R, version: u32) -> Result<usize, String> {
    if version == 1 {
        Ok(read_u32(r)? as usize)
    } else {
        let len = read_u64(r)?;
        if len > 64 * 1024 * 1024 {
            return Err(format!("GGUF string/array length too large: {}", len));
        }
        Ok(len as usize)
    }
}

fn read_gguf_string<R: Read>(r: &mut R, version: u32) -> Result<String, String> {
    let len = read_len(r, version)?;
    let mut buf = vec![0u8; len];
    r.read_exact(&mut buf)
        .map_err(|e| format!("EOF reading GGUF string of len {}: {}", len, e))?;
    Ok(String::from_utf8_lossy(&buf).into_owned())
}

fn read_gguf_value<R: Read>(r: &mut R, val_type: u32, version: u32) -> Result<GgufValue, String> {
    match val_type {
        0 => Ok(GgufValue::UInt8(read_u8(r)?)),
        1 => Ok(GgufValue::Int8(read_u8(r)? as i8)),
        2 => Ok(GgufValue::UInt16(read_u16(r)?)),
        3 => Ok(GgufValue::Int16(read_u16(r)? as i16)),
        4 => Ok(GgufValue::UInt32(read_u32(r)?)),
        5 => Ok(GgufValue::Int32(read_u32(r)? as i32)),
        6 => Ok(GgufValue::Float32(f32::from_bits(read_u32(r)?))),
        7 => Ok(GgufValue::Bool(read_u8(r)? != 0)),
        8 => Ok(GgufValue::String(read_gguf_string(r, version)?)),
        9 => {
            let elem_type = read_u32(r)?;
            let count = read_len(r, version)?;
            // Skip array payload cleanly without allocating giant token tables in RAM
            skip_gguf_array_elements(r, elem_type, count, version)?;
            Ok(GgufValue::ArrayLen(count))
        }
        10 => Ok(GgufValue::UInt64(read_u64(r)?)),
        11 => Ok(GgufValue::Int64(read_u64(r)? as i64)),
        12 => Ok(GgufValue::Float64(f64::from_bits(read_u64(r)?))),
        other => Err(format!("Unknown GGUF metadata value type {}", other)),
    }
}

fn skip_gguf_array_elements<R: Read>(
    r: &mut R,
    elem_type: u32,
    count: usize,
    version: u32,
) -> Result<(), String> {
    let fixed_size = match elem_type {
        0 | 1 | 7 => Some(1usize),
        2 | 3 => Some(2usize),
        4..=6 => Some(4usize),
        10..=12 => Some(8usize),
        _ => None,
    };

    if let Some(sz) = fixed_size {
        let mut remaining = count.checked_mul(sz).ok_or("GGUF array byte overflow")?;
        let mut sink = [0u8; 8192];
        while remaining > 0 {
            let chunk = remaining.min(sink.len());
            r.read_exact(&mut sink[..chunk])
                .map_err(|e| format!("EOF skipping GGUF array: {}", e))?;
            remaining -= chunk;
        }
        Ok(())
    } else {
        for _ in 0..count {
            let _ = read_gguf_value(r, elem_type, version)?;
        }
        Ok(())
    }
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;
    use std::io::Write;

    pub fn build_synthetic_gguf_v3(
        arch: &str,
        name: &str,
        file_type: u32,
        ctx_len: u32,
        layers: u32,
    ) -> Vec<u8> {
        let mut b = Vec::new();
        b.extend_from_slice(b"GGUF");
        b.extend_from_slice(&3u32.to_le_bytes()); // version 3
        b.extend_from_slice(&291u64.to_le_bytes()); // tensor_count
        b.extend_from_slice(&5u64.to_le_bytes()); // kv_count

        fn write_str(buf: &mut Vec<u8>, s: &str) {
            buf.extend_from_slice(&(s.len() as u64).to_le_bytes());
            buf.extend_from_slice(s.as_bytes());
        }
        fn write_kv_str(buf: &mut Vec<u8>, k: &str, v: &str) {
            write_str(buf, k);
            buf.extend_from_slice(&8u32.to_le_bytes());
            write_str(buf, v);
        }
        fn write_kv_u32(buf: &mut Vec<u8>, k: &str, v: u32) {
            write_str(buf, k);
            buf.extend_from_slice(&4u32.to_le_bytes());
            buf.extend_from_slice(&v.to_le_bytes());
        }

        write_kv_str(&mut b, "general.architecture", arch);
        write_kv_str(&mut b, "general.name", name);
        write_kv_u32(&mut b, "general.file_type", file_type);
        write_kv_u32(&mut b, &format!("{}.context_length", arch), ctx_len);
        write_kv_u32(&mut b, &format!("{}.block_count", arch), layers);
        b
    }

    #[test]
    fn test_parse_valid_gguf_v3_and_reject_corrupt() {
        let tmp_dir = std::env::temp_dir();
        let valid_path = tmp_dir.join("raina_test_valid.gguf");
        let bytes = build_synthetic_gguf_v3("qwen2", "RAINA-Test-7B-Instruct", 15, 32768, 28);
        {
            let mut f = File::create(&valid_path).unwrap();
            f.write_all(&bytes).unwrap();
        }

        let meta = inspect_gguf_file(&valid_path).expect("valid GGUF must parse");
        assert_eq!(meta.gguf_version, 3);
        assert_eq!(meta.tensor_count, 291);
        assert_eq!(meta.architecture, "qwen2");
        assert_eq!(meta.model_name, "RAINA-Test-7B-Instruct");
        assert_eq!(meta.quantisation_label, "Q4_K_M");
        assert_eq!(meta.context_length, 32768);
        assert_eq!(meta.block_count, 28);
        let _ = std::fs::remove_file(&valid_path);

        let bad_path = tmp_dir.join("raina_test_bad.gguf");
        std::fs::write(&bad_path, b"NOT_A_GGUF_FILE").unwrap();
        assert!(inspect_gguf_file(&bad_path).is_err());
        let _ = std::fs::remove_file(&bad_path);
    }
}

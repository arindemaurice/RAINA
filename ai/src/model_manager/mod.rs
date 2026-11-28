//! Local GGUF Model Discovery, Installation Verification, and Version/Configuration Registry.
//! Author: Arinde Maurice

pub mod gguf;
pub mod sha256;

use std::fs;
use std::path::{Path, PathBuf};

use gguf::{inspect_gguf_file, GgufMetadata};
use sha256::sha256_file;

/// Persistent record of a locally discovered & verified GGUF model.
#[derive(Debug, Clone)]
pub struct LocalModelRecord {
    pub id: String,
    pub path: PathBuf,
    pub sha256: Option<String>,
    pub metadata: GgufMetadata,
    pub verified_publisher: String,
}

impl LocalModelRecord {
    pub fn to_json(&self) -> String {
        let sha_field = match &self.sha256 {
            Some(h) => format!("\"{}\"", h),
            None => "null".to_string(),
        };
        format!(
            concat!(
                "{{\n",
                "    \"id\": \"{}\",\n",
                "    \"path\": \"{}\",\n",
                "    \"sha256\": {},\n",
                "    \"verified_publisher\": \"{}\",\n",
                "    \"model_name\": \"{}\",\n",
                "    \"architecture\": \"{}\",\n",
                "    \"quantisation\": \"{}\",\n",
                "    \"gguf_version\": {},\n",
                "    \"file_size_bytes\": {},\n",
                "    \"context_length\": {},\n",
                "    \"block_count\": {}\n",
                "  }}"
            ),
            escape_str(&self.id),
            escape_str(&self.path.display().to_string()),
            sha_field,
            escape_str(&self.verified_publisher),
            escape_str(&self.metadata.model_name),
            escape_str(&self.metadata.architecture),
            escape_str(&self.metadata.quantisation_label),
            self.metadata.gguf_version,
            self.metadata.file_size_bytes,
            self.metadata.context_length,
            self.metadata.block_count,
        )
    }
}

pub struct ModelManager {
    pub models_root: PathBuf,
    pub installed_dir: PathBuf,
    pub manifests_dir: PathBuf,
}

impl ModelManager {
    pub fn new(workspace_root: &Path) -> Result<Self, String> {
        let models_root = workspace_root.join("models");
        let installed_dir = models_root.join("installed");
        let manifests_dir = models_root.join("manifests");

        fs::create_dir_all(&installed_dir)
            .map_err(|e| format!("Failed creating '{}': {}", installed_dir.display(), e))?;
        fs::create_dir_all(&manifests_dir)
            .map_err(|e| format!("Failed creating '{}': {}", manifests_dir.display(), e))?;

        Ok(Self {
            models_root,
            installed_dir,
            manifests_dir,
        })
    }

    /// Enforces RAINA Non-Negotiable Rule #1 & #3: rejects any remote URL as a model source.
    pub fn validate_offline_model_path(path_or_ref: &str) -> Result<PathBuf, String> {
        let trimmed = path_or_ref.trim();
        let lower = trimmed.to_lowercase();
        if lower.starts_with("http://")
            || lower.starts_with("https://")
            || lower.starts_with("ws://")
            || lower.starts_with("wss://")
            || lower.starts_with("openai://")
        {
            return Err(
                "External AI URLs/APIs are strictly prohibited in RAINA. Provide a local .gguf file path."
                    .to_string(),
            );
        }
        Ok(PathBuf::from(trimmed))
    }

    /// Scans `models/installed/` (and any extra local directories) for valid `.gguf` files.
    pub fn discover_local_models(&self, compute_hashes: bool) -> Vec<LocalModelRecord> {
        let mut records = Vec::new();
        self.scan_dir_recursive(&self.installed_dir, compute_hashes, &mut records);
        // Sort largest/strongest models first for intelligence-first selection
        records.sort_by(|a, b| b.metadata.file_size_bytes.cmp(&a.metadata.file_size_bytes));
        records
    }

    /// Inspects a single local `.gguf` file and builds a `LocalModelRecord`.
    pub fn inspect_model(
        &self,
        model_path: &Path,
        compute_sha256: bool,
    ) -> Result<LocalModelRecord, String> {
        let _ = Self::validate_offline_model_path(&model_path.display().to_string())?;
        if !model_path.exists() {
            return Err(format!("Local GGUF model not found at '{}'", model_path.display()));
        }
        let metadata = inspect_gguf_file(model_path)?;
        let sha256 = if compute_sha256 {
            Some(sha256_file(model_path)?)
        } else {
            None
        };
        let id = model_path
            .file_stem()
            .and_then(|s| s.to_str())
            .unwrap_or("local-gguf")
            .to_lowercase();

        Ok(LocalModelRecord {
            id,
            path: model_path.to_path_buf(),
            sha256,
            metadata,
            verified_publisher: "Arinde Maurice (RAINA Local Manifest)".to_string(),
        })
    }

    /// Persists the local model version & configuration manifest to `models/manifests/registry.json`.
    pub fn save_registry_manifest(&self, records: &[LocalModelRecord]) -> Result<PathBuf, String> {
        let items: Vec<String> = records.iter().map(|r| r.to_json()).collect();
        let doc = format!(
            concat!(
                "{{\n",
                "  \"schema_version\": \"1.0.0\",\n",
                "  \"author\": \"Arinde Maurice\",\n",
                "  \"engine\": \"llama.cpp\",\n",
                "  \"offline_only\": true,\n",
                "  \"models\": [\n  {}\n  ]\n",
                "}}\n"
            ),
            items.join(",\n  ")
        );
        let out_path = self.manifests_dir.join("registry.json");
        fs::write(&out_path, doc)
            .map_err(|e| format!("Failed writing manifest '{}': {}", out_path.display(), e))?;
        Ok(out_path)
    }

    fn scan_dir_recursive(
        &self,
        dir: &Path,
        compute_hashes: bool,
        out: &mut Vec<LocalModelRecord>,
    ) {
        let entries = match fs::read_dir(dir) {
            Ok(e) => e,
            Err(_) => return,
        };
        for entry in entries.flatten() {
            let p = entry.path();
            if p.is_dir() {
                self.scan_dir_recursive(&p, compute_hashes, out);
            } else if p
                .extension()
                .and_then(|s| s.to_str())
                .map(|ext| ext.eq_ignore_ascii_case("gguf"))
                .unwrap_or(false)
            {
                if let Ok(rec) = self.inspect_model(&p, compute_hashes) {
                    out.push(rec);
                }
            }
        }
    }
}

fn escape_str(s: &str) -> String {
    s.replace('\\', "\\\\").replace('"', "\\\"")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_rejects_external_cloud_urls() {
        assert!(ModelManager::validate_offline_model_path("https://api.openai.com/v1").is_err());
        assert!(ModelManager::validate_offline_model_path("http://remote/model.gguf").is_err());
        assert!(ModelManager::validate_offline_model_path("models/installed/qwen.gguf").is_ok());
    }
}

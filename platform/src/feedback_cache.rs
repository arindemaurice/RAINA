//! Learned User Command & Feedback Cache (`platform/feedback_cache`).
//! Author: Arinde Maurice
//!
//! Implements the `Learn` stage of `Understand -> Reason -> Plan -> Execute -> Observe -> Verify -> Learn`
//! (inspired by GriffinX feedback caching, persisted 100% locally).

use std::collections::BTreeMap;
use std::fs;
use std::path::{Path, PathBuf};

pub struct FeedbackLearningCache {
    cache_file: PathBuf,
    phrase_to_intent: BTreeMap<String, String>,
}

impl FeedbackLearningCache {
    pub fn load_or_create(workspace_root: &Path) -> Self {
        let dir = workspace_root.join("database");
        let _ = fs::create_dir_all(&dir);
        let cache_file = dir.join("learned_shortcuts.tsv");
        let mut map = BTreeMap::new();
        if let Ok(txt) = fs::read_to_string(&cache_file) {
            for ln in txt.lines() {
                if let Some((k, v)) = ln.split_once('\t') {
                    map.insert(k.trim().to_string(), v.trim().to_string());
                }
            }
        }
        Self {
            cache_file,
            phrase_to_intent: map,
        }
    }

    pub fn record_successful_mapping(&mut self, spoken_phrase: &str, canonical_instruction: &str) {
        let key = spoken_phrase.trim().to_ascii_lowercase();
        if key.is_empty() {
            return;
        }
        self.phrase_to_intent
            .insert(key, canonical_instruction.trim().to_string());
        let mut out = String::new();
        for (k, v) in &self.phrase_to_intent {
            out.push_str(&format!("{}\t{}\n", k.replace('\t', " "), v.replace('\t', " ")));
        }
        let _ = fs::write(&self.cache_file, out.as_bytes());
    }

    pub fn lookup(&self, spoken_phrase: &str) -> Option<&str> {
        let key = spoken_phrase.trim().to_ascii_lowercase();
        self.phrase_to_intent.get(&key).map(|s| s.as_str())
    }
}

//! Pure-Rust Offline BM25 Document RAG & Smart File Search Engine (`platform/offline_rag`).
//! Author: Arinde Maurice
//!
//! Inspired by DARIA & VCM_AI, engineered in pure zero-dependency Rust:
//! Indexes local `.md`, `.txt`, `.rs`, `.py`, `.dart`, `.json`, `.toml`, `.csv` documents into chunks
//! and retrieves top-ranked passages completely offline using Okapi BM25 scoring!

use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};

const INDEXABLE_EXTS: &[&str] = &[
    "md", "txt", "rs", "py", "dart", "json", "toml", "csv", "yaml", "yml", "html", "sql",
];

#[derive(Debug, Clone)]
pub struct DocumentChunk {
    pub source_path: PathBuf,
    pub chunk_index: usize,
    pub text: String,
    term_freqs: HashMap<String, usize>,
    token_len: usize,
}

#[derive(Debug, Clone)]
pub struct RagHit {
    pub source_path: PathBuf,
    pub chunk_index: usize,
    pub score: f64,
    pub snippet: String,
}

#[derive(Default)]
pub struct OfflineRagIndex {
    chunks: Vec<DocumentChunk>,
    doc_freq: HashMap<String, usize>,
    avg_chunk_len: f64,
}

impl OfflineRagIndex {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn chunk_count(&self) -> usize {
        self.chunks.len()
    }

    /// Indexes all supported text/code documents inside `folder` into ~600-char overlapping chunks.
    pub fn index_directory(&mut self, folder: &Path) -> usize {
        let before = self.chunks.len();
        self.walk_and_index(folder, 0, 4);
        self.recompute_stats();
        self.chunks.len().saturating_sub(before)
    }

    /// Queries the local index using Okapi BM25 (`k1 = 1.5`, `b = 0.75`) and returns the top `k` passages.
    pub fn retrieve(&self, query: &str, top_k: usize) -> Vec<RagHit> {
        if self.chunks.is_empty() {
            return Vec::new();
        }
        let q_terms = tokenize(query);
        if q_terms.is_empty() {
            return Vec::new();
        }

        let n_docs = self.chunks.len() as f64;
        let k1 = 1.5f64;
        let b = 0.75f64;
        let avg_dl = self.avg_chunk_len.max(1.0);

        let mut scored: Vec<RagHit> = Vec::new();
        for ch in &self.chunks {
            let mut score = 0.0f64;
            for term in &q_terms {
                let tf = *ch.term_freqs.get(term).unwrap_or(&0) as f64;
                if tf == 0.0 {
                    continue;
                }
                let df = *self.doc_freq.get(term).unwrap_or(&0) as f64;
                let idf = (((n_docs - df + 0.5) / (df + 0.5)) + 1.0).ln();
                let denom = tf + k1 * (1.0 - b + b * ((ch.token_len as f64) / avg_dl));
                score += idf * ((tf * (k1 + 1.0)) / denom);
            }
            if score > 0.0 {
                scored.push(RagHit {
                    source_path: ch.source_path.clone(),
                    chunk_index: ch.chunk_index,
                    score,
                    snippet: ch.text.clone(),
                });
            }
        }

        scored.sort_by(|a, b| b.score.partial_cmp(&a.score).unwrap_or(std::cmp::Ordering::Equal));
        scored.truncate(top_k);
        scored
    }

    fn walk_and_index(&mut self, dir: &Path, depth: usize, max_depth: usize) {
        if depth > max_depth {
            return;
        }
        let Ok(rd) = fs::read_dir(dir) else { return };
        for entry in rd.flatten() {
            let p = entry.path();
            let name = p.file_name().and_then(|s| s.to_str()).unwrap_or("");
            if matches!(name, ".git" | "target" | "node_modules" | "dist" | "models") {
                continue;
            }
            if p.is_dir() {
                self.walk_and_index(&p, depth + 1, max_depth);
            } else if let Some(ext) = p.extension().and_then(|s| s.to_str()) {
                if INDEXABLE_EXTS.contains(&ext.to_ascii_lowercase().as_str()) {
                    if let Ok(meta) = p.metadata() {
                        if meta.len() <= 512 * 1024 {
                            if let Ok(text) = fs::read_to_string(&p) {
                                self.add_document(&p, &text);
                            }
                        }
                    }
                }
            }
        }
    }

    pub fn add_document(&mut self, path: &Path, content: &str) {
        let paras: Vec<&str> = content.split("\n\n").collect();
        let mut current = String::new();
        let mut idx = 0usize;

        for para in paras {
            let trimmed = para.trim();
            if trimmed.is_empty() {
                continue;
            }
            if current.len() + trimmed.len() > 650 && !current.is_empty() {
                self.push_chunk(path, idx, &current);
                idx += 1;
                current.clear();
            }
            if !current.is_empty() {
                current.push_str("\n\n");
            }
            current.push_str(trimmed);
        }
        if !current.is_empty() {
            self.push_chunk(path, idx, &current);
        }
    }

    fn push_chunk(&mut self, path: &Path, chunk_index: usize, text: &str) {
        let tokens = tokenize(text);
        if tokens.is_empty() {
            return;
        }
        let mut freqs = HashMap::new();
        for t in &tokens {
            *freqs.entry(t.clone()).or_insert(0) += 1;
        }
        self.chunks.push(DocumentChunk {
            source_path: path.to_path_buf(),
            chunk_index,
            text: text.to_string(),
            term_freqs: freqs,
            token_len: tokens.len(),
        });
    }

    fn recompute_stats(&mut self) {
        self.doc_freq.clear();
        let mut total_len = 0usize;
        for ch in &self.chunks {
            total_len += ch.token_len;
            let unique: HashSet<&String> = ch.term_freqs.keys().collect();
            for term in unique {
                *self.doc_freq.entry(term.clone()).or_insert(0) += 1;
            }
        }
        self.avg_chunk_len = if self.chunks.is_empty() {
            0.0
        } else {
            (total_len as f64) / (self.chunks.len() as f64)
        };
    }
}

fn tokenize(text: &str) -> Vec<String> {
    const STOP_WORDS: &[&str] = &[
        "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "will", "into",
    ];
    text.split(|c: char| !c.is_alphanumeric() && c != '_')
        .map(|w| w.to_ascii_lowercase())
        .filter(|w| w.len() >= 2 && !STOP_WORDS.contains(&w.as_str()))
        .collect()
}

//! Duplicate File Detector (SHA-256) & Large-File Scanner (`platform/file_intelligence`).
//! Author: Arinde Maurice

use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};

use raina_ai::model_manager::sha256::sha256_file;

#[derive(Debug, Clone)]
pub struct LargeFileEntry {
    pub path: PathBuf,
    pub size_bytes: u64,
}

#[derive(Debug, Clone)]
pub struct DuplicateGroup {
    pub sha256: String,
    pub size_bytes: u64,
    pub files: Vec<PathBuf>,
}

/// Discovers the largest files inside `root_dir` (up to `max_depth` directory levels).
pub fn find_large_files(root_dir: &Path, min_bytes: u64, top_n: usize) -> Vec<LargeFileEntry> {
    let mut found = Vec::new();
    walk_files(root_dir, 0, 5, &mut |path, size| {
        if size >= min_bytes {
            found.push(LargeFileEntry {
                path: path.to_path_buf(),
                size_bytes: size,
            });
        }
    });
    found.sort_by(|a, b| b.size_bytes.cmp(&a.size_bytes));
    found.truncate(top_n);
    found
}

/// Identifies exact duplicate files inside `root_dir` by grouping identical byte sizes first,
/// then verifying FIPS SHA-256 digests so non-identical files are never misclassified.
pub fn find_duplicate_files(root_dir: &Path) -> Vec<DuplicateGroup> {
    let mut by_size: HashMap<u64, Vec<PathBuf>> = HashMap::new();
    walk_files(root_dir, 0, 5, &mut |path, size| {
        if size > 0 {
            by_size.entry(size).or_default().push(path.to_path_buf());
        }
    });

    let mut groups = Vec::new();
    for (size, candidates) in by_size {
        if candidates.len() < 2 {
            continue;
        }
        let mut by_hash: HashMap<String, Vec<PathBuf>> = HashMap::new();
        for p in candidates {
            if let Ok(h) = sha256_file(&p) {
                by_hash.entry(h).or_default().push(p);
            }
        }
        for (sha256, mut files) in by_hash {
            if files.len() >= 2 {
                files.sort();
                groups.push(DuplicateGroup {
                    sha256,
                    size_bytes: size,
                    files,
                });
            }
        }
    }
    groups.sort_by(|a, b| b.size_bytes.cmp(&a.size_bytes));
    groups
}

fn walk_files<F>(dir: &Path, depth: usize, max_depth: usize, cb: &mut F)
where
    F: FnMut(&Path, u64),
{
    if depth > max_depth {
        return;
    }
    let entries = match fs::read_dir(dir) {
        Ok(e) => e,
        Err(_) => return,
    };
    for entry in entries.flatten() {
        let p = entry.path();
        let name = p.file_name().and_then(|s| s.to_str()).unwrap_or("");
        if matches!(name, ".git" | "target" | "node_modules" | ".dart_tool") {
            continue;
        }
        if let Ok(meta) = entry.metadata() {
            if meta.is_dir() {
                walk_files(&p, depth + 1, max_depth, cb);
            } else if meta.is_file() {
                cb(&p, meta.len());
            }
        }
    }
}

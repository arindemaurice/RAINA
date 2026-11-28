# Automation & Tools — RAINA (Author: Arinde Maurice)

Every tool has a contract (tier, idempotency) and a `verify_system_state` check against the real OS.

| Tool | Tier | Verifies |
|---|---|---|
| inspect_hardware / network / peripherals / platform_capabilities | Green | Non-empty live probe |
| inspect_running_processes / startup_apps / services | Green | Snapshot taken |
| discover_installed_apps | Green | Registry query |
| find_large_files / find_duplicate_files (SHA-256) / rag_query_documents (BM25) | Green | Target exists |
| inspect_directory | Green | Directory accessible |
| create_directory / write_text_file / move_or_rename_file / organise_directory_by_type | Amber (reversible) | Disk state + SHA-256, undo journal |
| quarantine_file | Red | Needs explicit approval; recoverable |

Crash safety: non-idempotent steps are journalled before dispatch; after a crash RAINA verifies disk state and pauses instead of repeating them.
Learning: successful instructions are cached locally (`database/learned_shortcuts.tsv`).
Example phrases: "diagnose my computer", "check network", "check installed apps", "find duplicates in <folder>", "ask docs <folder> : <question>", "organise folder <path>", "quarantine file <path>", "platform capabilities".

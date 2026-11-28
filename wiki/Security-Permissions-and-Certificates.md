# Security, Permissions and Certificates

- Tiers: **Green** read-only · **Amber** reversible (undo journal) · **Red** needs explicit approval.
- Local audit trail of every step. No external AI APIs (enforced by a source audit test).
- Binaries and scripts are Authenticode-signed with a self-signed `CN=Arinde Maurice` certificate; `SHA256SUMS.txt` lists hashes. Self-signed means Windows shows an unknown publisher until you trust `ArindeMaurice-CodeSign.cer` — a CA certificate would be needed for public trust.
- Verify: `Get-AuthenticodeSignature <file>` and `Get-FileHash <file>`.

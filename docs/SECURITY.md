# Security & Sensitive-Data Exclusion Policy

MintRestore is designed to back up **customizations**, never secrets or credentials.

## Excluded by Default

- SSH private keys (`~/.ssh/id_*`, `authorized_keys`, `known_hosts`)
- GPG keyrings (`~/.gnupg`) and system keyrings (`keyrings/`, `kwalletd/`)
- Browser password stores, cookies, and authentication databases (`key4.db`, `logins.json`, `cert9.db`, `cookies.sqlite`, Chromium `Login Data`, `Cookies`, `Web Data`)
- Token files (`*.pem`, `*.key`, `*.p12`, `*.kdbx`, `.netrc`, `.git-credentials`, `gh-hosts.yml`)
- Redundant editor/terminal backups (`*.backup*`, `*.before-fix*`, `*.orig`, `Cache/`, `GPUCache/`)

## Runtime Safeguards

- **Path traversal validation:** All restored relative paths are resolved and verified against the target root via `validate_safe_subpath()`.
- **Pre-overwrite snapshots:** Existing target files are copied to `~/.local/share/mintrestore/rollbacks/` before modification.
- **Secret redaction:** Token patterns (`ghp_`, `gho_`, `github_pat_`, private key headers) are redacted from logs.
- **Private repo enforcement:** GitHub repository validation checks `isPrivate` before pushing.

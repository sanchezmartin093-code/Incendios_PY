#!/usr/bin/env python3
"""Privacy guard: block credentials and private paths from being committed.

`.gitignore` only protects files that were never tracked. This guard runs at
commit time and fails when a staged file looks like a credential, lives under a
private directory, or contains token material. It is deliberately dependency-free
so every repository can vendor it and run it from a `pre-commit` hook.

Usage
-----
    python3 scripts/check_privacy.py                 # staged files (pre-commit default)
    python3 scripts/check_privacy.py path [path ...] # explicit paths
    python3 scripts/check_privacy.py --all           # every tracked file

Exit codes: 0 clean, 1 violation found.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

# Files whose name alone identifies them as credentials.
CREDENTIAL_NAMES = {
    ".zenodo_token",
    ".env",
    ".env.local",
    ".env.production",
    "credentials.json",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
}
CREDENTIAL_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".keystore", ".jks", ".ppk")
# Directories that must never reach a repository.
PRIVATE_SEGMENTS = {"_privado", "identificables", "privado"}
ALLOWED_EXCEPTIONS = {".env.example", ".env.sample", ".env.template"}

# Patterns require the full credential shape, never a bare prefix: a literal
# `AKIA` appears in this file's own pattern table and must not self-trigger.
CONTENT_PATTERNS = (
    (re.compile(rb"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----"), "private key"),
    (re.compile(rb"ghp_[A-Za-z0-9]{20,}"), "GitHub personal access token"),
    (re.compile(rb"github_pat_[A-Za-z0-9_]{20,}"), "GitHub fine-grained token"),
    (re.compile(rb"AKIA[0-9A-Z]{16}"), "AWS access key id"),
    (re.compile(rb"xox[baprs]-[A-Za-z0-9-]{10,}"), "Slack token"),
    (re.compile(rb"sk-[A-Za-z0-9]{24,}"), "OpenAI-style secret key"),
)
MAX_SCAN_BYTES = 1_000_000


def staged_files() -> list[Path]:
    out = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        capture_output=True,
        text=True,
        check=False,
    )
    return [Path(line) for line in out.stdout.splitlines() if line.strip()]


def tracked_files() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files"], capture_output=True, text=True, check=False
    )
    return [Path(line) for line in out.stdout.splitlines() if line.strip()]


def credential_reason(path: Path) -> str | None:
    name = path.name.lower()
    if name in ALLOWED_EXCEPTIONS:
        return None
    if name in CREDENTIAL_NAMES or name.startswith(("id_rsa", "id_ed25519")):
        return "credential file"
    if name.endswith(CREDENTIAL_SUFFIXES):
        return "credential file"
    if name.startswith("token") and name.endswith((".txt", ".md", ".json")):
        return "credential file"
    return None


def private_reason(path: Path) -> str | None:
    if any(part.lower() in PRIVATE_SEGMENTS for part in path.parts[:-1]):
        return "path inside a private directory"
    return None


def content_reason(path: Path) -> str | None:
    try:
        if not path.is_file() or path.stat().st_size > MAX_SCAN_BYTES:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    for pattern, label in CONTENT_PATTERNS:
        if pattern.search(data):
            return f"embedded {label}"
    return None


def main(argv: list[str]) -> int:
    if "--all" in argv:
        candidates = tracked_files()
    elif argv:
        candidates = [Path(a) for a in argv if a != "--all"]
    else:
        candidates = staged_files()

    violations: list[tuple[Path, str]] = []
    for path in candidates:
        for reason in (credential_reason(path), private_reason(path), content_reason(path)):
            if reason:
                violations.append((path, reason))
                break

    if violations:
        print("FAIL privacy guard: these files must not be committed")
        for path, reason in violations:
            print(f"  {path}: {reason}")
        print(
            "\nFix: move the file outside the repository, or keep it under a "
            "gitignored private directory."
        )
        return 1

    print(f"OK privacy guard: {len(candidates)} file(s) checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

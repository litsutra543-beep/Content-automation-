#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="${1:-all}"
cd "$ROOT"

case "$MODE" in
  --staged)
    mapfile -d '' files < <(git diff --cached --name-only --diff-filter=ACMR -z)
    ;;
  all)
    mapfile -d '' files < <(
      {
        git ls-files -z
        git ls-files --others --exclude-standard -z
      } | sort -zu
    )
    ;;
  *)
    printf 'Usage: %s [--staged]\n' "$0" >&2
    exit 2
    ;;
esac

if ((${#files[@]} == 0)); then
  printf 'Secret scan passed: no files to scan.\n'
  exit 0
fi

python3 - "$MODE" "${files[@]}" <<'PY'
import re
import subprocess
import sys
from pathlib import Path

mode = sys.argv[1]
names = sys.argv[2:]
blocked_name = re.compile(
    r"(^|/)\.env(?:\..*)?$|(^|/)secrets?(?:/|$)|"
    r"(^|/)[^/]*token[^/]*\.json$|(^|/)client_secret[^/]*\.json$|"
    r"(^|/)credentials[^/]*\.json$|(^|/)[^/]*\.(?:pem|p12|pfx|key)$",
    re.IGNORECASE,
)
credential_patterns = (
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{30,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
    ("Google OAuth client secret", re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{20,}\b")),
    ("OpenAI-compatible API key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b")),
    ("Hugging Face token", re.compile(r"\bhf_[A-Za-z0-9]{30,}\b")),
    ("Meta access token", re.compile(r"\bEAA[A-Za-z0-9]{40,}\b")),
    ("Telegram bot token", re.compile(r"\b\d{8,12}:[A-Za-z0-9_-]{30,}\b")),
    ("GitLab token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b")),
    ("Supabase secret key", re.compile(r"\bsb_secret_[A-Za-z0-9_-]{20,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    (
        "literal credential assignment",
        re.compile(
            r"""(?i)\b(?:api[_-]?key|access[_-]?token|client[_-]?secret|password|token|secret)\b"""
            r"""\s*[:=]\s*["'](?!\$\{\{|(?:\$\(|os\.environ|None|null|your_|replace_|example|placeholder|changeme))"""
            r"""[^"' \t]{8,}["']"""
        ),
    ),
)
failures = []
for name in names:
    path = Path(name)
    normalized = name.replace("\\", "/")
    base_name = normalized.rsplit("/", 1)[-1].casefold()
    if blocked_name.search(normalized) or (
        base_name.startswith("secret") and normalized != "scripts/secret_scan.sh"
    ):
        failures.append(f"{name}: blocked secret/config filename")
        continue
    try:
        if mode == "--staged":
            result = subprocess.run(
                ["git", "show", f":{name}"],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            content = result.stdout.decode("utf-8", errors="ignore")
        else:
            if not path.is_file():
                continue
            content = path.read_text(encoding="utf-8", errors="ignore")
    except OSError as exc:
        failures.append(f"{name}: cannot read file ({exc})")
        continue
    except subprocess.CalledProcessError:
        failures.append(f"{name}: cannot read staged content")
        continue
    for label, pattern in credential_patterns:
        if pattern.search(content):
            failures.append(f"{name}: possible {label}")

if failures:
    print("Secret scan failed:", file=sys.stderr)
    for failure in failures:
        print(f"  {failure}", file=sys.stderr)
    sys.exit(1)
print(f"Secret scan passed: scanned {len(names)} files.")
PY

#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_DIR="${TOOLS_DIR:-$ROOT/tools}"
VENV_DIR="${VENV_DIR:-$TOOLS_DIR/.venv}"
SKIP_REPOSITORIES="${1:-}"
PYTHON_VERSION="${PYTHON_VERSION:-3.11}"

if ! command -v uv >/dev/null 2>&1; then
  curl --fail --silent --show-error --location https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
command -v uv >/dev/null

if [[ "$(id -u)" -eq 0 ]]; then
  apt-get update
  apt-get install -y --no-install-recommends ffmpeg git unzip fonts-dejavu-core python3-venv python3-pip curl libegl1 libgl1 libxkbcommon0 libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libatspi2.0-0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libpango-1.0-0 libcairo2 libasound2t64
else
  sudo -A apt-get update
  sudo -A apt-get install -y --no-install-recommends ffmpeg git unzip fonts-dejavu-core python3-venv python3-pip curl libegl1 libgl1 libxkbcommon0 libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libatspi2.0-0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libpango-1.0-0 libcairo2 libasound2t64
fi

uv venv --clear "$VENV_DIR" --python "$PYTHON_VERSION"
uv pip install --python "$VENV_DIR/bin/python" -r "$ROOT/requirements.txt"

if [[ "$SKIP_REPOSITORIES" != "--python-only" ]]; then
  mkdir -p "$TOOLS_DIR"
  repositories=(
    "https://github.com/NousResearch/hermes-agent.git hermes-agent"
  )
  for entry in "${repositories[@]}"; do
    read -r repository directory <<<"$entry"
    destination="$TOOLS_DIR/$directory"
    if [[ -d "$destination/.git" ]]; then
      printf 'Already cloned: %s\n' "$directory"
    elif [[ -e "$destination" ]]; then
      printf 'Refusing to overwrite non-git path: %s\n' "$destination" >&2
      exit 1
    else
      git clone --depth 1 "$repository" "$destination"
    fi
  done

  unzip -oq "$ROOT/vendor/ricksclips/ricksclips-style-kit.zip" -d "$TOOLS_DIR"
  unzip -oq "$ROOT/vendor/ricksclips/ricks-clips-checker.zip" -d "$TOOLS_DIR"
  if [[ ! -d "$TOOLS_DIR/ricksclips-style-kit" ]]; then
    mv "$TOOLS_DIR/ricksclips-style-kit-main" "$TOOLS_DIR/ricksclips-style-kit"
  else
    rm -rf "$TOOLS_DIR/ricksclips-style-kit-main"
  fi
  if [[ ! -d "$TOOLS_DIR/ricks-clips-checker" ]]; then
    mv "$TOOLS_DIR/ricks-clips-checker-main" "$TOOLS_DIR/ricks-clips-checker"
  else
    rm -rf "$TOOLS_DIR/ricks-clips-checker-main"
  fi
  uv pip install --python "$VENV_DIR/bin/python" \
    -r "$TOOLS_DIR/ricks-clips-checker/requirements.txt"
fi

"$VENV_DIR/bin/python" - <<'PY'
import importlib

modules = (
    "requests",
    "PIL",
    "numpy",
    "googleapiclient",
    "google_auth_oauthlib",
    "google_auth_httplib2",
    "edge_tts",
    "scipy",
    "pandas",
)
for module in modules:
    importlib.import_module(module)
    print(f"import ok: {module}")
PY

if [[ "$SKIP_REPOSITORIES" != "--python-only" ]]; then
  if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
    printf 'Node.js 22+ and npm are required for Ricks Clips rendering.\n' >&2
    exit 1
  fi
  node -e 'const [major] = process.versions.node.split(".").map(Number); if (major < 22) process.exit(1)' || {
    printf 'Ricks Clips rendering requires Node.js 22 or newer.\n' >&2
    exit 1
  }
  PROJECT_DIR="$TOOLS_DIR/ricksclips-action-project"
  bash "$TOOLS_DIR/ricksclips-style-kit/kit/tools/setup.sh" "$PROJECT_DIR"
  rm -f "$PROJECT_DIR/node_modules/playwright"
  npm install --prefix "$PROJECT_DIR" --no-save --no-audit --no-fund playwright@1.58.2
  "$PROJECT_DIR/node_modules/.bin/playwright" install --with-deps chromium
fi

for command in ffmpeg git; do
  command -v "$command" >/dev/null || {
    printf 'Required executable not found: %s\n' "$command" >&2
    exit 1
  }
done

if [[ -n "${GITHUB_PATH:-}" ]]; then
  printf '%s\n' "$VENV_DIR/bin" >>"$GITHUB_PATH"
fi
printf 'Tool setup complete (Python environment: %s)\n' "$VENV_DIR"

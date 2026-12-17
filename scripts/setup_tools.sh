#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_DIR="${TOOLS_DIR:-$ROOT/tools}"
VENV_DIR="${VENV_DIR:-$TOOLS_DIR/.venv}"
SKIP_REPOSITORIES="${1:-}"

if ! command -v uv >/dev/null 2>&1; then
  curl --fail --silent --show-error --location https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
command -v uv >/dev/null

if [[ "$(id -u)" -eq 0 ]]; then
  apt-get update
  apt-get install -y --no-install-recommends ffmpeg git rclone blender python3-venv python3-pip curl
else
  sudo -A apt-get update
  sudo -A apt-get install -y --no-install-recommends ffmpeg git rclone blender python3-venv python3-pip curl
fi

uv venv "$VENV_DIR"
uv pip install --python "$VENV_DIR/bin/python" -r "$ROOT/requirements.txt"

if [[ "$SKIP_REPOSITORIES" != "--python-only" ]]; then
  mkdir -p "$TOOLS_DIR"
  repositories=(
    "https://github.com/nexu-io/openmotion.git openmotion"
    "https://github.com/atharv01h/Stickman-Studio.git stickman-studio"
    "https://github.com/kajisho5/ffmpeg-skill.git ffmpeg-skill"
    "https://github.com/polotno-project/polotno-studio-app.git polotno"
    "https://github.com/gitroomhq/postiz-app.git postiz-reference"
    "https://github.com/NousResearch/hermes-agent.git hermes-agent"
    "https://github.com/cheaper-inference/OmniRoute.git omniroute"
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
fi

"$VENV_DIR/bin/python" - <<'PY'
import importlib

modules = (
    "requests",
    "PIL",
    "googleapiclient",
    "google_auth_oauthlib",
    "google_auth_httplib2",
    "huggingface_hub",
    "pytrends",
    "crawl4ai",
    "yt_dlp",
    "edge_tts",
    "soundfile",
    "kokoro_onnx",
    "pytgcalls",
    "telegram",
    "pipecat",
)
for module in modules:
    importlib.import_module(module)
    print(f"import ok: {module}")
PY

for command in ffmpeg rclone git blender; do
  command -v "$command" >/dev/null || {
    printf 'Required executable not found: %s\n' "$command" >&2
    exit 1
  }
done

if [[ -n "${GITHUB_PATH:-}" ]]; then
  printf '%s\n' "$VENV_DIR/bin" >>"$GITHUB_PATH"
fi
printf 'Tool setup complete (Python environment: %s)\n' "$VENV_DIR"

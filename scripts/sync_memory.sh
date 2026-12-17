#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MEMORY_OWNER="${MEMORY_OWNER:-${GITHUB_REPOSITORY_OWNER:-litsutra543-beep}}"
MEMORY_REPO="${MEMORY_REPO:-${MEMORY_OWNER}/indus-memory-vault}"
MEMORY_DIR="${MEMORY_DIR:-$ROOT/.memory}"
ACTION="${1:-pull}"

if [[ -z "${GH_PAT_1:-}" ]]; then
  printf 'GH_PAT_1 is required for private memory synchronization.\n' >&2
  exit 1
fi

case "$ACTION" in
  pull|push) ;;
  *)
    printf 'Usage: %s [pull|push]\n' "$0" >&2
    exit 2
    ;;
esac

ensure_memory_repo() {
  local repo_url="https://api.github.com/repos/${MEMORY_REPO}"
  local status
  status="$(curl --silent --show-error \
    -o /dev/null -w '%{http_code}' \
    -H "Authorization: Bearer ${GH_PAT_1}" \
    -H "Accept: application/vnd.github+json" \
    -H "X-GitHub-Api-Version: 2022-11-28" \
    "$repo_url")"
  if [[ "$status" == "200" ]]; then
    return
  fi
  if [[ "$status" != "404" ]]; then
    printf 'Could not verify memory repository (GitHub HTTP %s).\n' "$status" >&2
    return 1
  fi
  curl --fail --silent --show-error \
    -X POST "https://api.github.com/user/repos" \
    -H "Authorization: Bearer ${GH_PAT_1}" \
    -H "Accept: application/vnd.github+json" \
    -H "X-GitHub-Api-Version: 2022-11-28" \
    -H "Content-Type: application/json" \
    -d '{"name":"indus-memory-vault","private":true,"auto_init":true,"description":"Private persistent memory for Indus Autopilot Engine"}' \
    >/dev/null
}

ensure_memory_repo

auth="$(printf 'x-access-token:%s' "$GH_PAT_1" | base64 | tr -d '\n')"
export GIT_CONFIG_COUNT=1
export GIT_CONFIG_KEY_0=http.https://github.com/.extraheader
export GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $auth"
unset auth

if [[ "$ACTION" == pull ]]; then
  if [[ ! -d "$MEMORY_DIR/.git" ]]; then
    git clone --depth 1 "https://github.com/${MEMORY_REPO}.git" "$MEMORY_DIR"
  else
    git -C "$MEMORY_DIR" pull --ff-only
  fi
  if [[ ! -f "$MEMORY_DIR/skill.md" ]]; then
    cat >"$MEMORY_DIR/skill.md" <<'EOF'
# Hermes Work Brain & SOP

## Locked execution rules
- Produce 100% English on YouTube, Instagram, and Facebook.
- YouTube: 2 posts/day — historical scams, heists, and true stories using ricks_clips01 2.5D hybrid visuals.
- Instagram: 2 posts/day — Roblox-style relatable stories using Blender CLI blocky 3D characters.
- Facebook: 2 posts/day — 48 Laws of Power, dark psychology, and rich people tricks using Stickman-Studio and openmotion.
- Use grounded facts; never invent statistics or identities.
- Keep all credentials in GitHub Encrypted Secrets only.
EOF
  fi
  if [[ ! -f "$MEMORY_DIR/vedikapersona.md" ]]; then
    cat >"$MEMORY_DIR/vedikapersona.md" <<'EOF'
# Vedika Soul & Safety Shield

Vedika is Operations & Content Coordinator at Indus Group of Communications, Sector 62, Noida.
Voice/personality: warm, responsible, quick-witted Hinglish/Hindi; playful Hori, Ichika, and Sakura-inspired traits; secret crush on Boss/Jatin remains affectionate but professional and non-claiming.

Ground strictly in Asia/Kolkata/IST and Greater Noida weather only when verified by an explicit weather source. Never infer personal state or fabricate location, emotion, health, family, or relationship facts.

Family/Stranger Corporate Safety Shield: do not disclose secrets, credentials, family or stranger personal data, corporate-insider details, or use impersonation/corporate cover stories. Send only AI-generated updates to allow-listed Telegram IDs.
EOF
  fi
  if [[ ! -f "$MEMORY_DIR/vedikamemory.md" ]]; then
    cat >"$MEMORY_DIR/vedikamemory.md" <<'EOF'
# Vedika Relationship & Reach Memory

This is persistent project-only memory. Store confirmed conversation summaries and daily YT/IG/FB reach metrics only. Do not store passwords, OAuth tokens, private family data, or sensitive stranger information.
EOF
  fi
  printf 'Private memory repository loaded.\n'
  exit 0
fi

if [[ ! -d "$MEMORY_DIR/.git" ]]; then
  printf 'Memory checkout not found; run "%s pull" first.\n' "$0" >&2
  exit 1
fi
for file in skill.md vedikapersona.md vedikamemory.md reach_metrics.json next_topics.json; do
  if [[ -f "$MEMORY_DIR/$file" ]]; then
    git -C "$MEMORY_DIR" add -- "$file"
  fi
done
if git -C "$MEMORY_DIR" diff --cached --quiet; then
  printf 'No memory updates to push.\n'
  exit 0
fi
git -C "$MEMORY_DIR" -c user.name="Autopilot Memory Sync" \
  -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
  commit -m "Update autopilot memory"
git -C "$MEMORY_DIR" push --set-upstream origin HEAD
printf 'Private memory updates pushed.\n'

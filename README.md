# Indus Autopilot Engine

GitHub Actions-based content planning, simple vertical-video generation, opt-in
YouTube/Meta publishing, reach snapshots, and an allow-listed Telegram voice report.
The repository contains no credentials. Runtime credentials must be added as GitHub
Actions encrypted secrets; never add a `.env` file or credential JSON to Git.

## What runs

- `autopilot-content.yml` runs at 07:00 and 17:00 IST and can be dispatched with an optional
  first YouTube topic. It generates six videos: two each for YouTube, Instagram, and Facebook.
- `autopilot-publish.yml` runs at 09:00 and 19:30 IST. It generates the six variants, optionally
  publishes to YouTube/Facebook/Instagram, and captures available reach metrics.
  Publishing is **off by default**. Set the Actions variable `PUBLISH_ENABLED` to `true`, or
  dispatch the workflow and explicitly select `publish: true`.
- `vedika-call.yml` sends a short Telegram voice report daily at 21:00 IST or on manual
  dispatch, to the numeric Telegram IDs in `TELEGRAM_ALLOWED_USERS`. DND hours are configurable
  through `VEDIKA_DND_START_HOUR` / `VEDIKA_DND_END_HOUR` environment values (defaults 22:00–08:00
  IST). The GitHub Actions runner sends voice notes, not telephone or Telegram group calls.
- `src/llm_router.py` rotates across configured Groq, Gemini, and GitHub Models keys; image
  inference rotates across configured Hugging Face tokens and model endpoints. All values are
  read from environment variables only.

These workflows use GitHub-hosted Ubuntu runners and public actions. GitHub's pricing, fair-use,
runtime, rate-limit, and third-party API policies apply; "free unlimited compute" is not a
guarantee. Setup shallow-clones seven supporting repositories and installs Python integrations
from PyPI.

## Setup

1. In **Settings → Secrets and variables → Actions → Secrets**, add the secrets below.
   Values belong only in the GitHub secret store, not in this repository.
2. Set `PUBLISH_ENABLED` to `true` only after verifying YouTube and Meta account permissions.
   YouTube uploads default to public visibility (`YT_PRIVACY_STATUS` can override this). For
   Instagram, configure the rclone Actions secret and variables below; the workflow uploads both
   Instagram MP4s and derives their public URLs.
3. Private memory synchronization: add `GH_PAT_1` with repository creation and private-repository
   read/write scope, then set `MEMORY_SYNC_ENABLED=true`. On the first pull, the script creates
   `indus-memory-vault` privately via the GitHub REST API only if it does not exist, initializes
   `skill.md`, `vedikapersona.md`, and `vedikamemory.md`, and never overwrites existing files.
4. To install locally on Ubuntu 24.04, run `bash scripts/setup_tools.sh`. In Actions, this clones
   seven Git repositories in shallow mode, installs `requirements.txt` in an ignored virtual
   environment, and verifies imports. Use `bash scripts/setup_tools.sh --python-only` for jobs
   that do not need those repository checkouts.
5. Run `pipx install pre-commit && pre-commit install` to install the configured local
   pre-commit hook. You can also run `bash scripts/secret_scan.sh` for the whole worktree or
   `bash scripts/secret_scan.sh --staged` for staged content.

### GitHub Actions secrets

| Purpose | Secret names |
|---|---|
| Groq | `GROQ_API_KEY_1`, `GROQ_API_KEY_2`, `GROQ_API_KEY_3` |
| Gemini | `GEMINI_API_KEY_1`, `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3` |
| GitHub Models and private memory | `GH_PAT_1`, `GH_PAT_2` |
| FreeLLM text fallback | `FREELLM_API_KEY` |
| Hugging Face inference | `HF_TOKEN_1`, `HF_TOKEN_2` |
| Telegram voice reports | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_USERS` |
| YouTube | `YT_CLIENT_SECRET_JSON`, `YT_TOKEN_JSON` |
| Facebook and Instagram | `META_ACCESS_TOKEN`, `FB_PAGE_ID`, `IG_PAGE_1_ID`, `IG_PAGE_2_ID`, `IG_PRODUCT_PAGE_ID` |
| Public media storage | `RCLONE_CONFIG_DATA` |

Set these Actions **variables** (not secrets):

| Variable | Purpose |
|---|---|
| `RCLONE_REMOTE_PATH` | rclone destination root, for example `remote:public-content` |
| `RCLONE_PUBLIC_BASE_URL` | HTTPS base URL that publicly serves that same remote folder |
| `YT2_TOPIC` | Optional second YouTube historical-story topic |
| `IG_TOPIC_1`, `IG_TOPIC_2` | Optional Instagram story topics |
| `FB_TOPIC_1`, `FB_TOPIC_2` | Optional Facebook story topics |
| `PUBLISH_ENABLED` | Set to `true` to enable scheduled auto-publishing; otherwise publishing stays off |

`RCLONE_CONFIG_DATA` must be the raw contents of an rclone config file, stored only as an
encrypted Actions secret. Configure the remote for public read access and ensure its
`RCLONE_PUBLIC_BASE_URL` maps to the exact `RCLONE_REMOTE_PATH`.

`TELEGRAM_ALLOWED_USERS` is a comma-separated list of numeric Telegram user IDs. The three
Instagram IDs must be Instagram professional-account IDs supported by the configured Meta app.
Instagram publishing requires a publicly reachable video URL. YouTube unattended upload needs a
refresh token in `YT_TOKEN_JSON`; its OAuth consent/scopes and Meta permissions must be configured
outside this repository.

## Channels and current boundaries

The publisher supports two YouTube uploads, two Instagram Reels on the configured Instagram
professional account, and two Facebook Reels on the configured Page. Instagram media is uploaded
to configured public storage first. Reach snapshots are best-effort and depend on account/API
permissions.

**Current implementation boundary:** the six variants currently use the shared static-card video
factory with optional AI backgrounds. Blender templates exist but are not yet invoked by the video
factory; audio-first scene timing, animated Roblox/2.5D scenes, Stickman-Studio/OpenMotion rendering,
and per-post 24-hour Meta insights are not implemented. Those integrations need further work before
claiming the full visual/audio/reach specification is satisfied. Postiz, Hermes, OmniRoute, and
related checkouts are supporting references; they are not orchestrated in the runtime path.

The Telegram workflow uses Edge TTS, then Hugging Face inference, then Kokoro-ONNX as speech
fallbacks; Kokoro weights download only when both network TTS paths fail. It sends allow-listed
voice notes and does not place or join calls. PyTgCalls/Pipecat are installed but not part of that
runtime path. Private-memory sync initializes missing files, records generated topics and the
next-topic queue, and stores the latest reach report. It does not infer personal facts or
automatically train a model from engagement.

Vedika is an original AI persona: warm, responsible, and lightly playful. The voice workflow is
transparent, allow-listed, and does not pretend to be a real employee or use the corporate-cover
script from the source brief. It does not place or join calls. The persona guide is in
[`vedika/SOUL.md`](./vedika/SOUL.md).

## Local checks

```bash
bash scripts/secret_scan.sh
python -m compileall -q src vedika
```

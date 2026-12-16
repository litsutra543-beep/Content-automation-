# Indus Autopilot Engine

GitHub Actions-based content planning, simple vertical-video generation, opt-in
YouTube/Meta publishing, reach snapshots, and an allow-listed Telegram voice report.
The repository contains no credentials. Runtime credentials must be added as GitHub
Actions encrypted secrets; never add a `.env` file or credential JSON to Git.

## What runs

- `autopilot-content.yml` runs daily at 08:00 IST and can be dispatched with an optional
  YouTube/Main topic. It creates separate metadata/videos for Main, Second Niche, and Product
  Store. If Hugging Face keys are set, each tries image inference and falls back to the local
  card design. A downloadable starter kit is generated for the Product Store topic.
- `autopilot-publish.yml` runs daily at 10:00 IST. It generates that day's content, optionally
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
guarantee. The blueprint's 12 entries are tool groups, not 12 Git clones. Setup shallow-clones
eight Git repositories and installs the other listed integrations from PyPI, as specified in
the blueprint's install column.

## Setup

1. In **Settings → Secrets and variables → Actions → Secrets**, add the secrets below.
   Values belong only in the GitHub secret store, not in this repository.
2. Set `PUBLISH_ENABLED` to `true` only after testing with YouTube `unlisted` visibility and
   verifying Meta account permissions. For Instagram, configure the rclone Actions secret and
   variables described below; the publish workflow uploads the three generated MP4s and derives
   their public URLs. `RCLONE_PUBLIC_BASE_URL` must expose the same remote folder represented by
   `RCLONE_REMOTE_PATH`.
3. Optional private memory synchronization: add `GH_PAT_1` with access to
   `mrexplain54-sys/Build-your-own-x`, then set the Actions variable `MEMORY_SYNC_ENABLED=true`.
   The token must have only the minimum private-repository permissions needed to read/push the
   memory files. Missing `skill.md`, `vedikapersona.md`, and `vedikamemory.md` are initialized
   without overwriting existing files.
4. To install locally on Ubuntu 24.04, run `bash scripts/setup_tools.sh`. In Actions, this clones
   the eight Git repositories in shallow mode, installs `requirements.txt` in an ignored virtual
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
| `IG2_TOPIC` | Optional Second Niche topic; defaults to an educational-story topic |
| `IG_PRODUCT_TOPIC` | Optional Product Store topic; defaults to digital products for creators |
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

The publisher supports one YouTube channel, one Facebook Page, and three Instagram professional
accounts. YouTube and Facebook use the Main video; each Instagram account gets the video generated
for its own topic. Publishing is direct through YouTube Data API v3 and Meta Graph API; Postiz is
cloned as a reference, not started as a hosted service. Instagram publishing uses Meta's Reels
container API and the rclone upload step. Reach metrics are best-effort: API permissions and metric
names vary by account/app/API version, so inspect the uploaded reach artifact and API permissions.

The included video factory generates original static-caption explainers with topic-specific
metadata and optional generated backgrounds. It does not invoke NeonClipping, OpenMotion, or
Stickman Studio's separate app engine; those repos are cloned as references because their current
interfaces and runtime needs are not a portable, dependency-free library API. OmniRoute is also
not launched; the Python router handles key rotation directly. `crawl4ai` is installed, but
current competitor-page fetching uses plain HTTP and does not launch a browser.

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

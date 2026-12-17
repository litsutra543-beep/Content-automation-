# Indus Autopilot Engine

GitHub Actions automation for short-form English video generation, YouTube/Meta publishing,
reach tracking, private memory synchronization, and allow-listed Vedika Telegram reports.
Never commit API keys, OAuth JSON, tokens, or local environment files.

## Scheduled runs

| Workflow | Schedule (IST) | Work |
|---|---:|---|
| `autopilot-morning.yml` | 07:00 | Generate one video per platform, publish, and update private memory |
| `autopilot-evening.yml` | 17:00 | Generate/publish one video per platform, fetch recent reach, and update memory |
| `vedika-report.yml` | 20:00 | Send an allow-listed Hinglish AI voice update and append a run note |

Each workflow also supports **Actions → Run workflow**. The first two workflows publish on
every scheduled or manual run once their credentials are valid. YouTube defaults to public
visibility; set `YT_PRIVACY_STATUS` in the publisher step only if a different mode is desired.

GitHub-hosted runners and external APIs have quotas, rate limits, and terms; free/unlimited
execution cannot be guaranteed.

## Actions secrets

Set these under **Settings → Secrets and variables → Actions → Secrets**. For LLM generation,
configure at least one provider key pool (Groq, Gemini, FreeLLM, or GitHub Models):

```text
GROQ_API_KEY_1
GROQ_API_KEY_2
GROQ_API_KEY_3
GEMINI_API_KEY_1
GEMINI_API_KEY_2
GEMINI_API_KEY_3
FREELLM_API_KEY
GH_PAT_1
GH_PAT_2
HF_TOKEN_1
TELEGRAM_BOT_TOKEN
TELEGRAM_ALLOWED_USERS
YT_CLIENT_SECRET_JSON
YT_TOKEN_JSON
META_ACCESS_TOKEN
FB_PAGE_ID
IG_PAGE_1_ID
RCLONE_CONFIG_DATA
RCLONE_REMOTE_PATH
RCLONE_PUBLIC_BASE_URL
```

`GH_PAT_1` needs permission to create a private repository and read/write it. The first workflow
run creates `indus-memory-vault` if it is missing, initializes only missing Markdown files, and
pulls/pushes memory. `GH_PAT_2`, `HF_TOKEN_1`, and additional provider keys are optional fallbacks.
Telegram values are only needed for `vedika-report.yml`.

The Rclone values are required for Instagram publishing. `RCLONE_REMOTE_PATH` and
`RCLONE_PUBLIC_BASE_URL` are configuration values, not sensitive credentials, but can be stored
as Actions secrets to keep all workflow inputs together. A public R2 bucket/domain must already
be enabled, and `RCLONE_CONFIG_DATA` must contain Rclone's S3-compatible access key/secret.
`CF_API_TOKEN` alone is not an Rclone S3 credential. This one-time provider setup cannot be
inferred from the other secrets.

`CF_ACCOUNT_ID`, `CF_API_TOKEN`, `CF_D1_DATABASE_ID`, `SUPABASE_URL`, and `SUPABASE_KEY` are
accepted in the workflow environment but not currently used by this implementation.

Optional topic variables:

```text
YT_MORNING_TOPIC
IG_MORNING_TOPIC
FB_MORNING_TOPIC
YT_EVENING_TOPIC
IG_EVENING_TOPIC
FB_EVENING_TOPIC
COMPETITOR_URL
```

## Runtime design and current boundaries

- `scripts/setup_tools.sh` installs `uv`, Ubuntu media tools, Python dependencies, and shallow
  checkouts of helper/reference repositories. It excludes NeonClipping and browser-use.
- `scripts/secret_scan.sh` scans tracked and untracked non-ignored files before each workflow.
- `scripts/sync_memory.sh` creates/pulls the private vault, preserves existing Markdown content,
  and commits updated memory at workflow exit.
- `src/llm_router.py` rotates configured Groq, Gemini, FreeLLM, GitHub Models, and Hugging Face
  credentials without logging values.
- `src/seo_planner.py` uses Google Trends and saved reach metrics as planning context; public
  page extraction is plain HTTP and does not launch a browser.
- `src/video_factory.py` synthesizes narration per sentence, measures each audio segment, uses
  Blender-generated YouTube/Instagram scene images and a stick-figure Facebook scene, applies a
  slow pan/zoom, and overlays centered ASS captions before encoding 9:16 MP4.
- `src/publisher.py` uploads one video to each platform, records published IDs, and requests
  recent YouTube/Meta metrics. Actual publishing depends on channel ownership, OAuth scopes,
  Meta app review/permissions, API availability, and media hosting.
- `vedika/voice_call.py` sends an AI-labeled report only to numeric allow-listed Telegram users.
  It does not place calls or use corporate impersonation. Time is based on Asia/Kolkata; weather
  is not asserted unless separately verified.

The supporting Hermes, OmniRoute, Stickman-Studio, OpenMotion, Polotno, FFmpeg-skill, and Postiz
repositories are cloned as supporting tools/reference checkouts; their independent apps are not
silently treated as stable libraries. The current Facebook visual is a generated stick-figure
scene, not a renderer driven by Stickman-Studio/OpenMotion.

## Local checks

```bash
bash scripts/secret_scan.sh
python -m compileall -q src vedika scripts tests
python -m unittest discover -s tests -q
```

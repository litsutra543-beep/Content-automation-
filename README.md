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
```

`GH_PAT_1` needs repository contents write access for this public repository's temporary Release
assets, plus the existing permissions needed to create/read/write the private
`indus-memory-vault`. Instagram videos are publicly fetchable from a temporary Release asset while
Meta processes and publishes the Reel; the Release and tag are deleted immediately afterward.
This uses GitHub storage and API quotas and is not a guaranteed or unlimited hosting service.
`GH_PAT_2`, `HF_TOKEN_1`, and additional provider keys are optional fallbacks. Telegram values are
only needed for `vedika-report.yml`.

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

- `scripts/setup_tools.sh` installs `uv`, FFmpeg, Python dependencies, Hermes, the supplied
  Ricks Clips style kit, and the Ricks Clips checker. The two supplied ZIPs are stored in
  `vendor/ricksclips/` so GitHub Actions can install the same tools on every clean runner.
- `scripts/secret_scan.sh` scans tracked and untracked non-ignored files before each workflow.
- `scripts/sync_memory.sh` creates/pulls the private vault, preserves existing Markdown content,
  and commits updated memory at workflow exit.
- `src/seo_planner.py` creates the English narration plan using configured LLM credentials and
  saved topic memory.
- `scripts/render_ricks_clip.sh` uses the style kit's Three.js renderer and Edge TTS to create a
  vertical video, then runs the supplied checker and saves its report next to the video.
- The same checked video and plan are copied to the Instagram and Facebook publishing paths.
- `src/publisher.py` uploads one video to each platform, records published IDs, and requests
  recent YouTube/Meta metrics. Actual publishing depends on channel ownership, OAuth scopes,
  Meta app review/permissions, API availability, and media hosting.
- `vedika/voice_call.py` sends an AI-labeled report only to numeric allow-listed Telegram users.
  It does not place calls or use corporate impersonation. Time is based on Asia/Kolkata; weather
  is not asserted unless separately verified.

Hermes is retained under the ignored `tools/` directory as requested. The previous renderer
checkouts are no longer installed or needed by the Ricks Clips workflows.

## Local checks

```bash
bash scripts/secret_scan.sh
PYTHON=tools/.venv/bin/python
"$PYTHON" -m compileall -q src vedika scripts tests
"$PYTHON" -m unittest discover -s tests -q
```

The Ricks renderer setup installs FFmpeg/ffprobe, the supplied tool ZIPs, Node.js 22+, and
Playwright Chromium. Actions saves both the generated videos and checker reports as artifacts.

## Ricks Clips workflow

The morning and evening Actions workflows render the YouTube narration with the supplied Ricks
Clips style kit, run the supplied checker, and upload the MP4 and QA report as run artifacts.
The workflow requires the existing LLM and publishing secrets listed above; ZIP contents and
third-party credentials are never read from repository secrets.

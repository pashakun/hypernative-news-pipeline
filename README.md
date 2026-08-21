# Hypernative News-to-Social Pipeline

A three-pass AI pipeline that turns a daily RSS crawl into reviewed, ready-to-post social copy — routed by topic, scored for relevance, and written in six distinct executive voices.

Built for a Web3 security company's content team. Runs once a day. Costs about $0.25.

---

## What it does

**Fetches** articles from 30+ configured RSS sources across crypto news, institutional finance, and regulatory publications — including paywalled outlets like Bloomberg, WSJ, the Financial Times, the Economist, and the New York Times, where it works from headlines and previews.

**Classifies** each article with Claude: relevance score 1-5, narrative mapping (risk infrastructure, programmable compliance, continuous assurance, etc.), stakeholder assignment, and a verification flag. Articles from unverified or social sources are flagged and handled separately.

**Generates copy** for articles scoring 4-5: LinkedIn and X posts in six distinct voices — company, CEO, CRO, VP Americas, VP EMEA, VP APAC — each with a corpus-derived voice profile, generation rules, and few-shot exemplars drawn from real call transcripts.

**Runs guardrails** on every post before it leaves the system: competitor mentions, unverified claims, speculation, fearmongering, self-promotion overreach, regulatory claims, AI writing patterns.

**Delivers** a structured Slack digest. Each article gets a parent message (score, narrative, suggested owner, why it matters) with copy as threaded replies, one per voice and platform, each marked pass or fail with suggested revisions where needed.

**Approval loop**: react ✅ to any copy block in Slack and it's automatically appended to the right tab in a shared Google Doc, headed with the article title, source, and date.

---

## Architecture

```
main.py           Entry point and env validation
pipeline.py       Orchestration: fetch → classify → generate → guardrail
prompts.py        All prompt templates: classifier, copy writer, guardrail checker
sources.py        RSS feed config, priority entities, competitor list
slack_digest.py   Slack message formatting and delivery
listener.py       FastAPI webhook: Slack reaction events → Google Docs
google_docs.py    Append approved copy to the correct tab
```

Three Claude calls per qualifying article. One webhook server for the approval loop. No database — state lives in a `.last_run` timestamp file and the Google Doc.

---

## How it works

1. Fetches articles from configured RSS feeds once daily
2. Deduplicates by URL
3. Pass 1: Relevance classifier scores each article 1-5 and maps to a narrative
4. Pass 2: Copy generation fires for articles scoring 4-5, producing LinkedIn and X posts for six voices
5. Pass 3: Guardrail check reviews every generated post before it hits the review queue
6. Slack digest delivers all qualifying articles (score 4+) with copy and guardrail results as threaded replies

---

## Setup

### 1. Clone and install

```bash
git clone <your-repo>
cd hypernative-pipeline
pip install -r requirements.txt
```

### 2. Configure environment variables

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

Required variables:

| Variable | Description |
|---|---|
| `ANTHROPIC_API_KEY` | Your Anthropic API key |
| `SLACK_BOT_TOKEN` | Slack bot token (starts with `xoxb-`) |
| `SLACK_CHANNEL` | Slack channel ID (not name — the `C01234ABCDE` format) |

### 3. Set up Slack bot

In your Slack workspace:
1. Go to api.slack.com/apps and create a new app
2. Under OAuth & Permissions, add these bot token scopes: `chat:write`, `chat:write.public`
3. Install the app to your workspace
4. Copy the Bot User OAuth Token into `SLACK_BOT_TOKEN`
5. Invite the bot to your digest channel: `/invite @your-bot-name`
6. Get the channel ID: right-click the channel name > View channel details > copy the ID at the bottom

### 4. Run manually

```bash
python main.py
```

---

## Deployment on Railway

1. Push this folder to a GitHub repo
2. Create a new Railway project from that repo
3. Add environment variables in the Railway dashboard (Settings > Variables)
4. Add a cron job: Settings > Cron Schedule > `0 7 * * *` (runs at 7 AM UTC daily)
5. Deploy

Railway free tier covers this workload comfortably. Upgrade only if you add more sources.

## Deployment on Render

1. Push to GitHub
2. Create a new Render Background Worker from the repo
3. Set build command: `pip install -r requirements.txt`
4. Set start command: `python main.py`
5. Add environment variables in the Render dashboard
6. Set schedule: `0 7 * * *`

---

## Configuration

### Adding or removing sources

Edit `sources.py`. Each source entry has these fields:

```python
{
    "name": "Display name",
    "url": "https://example.com/rss",
    "bucket": "security" | "institutional" | "defi" | "infrastructure",
    "unverified": False,       # True forces verified: false in classifier output
    "priority_entity": False,  # True triggers score escalation to minimum 4
    "paywall": False,          # True generates copy from headline/preview only
}
```

### Adjusting relevance threshold

In `pipeline.py`, change `score < 4` to raise or lower the bar for digest inclusion.

### Adjusting copy generation threshold

Copy generation fires when `generate_copy` is True in the classifier output. The classifier sets this when score is 4 or 5 and verified is True. To change the threshold, update the classifier prompt in `prompts.py`.

### Tuning voice profiles

Edit the voice profile section in `COPY_SYSTEM` inside `prompts.py`. Changes take effect on the next run.

---

## File structure

```
hypernative-pipeline/
├── main.py                        # Entry point
├── pipeline.py                    # Core orchestration: fetch, classify, generate, guardrail
├── prompts.py                     # All three prompt templates (classifier, copy, guardrail)
├── sources.py                     # RSS feed configuration and entity lists
├── slack_digest.py                # Slack formatting and delivery
├── listener.py                    # FastAPI webhook for Slack reaction approval loop
├── google_docs.py                 # Append approved copy to Google Doc tabs
├── archetypes.md                  # Writing-style archetypes for hook variants
├── voice_profile_gal_sagie.md     # Voice spec source: Gal Sagie
├── voice_profile_uli_dellorto.md  # Voice spec source: Uli Dell'Orto
├── voice_profile_alex_rabke.md    # Voice spec source: Alex Rabke
├── voice_profile_adi_zepkowitz.md # Voice spec source: Adi Zepkowitz
├── voice_profile_shawn_lim.md     # Voice spec source: Shawn Lim
├── requirements.txt
├── .env.example
└── README.md
```

---

## Token cost estimate

At steady state (25-30 articles/day, 5-8 generating copy):

| Pass | Estimated tokens/day |
|---|---|
| Pass 1 (classifier, all articles) | ~15,000 |
| Pass 2 (copy generation, 5-8 articles) | ~30,000 |
| Pass 3 (guardrail, 40-64 posts) | ~20,000 |
| **Total** | **~65,000** |

At Claude Sonnet pricing this is approximately $0.20-0.30/day or $6-9/month.

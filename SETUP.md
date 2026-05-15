# Reaction Listener — Setup Guide

This guide covers everything needed to get the Slack reaction listener and
Google Docs integration running on Railway.

---

## 1. Create a Google Cloud project and service account

1. Go to [console.cloud.google.com](https://console.cloud.google.com) and create
   a new project (e.g. `hypernative-pipeline`).
2. In the left sidebar go to **APIs & Services → Library**.
3. Search for **Google Docs API** and click **Enable**.
4. Go to **APIs & Services → Credentials**.
5. Click **Create Credentials → Service account**.
6. Give it a name (e.g. `hypernative-docs-writer`) and click **Done**.
7. Click the service account you just created, then go to the **Keys** tab.
8. Click **Add Key → Create new key → JSON**. A `.json` file will download.

---

## 2. Share the Google Doc with the service account

1. Open the `.json` key file you downloaded. Find the `client_email` field —
   it looks like `hypernative-docs-writer@your-project.iam.gserviceaccount.com`.
2. Open your Google Doc.
3. Click **Share** and paste that email address. Give it **Editor** access.
4. Click **Send** (it's a service account so it won't receive an email).

---

## 3. Create the tabs in the Google Doc

The listener expects six tabs with these exact names (case-sensitive):

```
Company   Gal   Uli   Alex   Adi   Shawn
```

To create tabs: click the **+** icon at the bottom-left of the Google Doc
(next to "Page 1 of …"). Rename each tab by double-clicking its title.

---

## 4. Find the Google Doc ID

The Doc ID is the long string in the URL between `/d/` and `/edit`:

```
https://docs.google.com/document/d/THIS_IS_THE_DOC_ID/edit
```

Copy it — you'll need it in step 6.

---

## 5. Find the tab IDs (for reference only)

The code resolves tab IDs automatically by tab name at runtime. You do not
need to look these up. If you ever rename a tab, update the names in
`google_docs.py` → `EXPECTED_TABS` and the `VOICE_TO_TAB` mapping in
`listener.py`.

---

## 6. Add environment variables

Add these to your `.env` file (for local testing) and to your Railway
service's variable panel (for production):

```
# Existing variables
ANTHROPIC_API_KEY=...
SLACK_BOT_TOKEN=xoxb-...
SLACK_CHANNEL=C...

# New variables
SLACK_SIGNING_SECRET=...          # From your Slack app → Basic Information → Signing Secret
GOOGLE_SERVICE_ACCOUNT_JSON=...   # The full contents of the .json key file, on a single line
GOOGLE_DOC_ID=...                 # The Doc ID from step 4
```

### How to format GOOGLE_SERVICE_ACCOUNT_JSON as a single line

In your terminal, run:

```bash
cat /path/to/your-service-account-key.json | tr -d '\n'
```

Paste the output as the value. In Railway's variable editor you can paste
multi-line JSON directly — Railway handles the encoding automatically.

---

## 7. Get your Slack signing secret

1. Go to [api.slack.com/apps](https://api.slack.com/apps) and open your app.
2. Click **Basic Information** in the left sidebar.
3. Under **App Credentials**, copy the **Signing Secret**.
4. Add it as `SLACK_SIGNING_SECRET` in your environment.

---

## 8. Update the Slack app manifest

After deploying to Railway (step 9), you'll have a public URL for the web
service. Update `hypernative_slack_manifest.yaml`:

```yaml
event_subscriptions:
  request_url: https://<your-railway-app>.up.railway.app/slack/events
```

Then in your Slack app settings:
1. Go to **Event Subscriptions** and toggle it **On**.
2. Paste the Railway URL into **Request URL**. Slack will send a challenge
   request — the listener handles it automatically, and Slack will show ✅ Verified.
3. Under **Subscribe to bot events**, add `reaction_added`.
4. Click **Save Changes**.
5. Go to **OAuth & Permissions**, add the `reactions:read` scope, and
   reinstall the app to your workspace.

Alternatively, import the updated manifest directly:
**Your App → App Manifest → paste the YAML → Save Changes → Reinstall App**.

---

## 9. Deploy to Railway

Railway runs the `web` and `cron` processes from the `Procfile`.

### Web service (listener)

1. In Railway, create a new **service** pointing at your repo.
2. Set the **Start Command** to:
   ```
   uvicorn listener:app --host 0.0.0.0 --port $PORT
   ```
   Or leave it blank — Railway reads the `web` entry from the `Procfile`.
3. Set the root directory to `hypernative-pipeline/` if Railway asks.
4. Add all environment variables from step 6.
5. Deploy. Copy the generated `.up.railway.app` URL.

### Cron service (pipeline)

Railway supports cron jobs natively:

1. In your Railway project, click **New → Cron Job**.
2. Set the **Schedule** (e.g. `0 8 * * *` for 8 AM UTC daily).
3. Set the **Command** to `python3 main.py`.
4. Point it at the same repo / same environment variables.

> The `cron:` entry in the `Procfile` is a fallback for platforms that run
> named worker processes (e.g. Heroku). On Railway, the native Cron Job
> service is preferred.

---

## 10. Test the full flow

1. Run the pipeline (`python3 main.py`) to generate a Slack digest.
2. Find a copy block in the Slack thread (it will have a `✅` or `🚩` header
   and copy between triple backticks).
3. React to that message with ✅.
4. Within a few seconds the bot should reply in the thread:
   `✅ Added to Gal tab in the Google Doc.`
5. Open the Google Doc and verify the entry appeared in the correct tab.

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Slack shows "Your URL didn't respond with the correct challenge" | Listener isn't running or the URL is wrong |
| Bot replies with `⚠️ Could not write to Google Doc` | Check Railway logs; usually a missing env var or wrong tab name |
| Bot doesn't reply at all | Check `reactions:read` scope is added and app is reinstalled |
| `Tab 'X' not found` error in logs | Tab name in the Doc doesn't exactly match the expected names |
| `GOOGLE_SERVICE_ACCOUNT_JSON` parse error | JSON wasn't pasted as a single line, or has extra whitespace |

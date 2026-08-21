"""
Slack event listener for the Hypernative news pipeline.

Exposes a single POST /slack/events endpoint that:
  - Handles Slack's URL verification challenge on first setup
  - Listens for reaction_added events
  - Ignores everything except ✅ (white_check_mark) reactions
  - Parses the reacted-to message to identify the voice and extract the copy
  - Fetches the parent message to extract article title, source, and date
  - Appends the copy (with H3 heading) to the correct Google Doc tab
  - Posts a confirmation (or error) reply in the same Slack thread

Slack requires a response within 3 seconds. All processing runs in a
FastAPI BackgroundTask so the HTTP 200 is returned immediately.
"""

import json
import logging
import os
import re

from fastapi import BackgroundTasks, FastAPI, Request, Response
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from slack_sdk.signature import SignatureVerifier

from google_docs import append_copy

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI()

# Maps the voice label that appears in the Slack message header to the
# corresponding Google Doc tab name. Keys are lowercased for case-insensitive
# matching.
VOICE_TO_TAB: dict[str, str] = {
    "@hypernative": "Company",
    "gal sagie": "Gal",
    "uli": "Uli",
    "alex": "Alex",
    "adi": "Adi",
    "shawn": "Shawn",
}


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------

def _extract_voice(text: str) -> str | None:
    """
    Identify the Google Doc tab name from the Slack message header line.

    Expected header format (from slack_digest.py):
        *Gal Sagie — LinkedIn* ✅
        *@Hypernative — X (Twitter)* 🚩

    Returns the tab name (e.g. "Gal") or None if the header is not recognised.
    """
    # Capture everything between the leading * and the em-dash separator
    match = re.match(r"^\*(.+?)\s+—", text.strip())
    if not match:
        return None

    label = match.group(1).strip().lower()
    return VOICE_TO_TAB.get(label)


def _extract_copy(text: str) -> str | None:
    """
    Extract the post copy from between the first pair of triple backticks.

    Slack message body structure:
        *VoiceName — Platform* ✅

        ```<copy text here>```

        *Guardrail failures:* ...
    """
    match = re.search(r"```(.+?)```", text, re.DOTALL)
    if not match:
        return None
    return match.group(1).strip()


def _fetch_article_metadata(
    slack_client: WebClient, channel: str, thread_ts: str
) -> tuple[str | None, str | None, str | None, str | None]:
    """
    Fetch the parent message of a thread and extract article metadata.

    The parent message structure (set by slack_digest.py) is:
        text  = article title (plaintext fallback)
        blocks[0].text.text = "{icon} *<url|title>*\n_{source}_ — {date}"

    Returns (title, source, pub_date, url) where pub_date is 'YYYY-MM-DD',
    or (None, None, None, None) if the parent cannot be fetched or parsed.
    """
    try:
        resp = slack_client.conversations_history(
            channel=channel,
            latest=thread_ts,
            limit=1,
            inclusive=True,
        )
        messages = resp.get("messages", [])
        if not messages:
            return None, None, None, None
        parent = messages[0]
    except SlackApiError as exc:
        logger.warning("Could not fetch parent message for article metadata: %s", exc)
        return None, None, None, None

    title: str | None = parent.get("text") or None

    source: str | None = None
    pub_date: str | None = None
    url: str | None = None
    blocks = parent.get("blocks", [])
    if blocks:
        block_text = blocks[0].get("text", {}).get("text", "")
        url_match = re.search(r"<(https?://[^|>]+)\|", block_text)
        source_match = re.search(r"_([^_]+)_\s+—", block_text)
        date_match = re.search(r"—\s+(\d{4}-\d{2}-\d{2})", block_text)
        if url_match:
            url = url_match.group(1)
        if source_match:
            source = source_match.group(1).strip()
        if date_match:
            pub_date = date_match.group(1)

    return title, source, pub_date, url


# ---------------------------------------------------------------------------
# Signature verification
# ---------------------------------------------------------------------------

def _is_valid_slack_request(request: Request, body: bytes) -> bool:
    """
    Verify that the request genuinely came from Slack using the signing secret.
    Rejects replayed requests and tampered payloads.
    """
    signing_secret = os.environ.get("SLACK_SIGNING_SECRET", "")
    verifier = SignatureVerifier(signing_secret)
    timestamp = request.headers.get("X-Slack-Request-Timestamp", "")
    signature = request.headers.get("X-Slack-Signature", "")
    return verifier.is_valid(body, timestamp, signature)


# ---------------------------------------------------------------------------
# Background processing
# ---------------------------------------------------------------------------

def _process_reaction(channel: str, ts: str) -> None:
    """
    Fetch the reacted-to message, parse it, write to Google Docs, and
    post a confirmation reply. Runs in a background task.

    Args:
        channel: Slack channel ID where the reaction occurred.
        ts:      Timestamp of the message that was reacted to.
    """
    slack_client = WebClient(token=os.environ["SLACK_BOT_TOKEN"])

    # --- Fetch the reacted-to message (the thread reply with copy) ---
    try:
        response = slack_client.reactions_get(
            channel=channel,
            timestamp=ts,
            full=True,
        )
        message = response["message"]
        text: str = message.get("text", "")
        # thread_ts is the parent message timestamp; falls back to ts if this
        # is itself a top-level message.
        thread_ts: str = message.get("thread_ts", ts)
    except SlackApiError as exc:
        logger.error(
            "Slack API error fetching message %s/%s: %s", channel, ts, exc
        )
        return

    # --- Parse voice and copy from the thread reply ---
    tab_name = _extract_voice(text)
    copy_text = _extract_copy(text)

    if not tab_name or not copy_text:
        # Message doesn't look like a copy block — silently ignore.
        logger.debug(
            "Reaction on non-copy message ignored (channel=%s ts=%s).",
            channel, ts,
        )
        return

    # --- Fetch article metadata from the parent message ---
    title = source = pub_date = url = None
    if thread_ts != ts:
        title, source, pub_date, url = _fetch_article_metadata(
            slack_client, channel, thread_ts
        )

    # --- Write to Google Docs ---
    try:
        append_copy(
            tab_name,
            copy_text,
            title=title,
            source=source,
            pub_date=pub_date,
            url=url,
        )
        reply = f"✅ Added to *{tab_name}* tab in the Google Doc."
    except Exception as exc:
        logger.error("Google Docs append failed for tab '%s': %s", tab_name, exc)
        reply = "⚠️ Could not write to Google Doc. Check server logs."

    # --- Post confirmation in the same thread ---
    try:
        slack_client.chat_postMessage(
            channel=channel,
            thread_ts=thread_ts,
            text=reply,
        )
    except SlackApiError as exc:
        logger.error("Failed to post Slack confirmation reply: %s", exc)


# ---------------------------------------------------------------------------
# FastAPI endpoint
# ---------------------------------------------------------------------------

@app.post("/slack/events")
async def slack_events(
    request: Request,
    background_tasks: BackgroundTasks,
) -> Response:
    """
    Receive all Slack event callbacks.

    Handles:
      - url_verification: Slack's one-time handshake when the Request URL is saved.
      - reaction_added:   Triggered when any user reacts to any message.

    All business logic runs in background_tasks so the 200 is returned within
    Slack's 3-second acknowledgement window.
    """
    body_bytes = await request.body()

    # Reject requests that didn't come from Slack
    if not _is_valid_slack_request(request, body_bytes):
        logger.warning("Rejected request with invalid Slack signature.")
        return Response(content="Forbidden", status_code=403)

    try:
        payload = json.loads(body_bytes)
    except json.JSONDecodeError:
        return Response(content="Bad request", status_code=400)

    # --- URL verification handshake ---
    if payload.get("type") == "url_verification":
        logger.info("Slack URL verification challenge received.")
        return Response(
            content=payload["challenge"],
            media_type="text/plain",
            status_code=200,
        )

    # --- Event dispatch ---
    event = payload.get("event", {})

    if (
        event.get("type") == "reaction_added"
        and event.get("reaction") == "white_check_mark"   # ✅ only
        and event.get("item", {}).get("type") == "message"
    ):
        item = event["item"]
        background_tasks.add_task(
            _process_reaction,
            channel=item["channel"],
            ts=item["ts"],
        )

    # Acknowledge immediately — Slack requires a response within 3 seconds
    return Response(content="ok", status_code=200)

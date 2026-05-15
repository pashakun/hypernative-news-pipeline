"""
Slack event listener for the Hypernative news pipeline.

Exposes a single POST /slack/events endpoint that:
  - Handles Slack's URL verification challenge on first setup
  - Listens for reaction_added events
  - Ignores everything except ✅ (white_check_mark) reactions
  - Parses the reacted-to message to identify the voice and extract the copy
  - Appends the copy to the correct Google Doc tab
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

    # --- Fetch the message content ---
    try:
        # reactions.get returns the full message object for the given ts,
        # including text and thread_ts (if it's a thread reply).
        response = slack_client.reactions_get(
            channel=channel,
            timestamp=ts,
            full=True,
        )
        message = response["message"]
        text: str = message.get("text", "")
        # If the message is a thread reply, thread_ts is the parent timestamp.
        # Fall back to ts so chat_postMessage still creates/continues a thread.
        thread_ts: str = message.get("thread_ts", ts)
    except SlackApiError as exc:
        logger.error(
            "Slack API error fetching message %s/%s: %s", channel, ts, exc
        )
        return

    # --- Parse the message ---
    tab_name = _extract_voice(text)
    copy_text = _extract_copy(text)

    if not tab_name or not copy_text:
        # Message doesn't look like a copy block — silently ignore.
        logger.debug(
            "Reaction on non-copy message ignored (channel=%s ts=%s).",
            channel, ts,
        )
        return

    # --- Write to Google Docs ---
    try:
        append_copy(tab_name, copy_text)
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

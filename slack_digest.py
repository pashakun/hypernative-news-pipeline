"""
Slack digest formatter for the Hypernative news pipeline.

Sends a structured daily digest to a configured Slack channel.
Each qualifying article gets its own message thread:
  - Parent message: article summary, score, narrative, angle
  - Thread replies: one per voice, with copy and guardrail status

Unverified articles are included in the digest but flagged clearly.
"""

import logging
import os
import time
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from slack_sdk.http_retry.builtin_handlers import RateLimitErrorRetryHandler

logger = logging.getLogger(__name__)

SCORE_EMOJI = {1: "⬜", 2: "🟨", 3: "🟧", 4: "🟩", 5: "🟩"}
BUCKET_EMOJI = {
    "security": "🔴",
    "institutional": "🔵",
    "defi": "🟣",
    "infrastructure": "⚙️",
}
VOICE_LABELS = {
    "company": "@Hypernative",
    "gal": "Gal Sagie",
    "uli": "Uli",
    "alex": "Alex",
    "adi": "Adi",
    "shawn": "Shawn",
}


def _score_bar(score: int) -> str:
    filled = "█" * score
    empty = "░" * (5 - score)
    return f"`{filled}{empty}` {score}/5"


def _format_header_block(run_timestamp: str, total: int) -> list:
    """Format the digest header message."""
    date_str = run_timestamp[:10]
    return [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"Hypernative News Digest — {date_str}",
                "emoji": True,
            },
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*{total} articles* scored 4 or above today. Review, edit, and approve before posting.",
            },
        },
        {"type": "divider"},
    ]


def _format_article_block(result: dict) -> list:
    """Format the parent message block for a single article."""
    article = result["article"]
    classification = result["classification"]

    score = classification.get("score", 0)
    narrative = classification.get("narrative", "none")
    angle = classification.get("angle", "none")
    owner = classification.get("stakeholder_owner", "none")
    verified = classification.get("verified", True)
    bucket = article.get("bucket", "")
    paywall = article.get("paywall", False)

    bucket_icon = BUCKET_EMOJI.get(bucket, "📰")
    unverified_flag = " ⚠️ *UNVERIFIED*" if not verified else ""
    paywall_flag = " 🔒 *PAYWALL — classify only*" if paywall else ""

    blocks = [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f"{bucket_icon} *<{article['url']}|{article['title']}>*{unverified_flag}{paywall_flag}\n"
                    f"_{article['source']}_ — {article.get('published', '')[:16]}"
                ),
            },
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Score*\n{_score_bar(score)}"},
                {"type": "mrkdwn", "text": f"*Narrative*\n{narrative}"},
                {"type": "mrkdwn", "text": f"*Suggested owner*\n{owner}"},
                {"type": "mrkdwn", "text": f"*Bucket*\n{bucket}"},
            ],
        },
    ]

    summary = article.get("summary", "").strip()
    if summary:
        snippet = summary[:300] + "…" if len(summary) > 300 else summary
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Summary*\n{snippet}",
                },
            }
        )

    if angle and angle != "none":
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Why it matters for Hypernative*\n{angle}",
                },
            }
        )

    if not verified:
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "⚠️ This article is from an unverified source. No copy has been generated. Review manually before any action.",
                },
            }
        )

    if paywall:
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "🔒 Paywalled source. Copy generated from headline and preview only. Read the full article before approving.",
                },
            }
        )

    blocks.append({"type": "divider"})
    return blocks


def _format_copy_thread(result: dict) -> list[str]:
    """
    Format thread replies for a single article.
    Returns a list of strings, one per voice/platform combo.
    """
    guardrails = result.get("guardrails") or {}
    messages = []

    voice_order = ["company", "gal", "uli", "alex", "adi", "shawn"]
    platform_map = {
        "company": ["linkedin", "x"],
        "gal": ["linkedin", "x"],
        "uli": ["linkedin"],
        "alex": ["linkedin"],
        "adi": ["linkedin"],
        "shawn": ["linkedin"],
    }

    for voice in voice_order:
        voice_results = guardrails.get(voice, {})
        platforms = platform_map.get(voice, [])
        label = VOICE_LABELS.get(voice, voice)

        for platform in platforms:
            post_data = voice_results.get(platform, {})
            if not post_data:
                continue

            copy_text = post_data.get("copy", "")
            passed = post_data.get("pass", False)
            failed_rules = post_data.get("failed_rules", [])
            reason = post_data.get("reason", "")
            revised = post_data.get("revised_copy")

            platform_label = "LinkedIn" if platform == "linkedin" else "X (Twitter)"
            status_icon = "✅" if passed else "🚩"

            msg = f"*{label} — {platform_label}* {status_icon}\n\n"
            msg += f"```{copy_text}```\n"

            if not passed:
                msg += f"\n*Guardrail failures:* {', '.join(failed_rules)}\n"
                msg += f"*Reason:* {reason}\n"
                if revised:
                    msg += f"\n*Suggested revision:*\n```{revised}```\n"

            messages.append(msg)

    return messages


def send_digest(results: list[dict], channel: str) -> None:
    """
    Send the full daily digest to Slack.
    Each qualifying article gets a parent message and a thread.
    """
    token = os.environ.get("SLACK_BOT_TOKEN")
    if not token:
        raise ValueError("SLACK_BOT_TOKEN environment variable is not set.")

    client = WebClient(token=token)
    client.retry_handlers.append(RateLimitErrorRetryHandler(max_retry_count=3))

    if not results:
        try:
            client.chat_postMessage(
                channel=channel,
                text="No articles scored 3 or above today. Pipeline ran successfully.",
            )
        except SlackApiError as e:
            logger.error("Slack error posting empty digest: %s", e.response["error"])
        return

    run_timestamp = results[0].get("timestamp", "")
    header_blocks = _format_header_block(run_timestamp, len(results))

    # Post header
    try:
        client.chat_postMessage(
            channel=channel,
            blocks=header_blocks,
            text=f"Hypernative News Digest — {len(results)} articles",
        )
        time.sleep(1)
    except SlackApiError as e:
        logger.error("Slack error posting header: %s", e.response["error"])
        return

    # Post each article as its own message with a thread
    for result in results:
        article_blocks = _format_article_block(result)

        try:
            parent = client.chat_postMessage(
                channel=channel,
                blocks=article_blocks,
                text=result["article"]["title"],
                unfurl_links=False,
            )
            parent_ts = parent["ts"]
            time.sleep(1)
        except SlackApiError as e:
            logger.error(
                "Slack error posting article '%s': %s",
                result["article"]["title"],
                e.response["error"],
            )
            continue

        # Post copy as thread replies if copy was generated
        if result.get("guardrails"):
            thread_messages = _format_copy_thread(result)
            for msg in thread_messages:
                try:
                    client.chat_postMessage(
                        channel=channel,
                        thread_ts=parent_ts,
                        text=msg,
                        mrkdwn=True,
                    )
                    time.sleep(1)
                except SlackApiError as e:
                    logger.error(
                        "Slack error posting thread reply: %s",
                        e.response["error"],
                    )

    logger.info("Digest sent to Slack channel %s.", channel)

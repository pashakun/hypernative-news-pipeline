"""
Core pipeline for the Hypernative news-to-social system.

Flow:
  1. Fetch articles from RSS feeds
  2. Deduplicate by URL
  3. Pass 1: Relevance classifier (fires on every article)
  4. Pass 2: Copy generation (fires when generate_copy is True)
  5. Pass 3: Guardrail check (fires on every generated post)
  6. Return structured results for Slack digest
"""

import json
import logging
import os
import re
import time
from calendar import timegm
from datetime import datetime, timedelta, timezone
from typing import Optional

import feedparser
import requests
from anthropic import Anthropic
from langdetect import detect, LangDetectException

from prompts import (
    CLASSIFIER_SYSTEM, CLASSIFIER_USER,
    COPY_SYSTEM, COPY_USER,
    GUARDRAIL_SYSTEM, GUARDRAIL_USER,
)
from sources import SOURCES, PRIORITY_ENTITIES, COMPETITORS

logger = logging.getLogger(__name__)

MODEL = "claude-sonnet-4-5"
MAX_ARTICLE_CHARS = 3000   # truncate body to keep tokens reasonable
MAX_ARTICLES_PER_FEED = 5  # cap per source per run
MAX_ARTICLE_AGE_HOURS = 72

LAST_RUN_FILE = os.path.join(os.path.dirname(__file__), ".last_run")


def _load_last_run() -> Optional[datetime]:
    """Return the timestamp of the previous run, or None if no record exists."""
    try:
        with open(LAST_RUN_FILE) as f:
            return datetime.fromisoformat(f.read().strip())
    except (FileNotFoundError, ValueError):
        return None


def _save_last_run(ts: datetime) -> None:
    with open(LAST_RUN_FILE, "w") as f:
        f.write(ts.isoformat())


# ---------------------------------------------------------------------------
# UTILITIES
# ---------------------------------------------------------------------------

def _parse_json_response(text: str) -> dict:
    """Strip markdown fences if present and parse JSON."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def _call_claude(system: str, user: str, retries: int = 2) -> str:
    """Call Claude and return the text content of the first message block."""
    client = Anthropic()
    for attempt in range(retries + 1):
        try:
            response = client.messages.create(
                model=MODEL,
                max_tokens=2048,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
            return response.content[0].text
        except Exception as exc:
            if attempt < retries:
                logger.warning("Claude call failed (attempt %d): %s", attempt + 1, exc)
                time.sleep(2 ** attempt)
            else:
                raise


def _truncate(text: str, max_chars: int = MAX_ARTICLE_CHARS) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "... [truncated]"


def _is_english(title: str, summary: str) -> bool:
    """Return True if the article appears to be written in English."""
    # Use title + opening summary for detection — more text = more reliable result
    sample = f"{title} {summary[:500]}"
    try:
        return detect(sample) == "en"
    except LangDetectException:
        # Too little text to detect — assume English to avoid dropping short articles
        return True


def _is_competitor_primary(title: str, summary: str) -> bool:
    """Heuristic: return True if a competitor is the primary subject."""
    combined = (title + " " + summary).lower()
    for comp in COMPETITORS:
        pattern = r"\b" + re.escape(comp) + r"\b"
        if re.search(pattern, combined):
            # Primary subject check: appears in title or first 200 chars of summary
            if re.search(pattern, title.lower()) or re.search(pattern, summary[:200].lower()):
                return True
    return False


# ---------------------------------------------------------------------------
# STEP 1: FETCH ARTICLES
# ---------------------------------------------------------------------------

def fetch_articles(not_before: datetime) -> list[dict]:
    """
    Pull articles from all configured RSS feeds published after `not_before`.
    Returns a list of article dicts with keys:
      title, url, source, bucket, summary, unverified, priority_entity
    """
    articles = []
    seen_urls = set()

    for source in SOURCES:
        try:
            feed = feedparser.parse(
                source["url"],
                request_headers={"User-Agent": "Hypernative-Pipeline/1.0"}
            )
            entries = feed.entries[:MAX_ARTICLES_PER_FEED]
            logger.info("Fetched %d entries from %s", len(entries), source["name"])

            for entry in entries:
                url = entry.get("link", "")
                if not url or url in seen_urls:
                    continue

                # Filter by publish date: skip articles older than not_before
                parsed_time = entry.get("published_parsed")
                if parsed_time:
                    pub_dt = datetime.fromtimestamp(timegm(parsed_time), tz=timezone.utc)
                    if pub_dt <= not_before:
                        continue
                else:
                    # No parseable date — skip to avoid processing stale content
                    logger.debug("Skipping entry with no parseable date: %s", entry.get("link", ""))
                    continue

                seen_urls.add(url)

                # Extract body text: prefer content, fall back to summary
                body = ""
                if hasattr(entry, "content") and entry.content:
                    body = entry.content[0].get("value", "")
                if not body:
                    body = entry.get("summary", "")

                # Strip basic HTML tags
                body = re.sub(r"<[^>]+>", " ", body)
                body = re.sub(r"\s+", " ", body).strip()

                # Skip non-English articles
                title = entry.get("title", "")
                if not _is_english(title, body):
                    logger.debug("Skipping non-English article: %s", title)
                    continue

                articles.append({
                    "title": title or "Untitled",
                    "url": url,
                    "source": source["name"],
                    "bucket": source["bucket"],
                    "summary": _truncate(body),
                    "unverified": source.get("unverified", False),
                    "priority_entity": source.get("priority_entity", False),
                    "paywall": source.get("paywall", False),
                    "published": pub_dt.isoformat(),
                })

        except Exception as exc:
            logger.error("Failed to fetch %s: %s", source["name"], exc)

    logger.info("Total articles fetched (deduplicated): %d", len(articles))
    return articles


# ---------------------------------------------------------------------------
# STEP 2: PASS 1 - RELEVANCE CLASSIFIER
# ---------------------------------------------------------------------------

def classify_article(article: dict) -> Optional[dict]:
    """
    Run Pass 1 on a single article.
    Returns the classification dict, or None on parse failure.
    """
    # Pre-screen: if competitor is primary subject, short-circuit with score 1
    if _is_competitor_primary(article["title"], article["summary"]):
        logger.info("Pre-screened competitor article: %s", article["title"])
        return {
            "score": 1,
            "narrative": "none",
            "angle": "none",
            "stakeholder_owner": "none",
            "verified": not article["unverified"],
            "generate_copy": False,
            "pre_screened": True,
        }

    user_prompt = CLASSIFIER_USER.format(
        title=article["title"],
        source=article["source"],
        text=article["summary"],
    )
    if article.get("paywall"):
        user_prompt += "\n\nNote: this source is paywalled. Only a headline and short preview are available. Score and classify based on what is present; do not infer article content beyond what is shown."

    try:
        raw = _call_claude(CLASSIFIER_SYSTEM, user_prompt)
        result = _parse_json_response(raw)

        # Force unverified flag if source is marked unverified
        if article["unverified"]:
            result["verified"] = False
            result["generate_copy"] = False

        # Priority entity escalation: bump score to at least 4
        if article["priority_entity"] and result.get("score", 0) < 4:
            title_lower = article["title"].lower()
            summary_lower = article["summary"].lower()
            for entity in PRIORITY_ENTITIES:
                if entity in title_lower or entity in summary_lower:
                    result["score"] = max(result.get("score", 0), 4)
                    result["generate_copy"] = result.get("verified", True)
                    logger.info("Priority escalation applied for: %s", article["title"])
                    break

        return result

    except Exception as exc:
        logger.error("Classifier failed for '%s': %s", article["title"], exc)
        return None


# ---------------------------------------------------------------------------
# STEP 3: PASS 2 - COPY GENERATION
# ---------------------------------------------------------------------------

def generate_copy(article: dict, classification: dict) -> Optional[dict]:
    """
    Run Pass 2 on a classified article.
    Returns the copy dict with posts for all six voices, or None on failure.
    """
    user_prompt = COPY_USER.format(
        title=article["title"],
        source=article["source"],
        text=article["summary"],
        narrative=classification["narrative"],
        angle=classification["angle"],
    )
    if article.get("paywall"):
        user_prompt += "\n\nNote: this source is paywalled. Only a headline and short preview are available. Generate copy from what is present. Do not infer or assert details not in the text. Posts should be framed around what the headline signals, not what the full article might contain. The article attribution rule still applies: reference the publication by name."

    try:
        raw = _call_claude(COPY_SYSTEM, user_prompt)
        return _parse_json_response(raw)
    except Exception as exc:
        logger.error("Copy generation failed for '%s': %s", article["title"], exc)
        return None


# ---------------------------------------------------------------------------
# STEP 4: PASS 3 - GUARDRAIL CHECK
# ---------------------------------------------------------------------------

PLATFORM_MAP = {
    "company": ["linkedin", "x"],
    "gal": ["linkedin", "x"],
    "uli": ["linkedin"],
    "alex": ["linkedin"],
    "adi": ["linkedin"],
    "shawn": ["linkedin"],
}

VOICE_LABELS = {
    "company": "Company (@Hypernative)",
    "gal": "Gal Sagie (CEO)",
    "uli": "Uli (CRO)",
    "alex": "Alex (VP Americas)",
    "adi": "Adi (VP EMEA)",
    "shawn": "Shawn (VP APAC)",
}


def run_guardrails(copy_dict: dict) -> dict:
    """
    Run Pass 3 on all generated posts.
    Returns a nested dict mirroring copy_dict, with guardrail results attached.

    Structure per post:
      {
        "copy": "...",
        "pass": true/false,
        "failed_rules": [...],
        "reason": "...",
        "revised_copy": "..." or null
      }
    """
    results = {}

    for voice, platforms in PLATFORM_MAP.items():
        results[voice] = {}
        voice_copy = copy_dict.get(voice, {})

        for platform in platforms:
            post_text = voice_copy.get(platform, "")
            if not post_text:
                results[voice][platform] = {
                    "copy": "",
                    "pass": False,
                    "failed_rules": ["empty_post"],
                    "reason": "No copy was generated for this voice and platform.",
                    "revised_copy": None,
                }
                continue

            user_prompt = GUARDRAIL_USER.format(
                voice=VOICE_LABELS.get(voice, voice),
                platform=platform.upper(),
                copy=post_text,
            )

            try:
                raw = _call_claude(GUARDRAIL_SYSTEM, user_prompt)
                guardrail = _parse_json_response(raw)
                results[voice][platform] = {
                    "copy": post_text,
                    **guardrail,
                }
            except Exception as exc:
                logger.error(
                    "Guardrail failed for %s/%s: %s", voice, platform, exc
                )
                results[voice][platform] = {
                    "copy": post_text,
                    "pass": False,
                    "failed_rules": ["guardrail_error"],
                    "reason": f"Guardrail check errored: {exc}",
                    "revised_copy": None,
                }

    return results


# ---------------------------------------------------------------------------
# MAIN PIPELINE ORCHESTRATOR
# ---------------------------------------------------------------------------

def run_pipeline() -> list[dict]:
    """
    Run the full pipeline. Returns a list of result dicts, one per
    qualifying article (score >= 3), with full classification and
    (where applicable) copy and guardrail results attached.
    """
    now = datetime.now(timezone.utc)
    run_timestamp = now.isoformat()
    logger.info("Pipeline started at %s", run_timestamp)

    last_run = _load_last_run()
    cutoff_72h = now - timedelta(hours=MAX_ARTICLE_AGE_HOURS)
    # Use whichever boundary is more recent: last run or 72-hour window
    not_before = max(last_run, cutoff_72h) if last_run else cutoff_72h
    logger.info("Fetching articles published after %s", not_before.isoformat())

    articles = fetch_articles(not_before)
    results = []

    for article in articles:
        logger.info("Classifying: %s", article["title"])
        classification = classify_article(article)

        if classification is None:
            continue

        score = classification.get("score", 0)

        # Only include articles scoring 4 or above in the digest
        if score < 4:
            continue

        result = {
            "timestamp": run_timestamp,
            "article": article,
            "classification": classification,
            "copy": None,
            "guardrails": None,
        }

        if classification.get("generate_copy"):
            logger.info("Generating copy for: %s", article["title"])
            copy = generate_copy(article, classification)

            if copy:
                result["copy"] = copy
                logger.info("Running guardrails for: %s", article["title"])
                result["guardrails"] = run_guardrails(copy)

        results.append(result)
        time.sleep(0.5)  # gentle rate limiting between articles

    logger.info("Pipeline complete. %d qualifying articles.", len(results))
    _save_last_run(now)
    return results

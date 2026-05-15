"""
Entry point for the Hypernative news-to-social pipeline.

Usage:
  python main.py

Environment variables required (set in .env or Railway/Render dashboard):
  ANTHROPIC_API_KEY   — Anthropic API key
  SLACK_BOT_TOKEN     — Slack bot token (xoxb-...)
  SLACK_CHANNEL       — Slack channel ID (e.g. C01234ABCDE)

Designed to run once daily via cron or Railway/Render scheduled job.
"""

import logging
import os
import sys

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


def main():
    # Validate environment
    required = ["ANTHROPIC_API_KEY", "SLACK_BOT_TOKEN", "SLACK_CHANNEL"]
    missing = [k for k in required if not os.environ.get(k)]
    if missing:
        logger.error("Missing required environment variables: %s", missing)
        sys.exit(1)

    channel = os.environ["SLACK_CHANNEL"]

    from pipeline import run_pipeline
    from slack_digest import send_digest

    logger.info("Starting Hypernative news pipeline.")
    results = run_pipeline()
    logger.info("Pipeline complete. Sending digest to Slack.")
    send_digest(results, channel)
    logger.info("Done.")


if __name__ == "__main__":
    main()

"""
Google Docs integration for the Hypernative news pipeline.

Authenticates via a service account and appends approved social copy to the
correct voice tab in the shared Google Doc. Each entry is headed by an H3
subhead in the form "{title} - {source} - {date}" and separated from the
next by a divider line.
"""

import json
import logging
import os
from datetime import datetime, timezone

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

logger = logging.getLogger(__name__)

# Read-write access to Google Docs
SCOPES = ["https://www.googleapis.com/auth/documents"]

# Expected tab titles in the Google Doc — must match exactly (case-sensitive)
EXPECTED_TABS = ["Company", "Gal", "Uli", "Alex", "Adi", "Shawn"]


def _get_service():
    """
    Build an authenticated Google Docs API client using the service account
    credentials stored in the GOOGLE_SERVICE_ACCOUNT_JSON environment variable.
    """
    raw_json = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if not raw_json:
        raise EnvironmentError("GOOGLE_SERVICE_ACCOUNT_JSON is not set.")

    key_data = json.loads(raw_json)
    creds = service_account.Credentials.from_service_account_info(
        key_data, scopes=SCOPES
    )
    return build("docs", "v1", credentials=creds)


def _get_tab_info(service, doc_id: str, tab_name: str) -> tuple[str, int]:
    """
    Return (tab_id, insert_index) for the named tab.

    insert_index is the position just before the body's mandatory final newline —
    the correct point for inserting new content with known absolute indices.

    Raises ValueError if no matching tab is found.
    """
    doc = service.documents().get(
        documentId=doc_id,
        includeTabsContent=True,
    ).execute()

    for tab in doc.get("tabs", []):
        props = tab.get("tabProperties", {})
        if props.get("title") == tab_name:
            tab_id = props["tabId"]
            body_content = (
                tab.get("documentTab", {})
                   .get("body", {})
                   .get("content", [])
            )
            # The last element's endIndex is the exclusive end of the body.
            # The mandatory final \n sits at endIndex - 1; insert just before it.
            insert_index = body_content[-1]["endIndex"] - 1 if body_content else 1
            return tab_id, insert_index

    raise ValueError(
        f"Tab '{tab_name}' not found in document '{doc_id}'. "
        f"Make sure the tab exists with exactly this name. "
        f"Expected tabs: {EXPECTED_TABS}"
    )


def _format_pub_date(date_str: str) -> str:
    """Convert 'YYYY-MM-DD' (or 'YYYY-MM-DD HH:MM') to 'Month D, YYYY'."""
    try:
        dt = datetime.strptime(date_str[:10], "%Y-%m-%d")
        return f"{dt.strftime('%B')} {dt.day}, {dt.year}"
    except ValueError:
        return date_str


def append_copy(
    tab_name: str,
    copy_text: str,
    title: str | None = None,
    source: str | None = None,
    pub_date: str | None = None,
    url: str | None = None,
) -> None:
    """
    Append approved copy to the named tab in the Google Doc.

    When title/source/pub_date are provided, the entry is formatted as:

        [H3] {title} - {source} - {formatted_date}
        {url}
        <copy text>
        ————————————————————————————————————————

    Args:
        tab_name:  Exact title of the destination tab (e.g. "Gal", "Company").
        copy_text: The approved post copy to append.
        title:     Article title used as the H3 subhead summary.
        source:    Publication name (e.g. "CoinDesk").
        pub_date:  Publication date string in 'YYYY-MM-DD' format.
        url:       Article URL inserted as plain text below the H3 heading.

    Raises:
        EnvironmentError: If required env vars are missing.
        ValueError:       If the named tab does not exist in the document.
        HttpError:        If the Docs API call fails.
    """
    doc_id = os.environ.get("GOOGLE_DOC_ID")
    if not doc_id:
        raise EnvironmentError("GOOGLE_DOC_ID is not set.")

    service = _get_service()
    tab_id, insert_index = _get_tab_info(service, doc_id, tab_name)

    divider = "—" * 40

    if title or source or pub_date:
        date_str = _format_pub_date(pub_date) if pub_date else ""
        parts = [p for p in [title, source, date_str] if p]
        heading = " - ".join(parts)

        # Text inserted at insert_index (just before the body's final \n):
        #   offset +0 : \n           — paragraph break after existing content
        #   offset +1 : heading      — H3 paragraph (styled below)
        #   offset +1+len(heading) : \n  — heading paragraph terminator
        #   ... url (if present), copy, and divider follow
        url_line = f"{url}\n" if url else ""
        text_to_insert = f"\n{heading}\n{url_line}{copy_text}\n{divider}\n"
        heading_start = insert_index + 1
        heading_end = heading_start + len(heading) + 1  # includes \n terminator

        requests = [
            {
                "insertText": {
                    "location": {
                        "index": insert_index,
                        "tabId": tab_id,
                    },
                    "text": text_to_insert,
                }
            },
            {
                "updateParagraphStyle": {
                    "range": {
                        "startIndex": heading_start,
                        "endIndex": heading_end,
                        "tabId": tab_id,
                    },
                    "paragraphStyle": {
                        "namedStyleType": "HEADING_3",
                    },
                    "fields": "namedStyleType",
                }
            },
        ]
    else:
        # Fallback when article metadata is unavailable
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        requests = [
            {
                "insertText": {
                    "endOfSegmentLocation": {
                        "tabId": tab_id,
                    },
                    "text": f"\n{timestamp}\n{copy_text}\n{divider}\n",
                }
            }
        ]

    try:
        service.documents().batchUpdate(
            documentId=doc_id,
            body={"requests": requests},
        ).execute()
    except HttpError as exc:
        logger.error(
            "Google Docs API error appending to tab '%s': %s", tab_name, exc
        )
        raise

    logger.info("Appended copy to '%s' tab in document '%s'.", tab_name, doc_id)

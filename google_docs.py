"""
Google Docs integration for the Hypernative news pipeline.

Authenticates via a service account and appends approved social copy to the
correct voice tab in the shared Google Doc. Each entry is stamped with a UTC
timestamp and separated from the next by a divider line.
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


def _get_tab_id(service, doc_id: str, tab_name: str) -> str:
    """
    Return the internal tabId for the tab whose title matches `tab_name`.
    Raises ValueError if no matching tab is found.
    """
    doc = service.documents().get(
        documentId=doc_id,
        includeTabsContent=False,
    ).execute()

    for tab in doc.get("tabs", []):
        props = tab.get("tabProperties", {})
        if props.get("title") == tab_name:
            return props["tabId"]

    raise ValueError(
        f"Tab '{tab_name}' not found in document '{doc_id}'. "
        f"Make sure the tab exists with exactly this name. "
        f"Expected tabs: {EXPECTED_TABS}"
    )


def append_copy(tab_name: str, copy_text: str) -> None:
    """
    Append approved copy to the named tab in the Google Doc.

    Each entry is formatted as:

        2024-01-15 14:32 UTC
        <copy text>
        ————————————————————————————————————————

    Args:
        tab_name:  Exact title of the destination tab (e.g. "Gal", "Company").
        copy_text: The approved post copy to append.

    Raises:
        EnvironmentError: If required env vars are missing.
        ValueError:       If the named tab does not exist in the document.
        HttpError:        If the Docs API call fails.
    """
    doc_id = os.environ.get("GOOGLE_DOC_ID")
    if not doc_id:
        raise EnvironmentError("GOOGLE_DOC_ID is not set.")

    service = _get_service()
    tab_id = _get_tab_id(service, doc_id, tab_name)

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    # Leading newline ensures the entry starts on its own line
    entry = f"\n{timestamp}\n{copy_text}\n{'—' * 40}\n"

    try:
        service.documents().batchUpdate(
            documentId=doc_id,
            body={
                "requests": [
                    {
                        "insertText": {
                            # endOfSegmentLocation automatically finds the last
                            # character in the tab body — no need to read the
                            # document length first.
                            "endOfSegmentLocation": {
                                "tabId": tab_id,
                            },
                            "text": entry,
                        }
                    }
                ]
            },
        ).execute()
    except HttpError as exc:
        logger.error(
            "Google Docs API error appending to tab '%s': %s", tab_name, exc
        )
        raise

    logger.info("Appended copy to '%s' tab in document '%s'.", tab_name, doc_id)

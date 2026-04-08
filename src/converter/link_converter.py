"""
Converts Notion internal links to Obsidian [[wiki-link]] format.

Notion export links look like:
  [Display Text](Relative%20Path%20To%20Page%20abc123def456789012345678901234ab.md)
  [Display Text](../Other%20Page%20abc123def456789012345678901234ab.md)

Obsidian wiki-links:
  [[Page Name]]            — link only (when display text equals page name)
  [[Page Name|Display]]   — link with alias
"""
from __future__ import annotations

import re
from pathlib import Path, PurePosixPath
from typing import Dict
from urllib.parse import unquote

from src.utils.file_utils import strip_notion_uuid

# Matches Markdown links where the target looks like a Notion internal path
# (contains a 32-char hex UUID before the extension, or is a .md/.csv file)
_MD_LINK_RE = re.compile(
    r"\[([^\]]*)\]"           # [display text]
    r"\(([^)]+)\)"            # (url)
)

_NOTION_UUID_IN_LINK = re.compile(r"%20[0-9a-f]{32}(?=\.md|\.csv|/|$)", re.IGNORECASE)
_SPACE_UUID_IN_LINK = re.compile(r" [0-9a-f]{32}(?=\.md|\.csv|/|$)", re.IGNORECASE)


def _is_notion_internal_link(url: str) -> bool:
    """Return True if this URL looks like a Notion internal page/database link."""
    lower = url.lower()
    if lower.startswith(("http://", "https://", "mailto:", "ftp://")):
        return False
    if lower.endswith((".md", ".csv")) or ".md#" in lower or ".csv#" in lower:
        return True
    # Relative link to a folder (sub-page without .md)
    if _NOTION_UUID_IN_LINK.search(lower) or _SPACE_UUID_IN_LINK.search(lower):
        return True
    return False


def _extract_clean_name(url: str) -> str:
    """
    Given a raw Notion URL, return the clean page name (no UUID, no encoding).
    E.g. "My%20Page%20abc123.md" → "My Page"
    """
    decoded = unquote(url)
    # Drop fragment
    decoded = decoded.split("#")[0]
    # Get last path component
    part = PurePosixPath(decoded).name
    # Drop extension
    stem = Path(part).stem if "." in part else part
    # Strip UUID
    return strip_notion_uuid(stem)


def convert_links(content: str) -> str:
    """Replace all Notion internal Markdown links with Obsidian wiki-links."""

    def replace(m: re.Match) -> str:
        display = m.group(1).strip()
        url = m.group(2).strip()

        if not _is_notion_internal_link(url):
            return m.group(0)  # Keep external links unchanged

        clean_name = _extract_clean_name(url)
        if not clean_name:
            return m.group(0)

        # If display text equals the page name (or is empty), use simple link
        if not display or display.strip() == clean_name:
            return f"[[{clean_name}]]"
        return f"[[{clean_name}|{display}]]"

    return _MD_LINK_RE.sub(replace, content)

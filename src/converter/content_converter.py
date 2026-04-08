"""
Converts Notion Markdown content to Obsidian-compatible Markdown.

Handles:
 - Callout blocks (Notion "blockquote with emoji" → Obsidian callout)
 - Checkbox / task lists (already compatible, just clean up)
 - Attachment image paths (update to Attachments/ subfolder)
 - Inline code / code blocks (already compatible)
 - Internal links (delegated to link_converter)
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from src.converter.link_converter import convert_links
from src.utils.file_utils import strip_notion_uuid

# ---------------------------------------------------------------------------
# Callout detection
# ---------------------------------------------------------------------------
# Notion exports callouts as a blockquote whose first character is an emoji.
# Example:
#   > 💡 This is a tip
#   >
#   > More text here

# Match a base emoji character followed by an optional variation selector (U+FE0F)
# Covers standard emoji ranges plus variation selectors
_EMOJI_RE = re.compile(
    r"^([\U0001F300-\U0001FFFF\U00002600-\U000027BF\U0001F000-\U0001F9FF"
    r"\u2702-\u27B0\u2100-\u27BF\u2139\u24C2-\uFE0F\u1F004\u1F0CF\u200D]"
    r"\uFE0F?)"
)

# Keys are base emoji characters (with or without variation selector U+FE0F)
# The lookup normalizes by stripping the variation selector before matching.
_CALLOUT_EMOJI_TO_TYPE: dict[str, str] = {
    "💡": "tip",
    "ℹ": "info",     # U+2139, variation selector stripped
    "ℹ️": "info",
    "⚠": "warning",  # U+26A0, variation selector stripped
    "⚠️": "warning",
    "🚨": "danger",
    "❗": "danger",
    "✅": "success",
    "📝": "note",
    "🔥": "warning",
    "❓": "question",
    "🗒": "note",
    "📌": "note",
    "🧠": "abstract",
    "💬": "quote",
    "🌟": "tip",
    "🛑": "danger",
}
_DEFAULT_CALLOUT_TYPE = "note"


def _emoji_to_callout_type(emoji: str) -> str:
    # Try with variation selector first, then without
    result = _CALLOUT_EMOJI_TO_TYPE.get(emoji)
    if result is None:
        # Strip variation selector (U+FE0F) and try again
        result = _CALLOUT_EMOJI_TO_TYPE.get(emoji.rstrip("\uFE0F"))
    return result or _DEFAULT_CALLOUT_TYPE


def _convert_callouts(content: str) -> str:
    """
    Detect Notion callout blockquotes and convert them to Obsidian callout syntax.

    Input:
        > 💡 Some tip text
        > continued here

    Output:
        > [!tip] Some tip text
        > continued here
    """
    lines = content.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # Check if this is the start of a blockquote with a leading emoji
        bq_match = re.match(r"^(>+)\s*(.*)$", line)
        if bq_match:
            prefix = bq_match.group(1)
            body = bq_match.group(2)
            emoji_match = _EMOJI_RE.match(body)
            if emoji_match:
                emoji = emoji_match.group(0)
                callout_type = _emoji_to_callout_type(emoji)
                rest = body[len(emoji):].strip()
                # Build Obsidian callout header
                out.append(f"{prefix} [!{callout_type}] {rest}")
                i += 1
                continue
        out.append(line)
        i += 1
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Image / attachment path fixup
# ---------------------------------------------------------------------------
# Notion stores attachments in a folder named after the page:
#   Page Name abc123/image.png
# We normalise all image paths to point to the Attachments/ folder.

_IMG_LINK_RE = re.compile(
    r"(!?\[([^\]]*)\])"        # ![alt] or [text]
    r"\(([^)]+)\)"             # (path)
)

# File extensions treated as attachments (not internal Notion pages)
_ATTACHMENT_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp", ".tiff",
    ".pdf", ".mp4", ".mov", ".mp3", ".wav", ".ogg",
    ".xlsx", ".xls", ".docx", ".doc", ".pptx", ".ppt", ".zip", ".7z",
}


def _fix_attachment_paths(content: str, attachments_folder: str = "Attachments") -> str:
    """
    Rewrite local attachment references (images, PDFs, etc.) to Obsidian embed syntax.

    Notion: ![img](My%20Page%20abc123/image.png)
    Obsidian: ![[image.png]]

    NOTE: .md and .csv links are intentionally skipped here — they are handled
    by convert_links() which produces proper [[wiki-links]].
    """
    def replace(m: re.Match) -> str:
        prefix = m.group(1)       # "![alt]" or "[text]"
        is_embed = prefix.startswith("!")
        alt = m.group(2)
        url = m.group(3).strip()

        # Skip external URLs
        if url.startswith(("http://", "https://", "data:")):
            return m.group(0)

        from urllib.parse import unquote
        decoded = unquote(url)
        raw_name = Path(decoded).name
        suffix = Path(raw_name).suffix.lower()

        # Only process known attachment types; leave .md/.csv for link_converter
        if suffix not in _ATTACHMENT_EXTS:
            return m.group(0)

        filename = strip_notion_uuid(Path(raw_name).stem) + Path(raw_name).suffix

        if is_embed:
            return f"![[{filename}]]"
        return f"[[{filename}]]"

    return _IMG_LINK_RE.sub(replace, content)


# ---------------------------------------------------------------------------
# Notion-specific Markdown quirks
# ---------------------------------------------------------------------------

def _clean_notion_header(content: str) -> str:
    """
    Notion sometimes repeats the page title as the first H1 in the export.
    Remove it so Obsidian can use the filename as the title.
    """
    lines = content.strip().split("\n")
    if lines and re.match(r"^# .+", lines[0]):
        lines = lines[1:]
        # Drop leading blank lines after the header
        while lines and not lines[0].strip():
            lines.pop(0)
    return "\n".join(lines)


def _convert_toggle_blocks(content: str) -> str:
    """
    Notion toggle blocks export as an indented blockquote under a summary line.
    Convert to a simple collapsible using HTML <details> tags.

    Notion export pattern (not always present, depends on export mode):
      Toggle summary
        > content inside toggle
    """
    # This is a best-effort conversion; Notion's MD export doesn't always
    # produce toggles in a consistent format. We leave them as-is if unclear.
    return content


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def convert_content(
    content: str,
    *,
    convert_callouts: bool = True,
    attachments_folder: str = "Attachments",
    remove_title_header: bool = True,
) -> str:
    """
    Apply all content transformations to turn Notion Markdown into
    Obsidian-compatible Markdown.
    """
    if remove_title_header:
        content = _clean_notion_header(content)
    if convert_callouts:
        content = _convert_callouts(content)
    content = _fix_attachment_paths(content, attachments_folder)
    content = convert_links(content)
    return content

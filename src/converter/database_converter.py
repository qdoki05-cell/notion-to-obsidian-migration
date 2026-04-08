"""
Converts Notion database properties (from CSV) into YAML frontmatter
or Dataview inline fields for Obsidian notes.
"""
from __future__ import annotations

import re
from typing import Dict, List

import yaml

# Properties that map directly to Obsidian tags
TAG_KEYS = {"tags", "tag", "etiquetas", "label", "labels"}
# Date-like property names
DATE_KEYS = {"date", "fecha", "created", "updated", "due", "deadline", "start", "end"}
# Properties to always skip (Notion internal, rarely useful in Obsidian)
SKIP_KEYS = {"name", "title", "nombre", "page", "url_notion"}


def _normalise_key(key: str) -> str:
    """Convert a Notion property name to a clean YAML key."""
    key = key.strip().lower()
    key = re.sub(r"[^a-z0-9_\u00C0-\u017E ]+", "", key)
    key = key.replace(" ", "_")
    return key or "property"


def _parse_multi_value(value: str) -> List[str] | str:
    """
    Notion multi-select values are comma-separated: "tag1, tag2, tag3"
    Return a list if multiple values detected, else the raw string.
    """
    if "," in value:
        parts = [p.strip() for p in value.split(",") if p.strip()]
        if len(parts) > 1:
            return parts
    return value


def _slugify_tag(tag: str) -> str:
    """Make a Notion tag Obsidian-compatible (no spaces)."""
    return re.sub(r"\s+", "-", tag.strip())


def build_frontmatter(properties: Dict[str, str], database_mode: str = "frontmatter") -> str:
    """
    Build a YAML frontmatter block from Notion database properties.

    Args:
        properties: Dict of {property_name: value} from the CSV row.
        database_mode: "frontmatter" or "dataview".

    Returns:
        A string starting and ending with "---\\n" ready to prepend to the note body,
        or an empty string if there are no meaningful properties.
    """
    if not properties:
        return ""

    frontmatter: Dict = {}
    tags: List[str] = []

    for raw_key, raw_value in properties.items():
        if not raw_value or not raw_value.strip():
            continue
        key = _normalise_key(raw_key)
        if key in SKIP_KEYS:
            continue

        value = raw_value.strip()

        # Collect tags from tag-like properties
        if key in TAG_KEYS:
            if "," in value:
                tags.extend(_slugify_tag(t) for t in value.split(",") if t.strip())
            else:
                tags.append(_slugify_tag(value))
            continue

        # Multi-value → list
        parsed = _parse_multi_value(value)
        frontmatter[key] = parsed

    if tags:
        frontmatter["tags"] = tags

    if not frontmatter:
        return ""

    if database_mode == "dataview":
        lines = ["---", ""]
        for key, val in frontmatter.items():
            if isinstance(val, list):
                lines.append(f"{key}:: {', '.join(str(v) for v in val)}")
            else:
                lines.append(f"{key}:: {val}")
        return "\n".join(lines) + "\n\n"

    # Default: YAML frontmatter
    yaml_str = yaml.dump(
        frontmatter,
        allow_unicode=True,
        default_flow_style=False,
        sort_keys=True,
    )
    return f"---\n{yaml_str}---\n\n"


def build_database_index(database_name: str, records: List[Dict[str, str]]) -> str:
    """
    Generate an Obsidian index note for a Notion database, listing all records
    as wiki-links (useful for databases without individual page exports).
    """
    lines = [f"# {database_name}", ""]
    title_keys = ("Name", "Title", "name", "title", "Page")

    for record in records:
        title = ""
        for k in title_keys:
            if k in record and record[k].strip():
                title = record[k].strip()
                break
        if title:
            lines.append(f"- [[{title}]]")

    return "\n".join(lines) + "\n"

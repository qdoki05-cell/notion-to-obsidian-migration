import re
import unicodedata
import zipfile
from pathlib import Path

# Notion appends a 32-char hex UUID to every exported filename,
# separated by a space: "My Page abc123def456789012345678901234ab.md"
NOTION_UUID_RE = re.compile(r" [0-9a-f]{32}(?=\.[^.]+$|$)", re.IGNORECASE)


def strip_notion_uuid(name: str) -> str:
    """Remove the trailing Notion UUID from a filename stem or full name."""
    return NOTION_UUID_RE.sub("", name)


def safe_filename(name: str) -> str:
    """Return a filesystem-safe version of *name* (no path separators, etc.)."""
    # Normalize unicode
    name = unicodedata.normalize("NFC", name)
    # Replace characters not allowed in common filesystems
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    return name.strip(". ")


def extract_zip(zip_path: Path, dest: Path) -> Path:
    """Extract a Notion ZIP export to *dest* and return the root folder."""
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(dest)
    # Notion ZIPs typically have a single top-level folder
    children = list(dest.iterdir())
    if len(children) == 1 and children[0].is_dir():
        return children[0]
    return dest


def url_decode(text: str) -> str:
    """Decode percent-encoded characters in Notion link paths."""
    from urllib.parse import unquote
    return unquote(text)

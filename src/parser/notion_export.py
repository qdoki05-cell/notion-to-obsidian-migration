"""
Parses a Notion export directory (or ZIP) and builds an in-memory index of
all pages, databases (CSV), and attachments.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from src.utils.file_utils import strip_notion_uuid, url_decode
from src.utils.logger import get_logger

logger = get_logger(__name__)

NOTION_UUID_RE = re.compile(r" [0-9a-f]{32}(?=\.[^.]+$|$)", re.IGNORECASE)

ATTACHMENT_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp", ".tiff",
    ".pdf", ".zip", ".mp4", ".mov", ".mp3", ".wav",
    ".xlsx", ".xls", ".docx", ".doc", ".pptx", ".ppt",
    ".csv",  # CSV is handled separately as a database
}


@dataclass
class NotionPage:
    """Represents a single Notion page (Markdown file)."""
    original_path: Path          # Absolute path in the extracted export
    clean_name: str              # Filename without UUID and extension
    content: str                 # Raw Markdown content
    parent_db_csv: Optional[Path] = None  # Associated database CSV, if any
    db_properties: Dict[str, str] = field(default_factory=dict)


@dataclass
class NotionDatabase:
    """Represents a Notion database (CSV + optional folder of records)."""
    csv_path: Path
    clean_name: str
    records: List[Dict[str, str]] = field(default_factory=list)
    page_folder: Optional[Path] = None   # Folder containing per-record .md files


@dataclass
class NotionAttachment:
    """A non-Markdown file (image, PDF, etc.)."""
    original_path: Path
    relative_path: Path   # Relative to the export root


@dataclass
class NotionExport:
    """Complete in-memory representation of a Notion export."""
    root: Path
    pages: List[NotionPage] = field(default_factory=list)
    databases: List[NotionDatabase] = field(default_factory=list)
    attachments: List[NotionAttachment] = field(default_factory=list)
    # Map from original absolute path → clean name (used for link resolution)
    path_to_clean: Dict[Path, str] = field(default_factory=dict)


class NotionExportParser:
    def __init__(self, root: Path):
        self.root = root

    def parse(self) -> NotionExport:
        export = NotionExport(root=self.root)
        csv_paths: Dict[str, Path] = {}   # stem (with UUID) → path
        csv_folder_map: Dict[str, Path] = {}  # stem (with UUID) → folder path

        # First pass: index all CSV databases and their companion folders
        for csv_file in self.root.rglob("*.csv"):
            stem = csv_file.stem
            csv_paths[stem] = csv_file
            companion = csv_file.parent / stem  # Notion puts records in a same-named folder
            if companion.is_dir():
                csv_folder_map[stem] = companion

        # Parse databases
        db_by_folder: Dict[Path, NotionDatabase] = {}
        for stem, csv_path in csv_paths.items():
            clean = strip_notion_uuid(stem)
            db = NotionDatabase(
                csv_path=csv_path,
                clean_name=clean,
                page_folder=csv_folder_map.get(stem),
            )
            db.records = self._parse_csv(csv_path)
            export.databases.append(db)
            if db.page_folder:
                db_by_folder[db.page_folder] = db
            logger.debug("Found database: %s (%d records)", clean, len(db.records))

        # Second pass: walk all files
        for path in self.root.rglob("*"):
            if not path.is_file():
                continue

            suffix = path.suffix.lower()
            rel = path.relative_to(self.root)

            if suffix == ".md":
                content = path.read_text(encoding="utf-8", errors="replace")
                clean = strip_notion_uuid(path.stem)

                # Check if this page belongs to a database
                parent_db: Optional[NotionDatabase] = None
                for folder, db in db_by_folder.items():
                    try:
                        path.relative_to(folder)
                        parent_db = db
                        break
                    except ValueError:
                        pass

                # Find matching DB record by title
                db_props: Dict[str, str] = {}
                if parent_db:
                    db_props = self._find_record_props(clean, parent_db.records)

                page = NotionPage(
                    original_path=path,
                    clean_name=clean,
                    content=content,
                    parent_db_csv=parent_db.csv_path if parent_db else None,
                    db_properties=db_props,
                )
                export.pages.append(page)
                export.path_to_clean[path] = clean
                logger.debug("Found page: %s", clean)

            elif suffix == ".csv":
                # Already handled above
                pass

            elif suffix in ATTACHMENT_EXTENSIONS or not suffix:
                att = NotionAttachment(original_path=path, relative_path=rel)
                export.attachments.append(att)
                logger.debug("Found attachment: %s", rel)

        logger.info(
            "Parsed export: %d pages, %d databases, %d attachments",
            len(export.pages), len(export.databases), len(export.attachments),
        )
        return export

    @staticmethod
    def _parse_csv(csv_path: Path) -> List[Dict[str, str]]:
        try:
            text = csv_path.read_text(encoding="utf-8-sig", errors="replace")
            reader = csv.DictReader(io.StringIO(text))
            return [dict(row) for row in reader]
        except Exception as exc:
            logger.warning("Could not parse CSV %s: %s", csv_path, exc)
            return []

    @staticmethod
    def _find_record_props(clean_name: str, records: List[Dict[str, str]]) -> Dict[str, str]:
        """Find the CSV record whose Name/Title matches the page's clean name."""
        title_keys = ("Name", "Title", "name", "title", "Page", "페이지")
        for record in records:
            for key in title_keys:
                if key in record and record[key].strip() == clean_name.strip():
                    return {k: v for k, v in record.items() if v and k not in title_keys}
        return {}

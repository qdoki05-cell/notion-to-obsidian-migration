"""
Writes the converted content to an Obsidian vault directory, preserving
the Notion folder hierarchy and copying attachments.
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from src.utils.file_utils import strip_notion_uuid
from src.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class WriteResult:
    written_pages: int = 0
    written_attachments: int = 0
    skipped: int = 0
    errors: List[str] = field(default_factory=list)


class VaultWriter:
    def __init__(
        self,
        vault_root: Path,
        attachments_folder: str = "Attachments",
        preserve_hierarchy: bool = True,
    ):
        self.vault_root = vault_root
        self.attachments_dir = vault_root / attachments_folder
        self.preserve_hierarchy = preserve_hierarchy
        self._written_names: Dict[str, int] = {}  # dedup tracker

    def prepare(self) -> None:
        """Create vault and attachments directories."""
        self.vault_root.mkdir(parents=True, exist_ok=True)
        self.attachments_dir.mkdir(parents=True, exist_ok=True)
        logger.debug("Vault root: %s", self.vault_root)

    def write_page(
        self,
        clean_name: str,
        content: str,
        original_path: Path,
        export_root: Path,
    ) -> Optional[Path]:
        """
        Write a converted Obsidian note.

        The output path mirrors the source hierarchy (minus UUIDs), relative
        to *export_root*. Returns the path of the written file, or None on error.
        """
        try:
            out_path = self._resolve_output_path(clean_name, original_path, export_root)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(content, encoding="utf-8")
            logger.debug("Wrote: %s", out_path.relative_to(self.vault_root))
            return out_path
        except Exception as exc:
            logger.error("Failed to write %s: %s", clean_name, exc)
            return None

    def write_attachment(self, src: Path) -> Optional[Path]:
        """Copy an attachment file to the vault's attachments folder."""
        try:
            # Strip UUID from attachment filename
            stem = strip_notion_uuid(src.stem)
            dest_name = stem + src.suffix
            dest = self.attachments_dir / dest_name

            # Handle name collisions
            if dest.exists() and dest.stat().st_size != src.stat().st_size:
                base = dest.stem
                i = 1
                while dest.exists():
                    dest = self.attachments_dir / f"{base}_{i}{src.suffix}"
                    i += 1

            shutil.copy2(src, dest)
            logger.debug("Copied attachment: %s", dest_name)
            return dest
        except Exception as exc:
            logger.error("Failed to copy attachment %s: %s", src, exc)
            return None

    def write_text_file(self, relative_path: Path, content: str) -> Path:
        """Write an arbitrary text file inside the vault (e.g. report)."""
        dest = self.vault_root / relative_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        return dest

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _resolve_output_path(
        self,
        clean_name: str,
        original_path: Path,
        export_root: Path,
    ) -> Path:
        """
        Compute the output .md path inside the vault, mirroring the source
        hierarchy with UUIDs stripped from every component.
        """
        if self.preserve_hierarchy:
            rel = original_path.relative_to(export_root)
            clean_parts: list[str] = []
            for part in rel.parts[:-1]:  # directories
                clean_parts.append(strip_notion_uuid(part))
            clean_parts.append(f"{clean_name}.md")
            out_path = self.vault_root.joinpath(*clean_parts)
        else:
            out_path = self.vault_root / f"{clean_name}.md"

        # Handle duplicate filenames in flat mode
        out_path = self._deduplicate(out_path)
        return out_path

    def _deduplicate(self, path: Path) -> Path:
        key = str(path)
        count = self._written_names.get(key, 0)
        self._written_names[key] = count + 1
        if count == 0:
            return path
        # Append counter suffix for duplicates
        return path.parent / f"{path.stem} ({count}){path.suffix}"

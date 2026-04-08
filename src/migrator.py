"""
Main orchestration: reads config, runs parser → converters → writer,
and produces the migration report.
"""
from __future__ import annotations

import datetime
import time
from pathlib import Path
from typing import Any, Dict

from src.converter.content_converter import convert_content
from src.converter.database_converter import build_database_index, build_frontmatter
from src.parser.notion_export import NotionExportParser
from src.utils.file_utils import extract_zip
from src.utils.logger import get_logger
from src.writer.vault_writer import VaultWriter, WriteResult

logger = get_logger(__name__)


class Migrator:
    def __init__(self, config: Dict[str, Any]):
        self.config = config

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def run(self) -> WriteResult:
        start = time.time()
        result = WriteResult()

        export_path = Path(self.config["notion_export"]).expanduser().resolve()
        vault_path = Path(self.config["obsidian_vault"]).expanduser().resolve()
        attachments_folder: str = self.config.get("attachments_folder", "Attachments")
        database_mode: str = self.config.get("database_mode", "frontmatter")
        convert_callouts: bool = self.config.get("convert_callouts", True)
        preserve_hierarchy: bool = self.config.get("preserve_hierarchy", True)
        generate_report: bool = self.config.get("generate_report", True)
        report_filename: str = self.config.get("report_filename", "Migration Report.md")

        # 1. Extract ZIP if needed
        export_root = self._resolve_export_root(export_path)
        logger.info("Export root: %s", export_root)

        # 2. Parse Notion export
        logger.info("Parsing Notion export…")
        parser = NotionExportParser(export_root)
        export = parser.parse()

        # 3. Prepare vault
        writer = VaultWriter(
            vault_root=vault_path,
            attachments_folder=attachments_folder,
            preserve_hierarchy=preserve_hierarchy,
        )
        writer.prepare()

        # 4. Copy attachments first (so pages can reference them)
        logger.info("Copying attachments…")
        for att in export.attachments:
            out = writer.write_attachment(att.original_path)
            if out:
                result.written_attachments += 1
            else:
                result.errors.append(f"Attachment failed: {att.original_path}")

        # 5. Convert and write pages
        logger.info("Converting pages…")
        for page in export.pages:
            try:
                # Build frontmatter from DB properties
                fm = build_frontmatter(page.db_properties, database_mode)

                # Convert body content
                body = convert_content(
                    page.content,
                    convert_callouts=convert_callouts,
                    attachments_folder=attachments_folder,
                    remove_title_header=True,
                )

                full_content = fm + body
                out = writer.write_page(
                    clean_name=page.clean_name,
                    content=full_content,
                    original_path=page.original_path,
                    export_root=export_root,
                )
                if out:
                    result.written_pages += 1
                else:
                    result.skipped += 1
                    result.errors.append(f"Page failed: {page.clean_name}")
            except Exception as exc:
                result.skipped += 1
                result.errors.append(f"Page error ({page.clean_name}): {exc}")
                logger.error("Error processing page %s: %s", page.clean_name, exc)

        # 6. Write database index notes (for DBs without per-record pages)
        logger.info("Writing database index notes…")
        for db in export.databases:
            if db.page_folder and db.page_folder.is_dir():
                continue  # Already have individual pages
            index_content = build_database_index(db.clean_name, db.records)
            writer.write_text_file(Path(f"{db.clean_name}.md"), index_content)
            result.written_pages += 1

        # 7. Generate report
        elapsed = time.time() - start
        if generate_report:
            report = self._build_report(result, export, elapsed)
            writer.write_text_file(Path(report_filename), report)
            logger.info("Report written: %s", report_filename)

        logger.info(
            "Done in %.1fs — %d pages, %d attachments, %d errors",
            elapsed,
            result.written_pages,
            result.written_attachments,
            len(result.errors),
        )
        return result

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _resolve_export_root(export_path: Path) -> Path:
        if export_path.suffix.lower() == ".zip":
            if not export_path.exists():
                raise FileNotFoundError(f"ZIP not found: {export_path}")
            tmp = export_path.parent / (export_path.stem + "_extracted")
            logger.info("Extracting %s → %s", export_path.name, tmp)
            return extract_zip(export_path, tmp)
        if export_path.is_dir():
            return export_path
        raise FileNotFoundError(
            f"Notion export not found: {export_path}\n"
            "Provide a .zip file or an extracted export folder."
        )

    @staticmethod
    def _build_report(result: WriteResult, export: Any, elapsed: float) -> str:
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        lines = [
            "# Migration Report",
            "",
            f"**Date:** {now}",
            f"**Duration:** {elapsed:.1f}s",
            "",
            "## Summary",
            "",
            f"| Item | Count |",
            f"|------|-------|",
            f"| Pages migrated | {result.written_pages} |",
            f"| Attachments copied | {result.written_attachments} |",
            f"| Databases found | {len(export.databases)} |",
            f"| Skipped / errors | {result.skipped} |",
            "",
        ]
        if result.errors:
            lines += ["## Errors", ""]
            for err in result.errors:
                lines.append(f"- {err}")
            lines.append("")
        else:
            lines += ["## Errors", "", "None — migration completed without errors.", ""]
        return "\n".join(lines)

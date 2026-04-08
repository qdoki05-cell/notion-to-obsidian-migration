"""
Integration test: runs a full migration against the sample fixture export
and verifies the output vault contains the expected files and content.
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import pytest

from src.migrator import Migrator

FIXTURES = Path(__file__).parent / "fixtures" / "sample_notion_export"


@pytest.fixture
def vault_dir():
    """Temporary vault directory, cleaned up after each test."""
    tmp = Path(tempfile.mkdtemp(prefix="obsidian_test_"))
    yield tmp
    shutil.rmtree(tmp, ignore_errors=True)


def make_config(vault: Path) -> dict:
    return {
        "notion_export": str(FIXTURES),
        "obsidian_vault": str(vault),
        "attachments_folder": "Attachments",
        "database_mode": "frontmatter",
        "convert_callouts": True,
        "convert_tags": True,
        "preserve_hierarchy": True,
        "generate_report": True,
        "report_filename": "Migration Report.md",
    }


class TestFullMigration:
    def test_pages_are_created(self, vault_dir):
        migrator = Migrator(make_config(vault_dir))
        result = migrator.run()
        assert result.written_pages > 0

    def test_home_page_exists(self, vault_dir):
        migrator = Migrator(make_config(vault_dir))
        migrator.run()
        home = vault_dir / "Home.md"
        assert home.exists(), "Home.md should exist in vault root"

    def test_home_page_title_header_removed(self, vault_dir):
        migrator = Migrator(make_config(vault_dir))
        migrator.run()
        content = (vault_dir / "Home.md").read_text()
        # The leading "# Home" title should be stripped
        assert not content.startswith("# Home")

    def test_callouts_converted(self, vault_dir):
        migrator = Migrator(make_config(vault_dir))
        migrator.run()
        content = (vault_dir / "Home.md").read_text()
        assert "[!tip]" in content
        assert "[!info]" in content

    def test_internal_links_converted(self, vault_dir):
        migrator = Migrator(make_config(vault_dir))
        migrator.run()
        content = (vault_dir / "Home.md").read_text()
        assert "[[My Project]]" in content

    def test_image_embed_converted(self, vault_dir):
        migrator = Migrator(make_config(vault_dir))
        migrator.run()
        content = (vault_dir / "Home.md").read_text()
        assert "![[screenshot.png]]" in content

    def test_nested_page_exists(self, vault_dir):
        migrator = Migrator(make_config(vault_dir))
        migrator.run()
        meeting = (
            vault_dir
            / "My Project"
            / "Notes"
            / "Meeting Notes.md"
        )
        assert meeting.exists(), f"Expected nested page at {meeting}"

    def test_nested_page_callout(self, vault_dir):
        migrator = Migrator(make_config(vault_dir))
        migrator.run()
        content = (vault_dir / "My Project" / "Notes" / "Meeting Notes.md").read_text()
        assert "[!danger]" in content

    def test_database_index_created(self, vault_dir):
        migrator = Migrator(make_config(vault_dir))
        migrator.run()
        # The Tasks CSV has no companion .md folder → should generate an index note
        tasks_index = vault_dir / "Tasks.md"
        assert tasks_index.exists(), "Tasks database index note should exist"

    def test_migration_report_created(self, vault_dir):
        migrator = Migrator(make_config(vault_dir))
        migrator.run()
        report = vault_dir / "Migration Report.md"
        assert report.exists()
        content = report.read_text()
        assert "Pages migrated" in content

    def test_no_errors_in_result(self, vault_dir):
        migrator = Migrator(make_config(vault_dir))
        result = migrator.run()
        assert result.errors == [], f"Expected no errors, got: {result.errors}"

    def test_flat_mode(self, vault_dir):
        config = make_config(vault_dir)
        config["preserve_hierarchy"] = False
        migrator = Migrator(config)
        migrator.run()
        # In flat mode, all .md files should be directly in vault root (or attachments folder)
        md_files = list(vault_dir.glob("*.md"))
        assert len(md_files) > 0

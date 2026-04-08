"""Tests for the Notion → Obsidian content converter."""
import pytest
from src.converter.content_converter import (
    convert_content,
    _convert_callouts,
    _fix_attachment_paths,
    _clean_notion_header,
)


class TestCleanNotionHeader:
    def test_removes_h1(self):
        content = "# My Page\n\nBody text here."
        result = _clean_notion_header(content)
        assert not result.startswith("#")
        assert "Body text here." in result

    def test_no_h1_unchanged(self):
        content = "## Section\n\nText."
        assert _clean_notion_header(content) == content

    def test_only_h1_returns_empty(self):
        content = "# My Page"
        result = _clean_notion_header(content)
        assert result.strip() == ""


class TestConvertCallouts:
    def test_tip_emoji(self):
        md = "> 💡 This is a tip"
        result = _convert_callouts(md)
        assert "[!tip]" in result
        assert "This is a tip" in result

    def test_warning_emoji(self):
        md = "> ⚠️ Watch out"
        result = _convert_callouts(md)
        assert "[!warning]" in result

    def test_danger_emoji(self):
        md = "> 🚨 Critical issue"
        result = _convert_callouts(md)
        assert "[!danger]" in result

    def test_info_emoji(self):
        md = "> ℹ️ Some info"
        result = _convert_callouts(md)
        assert "[!info]" in result

    def test_non_callout_blockquote_unchanged(self):
        md = "> Just a regular quote"
        result = _convert_callouts(md)
        assert "[!" not in result
        assert "Just a regular quote" in result

    def test_multiline_callout(self):
        md = "> 💡 First line\n> Second line"
        result = _convert_callouts(md)
        assert "[!tip]" in result
        assert "Second line" in result


class TestFixAttachmentPaths:
    def test_local_image_becomes_embed(self):
        md = "![screenshot](My%20Page%20abc12345678901234567890123456789/screenshot.png)"
        result = _fix_attachment_paths(md)
        assert "![[screenshot.png]]" in result

    def test_external_image_unchanged(self):
        md = "![logo](https://example.com/logo.png)"
        result = _fix_attachment_paths(md)
        assert result == md

    def test_image_uuid_stripped_from_filename(self):
        md = "![file](image%20abc12345678901234567890123456789.png)"
        result = _fix_attachment_paths(md)
        assert "![[image.png]]" in result


class TestConvertContent:
    def test_full_conversion(self):
        content = (
            "# My Page\n\n"
            "> 💡 A tip\n\n"
            "See [other page](Other%20abc12345678901234567890123456789.md).\n\n"
            "![img](folder%20abc12345678901234567890123456789/image.png)"
        )
        result = convert_content(content)
        assert "# My Page" not in result   # title header removed
        assert "[!tip]" in result           # callout converted
        assert "[[Other|other page]]" in result  # link converted (alias because display ≠ page name)
        assert "![[image.png]]" in result   # image converted

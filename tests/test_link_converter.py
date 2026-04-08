"""Tests for the Notion → Obsidian link converter."""
import pytest
from src.converter.link_converter import convert_links, _is_notion_internal_link, _extract_clean_name


class TestIsNotionInternalLink:
    def test_md_link_with_uuid(self):
        assert _is_notion_internal_link("Page%20Name%20abc12345678901234567890123456789.md")

    def test_external_link(self):
        assert not _is_notion_internal_link("https://example.com")

    def test_mailto(self):
        assert not _is_notion_internal_link("mailto:test@example.com")

    def test_relative_md_without_uuid(self):
        assert _is_notion_internal_link("Some%20Page.md")


class TestExtractCleanName:
    def test_strips_uuid_and_decodes(self):
        url = "My%20Project%20abc12345678901234567890123456789.md"
        assert _extract_clean_name(url) == "My Project"

    def test_nested_path(self):
        url = "Folder%20abc12345678901234567890123456789/Page%20def12345678901234567890123456789.md"
        assert _extract_clean_name(url) == "Page"

    def test_fragment_stripped(self):
        url = "Page%20abc12345678901234567890123456789.md#section"
        assert _extract_clean_name(url) == "Page"


class TestConvertLinks:
    def test_simple_internal_link(self):
        md = "[My Project](My%20Project%20abc12345678901234567890123456789.md)"
        result = convert_links(md)
        assert result == "[[My Project]]"

    def test_link_with_different_display_text(self):
        md = "[Click here](My%20Project%20abc12345678901234567890123456789.md)"
        result = convert_links(md)
        assert result == "[[My Project|Click here]]"

    def test_external_link_unchanged(self):
        md = "[Google](https://google.com)"
        assert convert_links(md) == md

    def test_nested_path_link(self):
        # "Notes" != "Meeting Notes", so alias format is expected
        md = "[Notes](Folder%20abc12345678901234567890123456789/Meeting%20Notes%20def12345678901234567890123456789.md)"
        result = convert_links(md)
        assert result == "[[Meeting Notes|Notes]]"

    def test_multiple_links_in_text(self):
        # Display text "Page A" != clean name "A", so alias format
        md = "See [Page A](A%20abc12345678901234567890123456789.md) and [Page B](B%20def12345678901234567890123456789.md)."
        result = convert_links(md)
        assert "[[A|Page A]]" in result
        assert "[[B|Page B]]" in result

    def test_no_links(self):
        md = "Just plain text with no links."
        assert convert_links(md) == md

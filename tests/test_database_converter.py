"""Tests for the Notion database → YAML frontmatter converter."""
import pytest
import yaml
from src.converter.database_converter import build_frontmatter, build_database_index, _normalise_key


class TestNormaliseKey:
    def test_lowercases(self):
        assert _normalise_key("Status") == "status"

    def test_spaces_to_underscores(self):
        assert _normalise_key("Due Date") == "due_date"

    def test_strips_special_chars(self):
        assert _normalise_key("Priority!") == "priority"


class TestBuildFrontmatter:
    def test_empty_properties(self):
        assert build_frontmatter({}) == ""

    def test_skip_empty_values(self):
        result = build_frontmatter({"status": "", "priority": "High"})
        assert "status" not in result
        assert "priority" in result

    def test_tags_property_becomes_tags_list(self):
        result = build_frontmatter({"Tags": "work, personal"})
        assert result.startswith("---")
        data = yaml.safe_load(result.split("---")[1])
        assert "tags" in data
        assert "work" in data["tags"]
        assert "personal" in data["tags"]

    def test_single_tag_no_comma(self):
        result = build_frontmatter({"Tags": "work"})
        data = yaml.safe_load(result.split("---")[1])
        assert data["tags"] == ["work"]

    def test_regular_properties(self):
        result = build_frontmatter({"Status": "Done", "Priority": "High"})
        assert result.startswith("---")
        data = yaml.safe_load(result.split("---")[1])
        assert data["status"] == "Done"
        assert data["priority"] == "High"

    def test_multi_select_value_becomes_list(self):
        result = build_frontmatter({"Project": "a, b, c"})
        data = yaml.safe_load(result.split("---")[1])
        assert isinstance(data["project"], list)
        assert len(data["project"]) == 3

    def test_dataview_mode(self):
        result = build_frontmatter({"Status": "Done"}, database_mode="dataview")
        assert "---" in result
        assert "status:: Done" in result

    def test_skip_keys_excluded(self):
        result = build_frontmatter({"Name": "Test", "Status": "Done"})
        data = yaml.safe_load(result.split("---")[1])
        assert "name" not in data
        assert "status" in data


class TestBuildDatabaseIndex:
    def test_generates_wiki_links(self):
        records = [
            {"Name": "Task One", "Status": "Done"},
            {"Name": "Task Two", "Status": "In Progress"},
        ]
        result = build_database_index("My Tasks", records)
        assert "[[Task One]]" in result
        assert "[[Task Two]]" in result
        assert "# My Tasks" in result

    def test_empty_records(self):
        result = build_database_index("Empty DB", [])
        assert "# Empty DB" in result

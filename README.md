# Notion → Obsidian Migration Tool

A complete Python tool to migrate your entire Notion workspace to an Obsidian vault. It processes Notion's ZIP export and converts everything — pages, databases, attachments, internal links, and callout blocks — into native Obsidian format.

## Features

| Feature | Details |
|---------|---------|
| **Internal links** | `[Page](Page%20UUID.md)` → `[[Page]]` or `[[Page\|Alias]]` |
| **Callout blocks** | Notion emoji callouts → Obsidian `> [!tip/warning/info/...]` syntax |
| **Databases** | CSV properties → YAML frontmatter or Dataview inline fields |
| **Tags** | Notion "Tags" property → Obsidian `tags:` frontmatter |
| **Attachments** | Images, PDFs, etc. copied to `Attachments/` folder |
| **Folder hierarchy** | Notion subfolder structure preserved (UUIDs stripped) |
| **ZIP export** | Accepts Notion's `.zip` directly — no manual extraction needed |
| **Migration report** | Summary note auto-generated inside the vault |

## Quick Start

### 1. Export your Notion workspace

In Notion: **Settings → Export all workspace content**
- Format: **Markdown & CSV**
- Include subpages: **Yes**

Download the resulting `.zip` file.

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the migration

```bash
# Using a ZIP export
python migrate.py --export notion_export.zip --vault ./my_obsidian_vault

# Using an already-extracted folder
python migrate.py --export ./Export --vault ./my_obsidian_vault

# With a config file (recommended for repeated runs)
cp config.example.yaml config.yaml
# Edit config.yaml to your needs
python migrate.py --config config.yaml
```

### 4. Open your vault in Obsidian

Point Obsidian to `./my_obsidian_vault`. All pages, links, and attachments will be ready.

## CLI Options

```
python migrate.py [OPTIONS]

Options:
  -e, --export PATH          Notion export (.zip or extracted folder)
  -v, --vault PATH           Output Obsidian vault directory
  -c, --config PATH          YAML config file (overrides other flags)
  --attachments-folder NAME  Subfolder for attachments (default: Attachments)
  --database-mode MODE       "frontmatter" (default) or "dataview"
  --no-callouts              Skip callout block conversion
  --flat                     Write all notes to vault root (no subfolders)
  --no-report                Skip generating the migration report note
  -V, --verbose              Enable debug logging
  -h, --help                 Show this help message
```

## Configuration File

Copy `config.example.yaml` to `config.yaml` and customize:

```yaml
notion_export: "./notion_export.zip"
obsidian_vault: "./obsidian_vault"
attachments_folder: "Attachments"
database_mode: "frontmatter"   # or "dataview"
convert_callouts: true
convert_tags: true
preserve_hierarchy: true
generate_report: true
report_filename: "Migration Report.md"
```

## What Gets Converted

### Pages

- Markdown content is preserved as-is (code blocks, tables, task lists, etc.)
- The redundant Notion page title (`# Page Name`) is removed (Obsidian uses the filename)
- Internal page links become `[[wiki-links]]`

### Databases

Each database record that has its own Notion page gets a note with YAML frontmatter:

```yaml
---
due: "2026-03-20"
priority: High
status: In Progress
tags:
  - work
---
```

Databases without individual pages get an index note with `[[wiki-links]]` to all records.

### Callout Blocks

| Notion emoji | Obsidian type |
|-------------|---------------|
| 💡 | `[!tip]` |
| ℹ️ | `[!info]` |
| ⚠️ | `[!warning]` |
| 🚨 ❗ 🛑 | `[!danger]` |
| ✅ | `[!success]` |
| 📝 🗒 📌 | `[!note]` |
| ❓ | `[!question]` |

### Attachments

All images and files are copied to the `Attachments/` folder inside the vault.
Image embeds become `![[filename.ext]]` (Obsidian's native embed syntax).

## Project Structure

```
notion-to-obsidian-migration/
├── migrate.py                    # CLI entry point
├── config.example.yaml           # Sample configuration
├── requirements.txt
├── src/
│   ├── migrator.py               # Main orchestration
│   ├── parser/
│   │   └── notion_export.py      # Parses Notion ZIP/folder exports
│   ├── converter/
│   │   ├── content_converter.py  # Markdown transformations
│   │   ├── link_converter.py     # Internal link → wiki-link
│   │   └── database_converter.py # DB properties → YAML frontmatter
│   ├── writer/
│   │   └── vault_writer.py       # Writes output Obsidian vault
│   └── utils/
│       ├── file_utils.py         # UUID stripping, ZIP extraction
│       └── logger.py             # Logging setup
└── tests/
    ├── test_content_converter.py
    ├── test_database_converter.py
    ├── test_link_converter.py
    ├── test_integration.py
    └── fixtures/sample_notion_export/
```

## Running Tests

```bash
pip install pytest
python -m pytest tests/ -v
```

## Limitations

- Notion's **Markdown export** is required (not HTML-only export)
- **Toggle blocks** are not collapsed in Obsidian (Notion's MD export flattens them)
- **Synced blocks** are duplicated as in the export
- Very large workspaces (>10,000 pages) may take a few minutes to process

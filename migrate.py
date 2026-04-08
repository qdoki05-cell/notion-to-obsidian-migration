#!/usr/bin/env python3
"""
Notion → Obsidian Migration Tool
=================================
Usage:
    python migrate.py --export ./notion_export.zip --vault ./my_vault
    python migrate.py --config config.yaml
    python migrate.py --help
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore

from src.migrator import Migrator
from src.utils.logger import get_logger, set_log_level

logger = get_logger(__name__)


DEFAULT_CONFIG = {
    "notion_export": "./notion_export.zip",
    "obsidian_vault": "./obsidian_vault",
    "attachments_folder": "Attachments",
    "database_mode": "frontmatter",
    "convert_callouts": True,
    "convert_tags": True,
    "preserve_hierarchy": True,
    "generate_report": True,
    "report_filename": "Migration Report.md",
}


def load_config(config_path: Path) -> dict:
    if yaml is None:
        print("PyYAML is not installed. Run: pip install PyYAML", file=sys.stderr)
        sys.exit(1)
    with open(config_path, encoding="utf-8") as f:
        loaded = yaml.safe_load(f) or {}
    config = {**DEFAULT_CONFIG, **loaded}
    return config


def build_config_from_args(args: argparse.Namespace) -> dict:
    config = dict(DEFAULT_CONFIG)
    if args.export:
        config["notion_export"] = args.export
    if args.vault:
        config["obsidian_vault"] = args.vault
    if args.attachments_folder:
        config["attachments_folder"] = args.attachments_folder
    if args.database_mode:
        config["database_mode"] = args.database_mode
    if args.no_callouts:
        config["convert_callouts"] = False
    if args.flat:
        config["preserve_hierarchy"] = False
    if args.no_report:
        config["generate_report"] = False
    return config


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Migrate a Notion export to an Obsidian vault.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Migrate using a Notion ZIP export
  python migrate.py --export notion_export.zip --vault my_vault

  # Migrate an already-extracted folder
  python migrate.py --export ./Export --vault ./ObsidianVault

  # Use a YAML config file
  python migrate.py --config config.yaml

  # Flat output (no subfolders) with Dataview fields
  python migrate.py --export export.zip --vault vault --flat --database-mode dataview
        """,
    )
    parser.add_argument(
        "--export", "-e",
        metavar="PATH",
        help="Path to Notion export (.zip file or extracted folder)",
    )
    parser.add_argument(
        "--vault", "-v",
        metavar="PATH",
        help="Path to output Obsidian vault (created if it doesn't exist)",
    )
    parser.add_argument(
        "--config", "-c",
        metavar="PATH",
        help="Path to YAML config file (overrides other flags)",
    )
    parser.add_argument(
        "--attachments-folder",
        metavar="NAME",
        default=None,
        help="Subfolder inside the vault for attachments (default: Attachments)",
    )
    parser.add_argument(
        "--database-mode",
        choices=["frontmatter", "dataview"],
        default=None,
        help="How to store database properties (default: frontmatter)",
    )
    parser.add_argument(
        "--no-callouts",
        action="store_true",
        help="Do not convert Notion callout blocks",
    )
    parser.add_argument(
        "--flat",
        action="store_true",
        help="Write all notes into the vault root (no subfolders)",
    )
    parser.add_argument(
        "--no-report",
        action="store_true",
        help="Do not generate a migration report note",
    )
    parser.add_argument(
        "--verbose", "-V",
        action="store_true",
        help="Enable verbose/debug logging",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    set_log_level(args.verbose)

    if args.config:
        config_path = Path(args.config)
        if not config_path.exists():
            print(f"Config file not found: {config_path}", file=sys.stderr)
            sys.exit(1)
        config = load_config(config_path)
        # CLI flags still override config file
        if args.export:
            config["notion_export"] = args.export
        if args.vault:
            config["obsidian_vault"] = args.vault
        if args.no_callouts:
            config["convert_callouts"] = False
        if args.flat:
            config["preserve_hierarchy"] = False
        if args.no_report:
            config["generate_report"] = False
        if args.database_mode:
            config["database_mode"] = args.database_mode
    else:
        if not args.export or not args.vault:
            print(
                "Error: --export and --vault are required unless --config is provided.\n"
                "Run 'python migrate.py --help' for usage.",
                file=sys.stderr,
            )
            sys.exit(1)
        config = build_config_from_args(args)

    print("=" * 55)
    print("  Notion → Obsidian Migration Tool")
    print("=" * 55)
    print(f"  Export : {config['notion_export']}")
    print(f"  Vault  : {config['obsidian_vault']}")
    print(f"  Mode   : {config['database_mode']}")
    print("=" * 55)

    migrator = Migrator(config)
    try:
        result = migrator.run()
    except FileNotFoundError as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        logger.exception("Unexpected error during migration")
        print(f"\nUnexpected error: {exc}", file=sys.stderr)
        sys.exit(2)

    print()
    print("Migration complete!")
    print(f"  Pages      : {result.written_pages}")
    print(f"  Attachments: {result.written_attachments}")
    if result.errors:
        print(f"  Errors     : {len(result.errors)} (see Migration Report.md in vault)")
    print()


if __name__ == "__main__":
    main()

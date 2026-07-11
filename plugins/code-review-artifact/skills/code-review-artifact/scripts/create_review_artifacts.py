#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from prepare_review_output import (
    allocate_output_dir_locked,
    cleanup,
    default_output_root,
    exclusive_output_lock,
    mark_output_complete_locked,
    prepare_output_root,
    replace_private_text,
    slugify,
    write_private_text,
)
from render_review_html import build_html


RESERVED_FILENAMES = {".codex-review-artifact", "manifest.json"}


def safe_filename(value: str, suffix: str) -> str:
    name = slugify(value)
    if not name.endswith(suffix):
        name = f"{name}{suffix}"
    return name


def checked_filename(value: str | None, fallback: str, expected_suffix: str) -> str:
    filename = value or fallback
    if Path(filename).name != filename or filename in {".", ".."}:
        raise SystemExit(f"Unsafe artifact filename: {filename}")
    if filename.casefold() in RESERVED_FILENAMES:
        raise SystemExit(f"Reserved artifact filename: {filename}")
    if Path(filename).suffix.casefold() != expected_suffix:
        raise SystemExit(f"Artifact filename must end in {expected_suffix}: {filename}")
    return filename


def artifact_filenames(name: str, markdown_filename: str | None, html_filename: str | None) -> tuple[str, str]:
    markdown_candidate = markdown_filename or safe_filename(f"{name}-review", ".md")
    html_candidate = html_filename or safe_filename(f"{name}-review", ".html")
    if markdown_candidate.casefold() == html_candidate.casefold():
        raise SystemExit("Markdown and HTML artifact filenames must be distinct")
    markdown = checked_filename(
        markdown_candidate,
        markdown_candidate,
        ".md",
    )
    html_name = checked_filename(
        html_candidate,
        html_candidate,
        ".html",
    )
    return markdown, html_name


def main() -> None:
    parser = argparse.ArgumentParser(description="Create Markdown and HTML code-review artifacts from Markdown stdin.")
    parser.add_argument("--name", required=True, help="Human-readable review/ticket name")
    parser.add_argument("--root", type=Path, default=default_output_root())
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument(
        "--allow-workspace",
        action="store_true",
        help="Allow --root under --workspace; use only for explicitly requested repository-local artifacts",
    )
    parser.add_argument("--markdown-filename", help="Markdown filename; defaults to <name>-review.md")
    parser.add_argument("--html-filename", help="HTML filename; defaults to <name>-review.html")
    parser.add_argument("--retention-days", type=int, default=14)
    parser.add_argument(
        "--max-dirs",
        type=int,
        default=40,
        help="Keep at most this many marked review folders including the new one; negative disables the limit",
    )
    args = parser.parse_args()

    markdown_filename, html_filename = artifact_filenames(
        args.name,
        args.markdown_filename,
        args.html_filename,
    )
    markdown = sys.stdin.read()
    if not markdown.strip():
        raise SystemExit("No Markdown content received on stdin")

    root, workspace = prepare_output_root(
        args.root,
        args.workspace,
        max_dirs=args.max_dirs,
        allow_workspace=args.allow_workspace,
    )
    with exclusive_output_lock(root):
        output_dir = allocate_output_dir_locked(args.name, root)
        markdown_path = output_dir / markdown_filename
        html_path = output_dir / html_filename
        manifest = {
            "name": args.name,
            "workspace": str(workspace),
            "output_dir": str(output_dir),
            "markdown": str(markdown_path),
            "html": str(html_path),
            "cleanup_removed": [],
        }

        try:
            write_private_text(markdown_path, markdown)
            build_html(markdown_path, html_path, exclusive=True)
            write_private_text(
                output_dir / "manifest.json",
                json.dumps(manifest, indent=2) + "\n",
            )
            mark_output_complete_locked(output_dir)
        except BaseException:
            shutil.rmtree(output_dir, ignore_errors=True)
            raise

        removed = cleanup(
            root,
            retention_days=args.retention_days,
            max_dirs=args.max_dirs,
            protected_paths=frozenset({output_dir}),
        )
        manifest["cleanup_removed"] = removed
        replace_private_text(
            output_dir / "manifest.json",
            json.dumps(manifest, indent=2) + "\n",
        )
        print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    main()

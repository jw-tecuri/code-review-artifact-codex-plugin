#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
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
    write_private_bytes,
    write_private_text,
)
from render_review_html import build_html
from validate_review_artifacts import validate_artifacts


RESERVED_FILENAMES = {".codex-review-artifact", "manifest.json"}
SHA256_RE = re.compile(r"[0-9a-fA-F]{64}")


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


def read_markdown_input(
    markdown_file: Path | None,
    expected_sha256: str | None,
) -> tuple[bytes, str]:
    if markdown_file is not None:
        source = markdown_file.expanduser()
        if not source.is_file():
            raise SystemExit(f"Markdown source file does not exist: {source}")
        markdown_bytes = source.read_bytes()
        source_mode = "file"
    else:
        stream = getattr(sys.stdin, "buffer", sys.stdin)
        received = stream.read()
        markdown_bytes = received.encode("utf-8") if isinstance(received, str) else received
        source_mode = "stdin"

    if not markdown_bytes.strip():
        raise SystemExit("No Markdown content received")
    try:
        markdown_bytes.decode("utf-8")
    except UnicodeDecodeError as error:
        raise SystemExit(f"Markdown input must be valid UTF-8: {error}") from error

    digest = hashlib.sha256(markdown_bytes).hexdigest()
    if expected_sha256 is not None:
        if not SHA256_RE.fullmatch(expected_sha256):
            raise SystemExit("--expected-sha256 must contain exactly 64 hexadecimal characters")
        if digest != expected_sha256.casefold():
            raise SystemExit(
                "Markdown SHA-256 mismatch: "
                f"expected {expected_sha256.casefold()}, received {digest}"
            )
    return markdown_bytes, source_mode


def main() -> None:
    parser = argparse.ArgumentParser(description="Create verified Markdown and HTML code-review artifacts.")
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
    parser.add_argument(
        "--markdown-file",
        type=Path,
        help="Read byte-exact UTF-8 Markdown from this file instead of stdin",
    )
    parser.add_argument(
        "--expected-sha256",
        help="Reject input whose SHA-256 does not match this hexadecimal digest",
    )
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
    markdown_bytes, source_mode = read_markdown_input(
        args.markdown_file,
        args.expected_sha256,
    )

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
            write_private_bytes(markdown_path, markdown_bytes)
            build_html(markdown_path, html_path, exclusive=True)
            manifest["verification"] = validate_artifacts(
                markdown_path,
                html_path,
                expected_markdown_bytes=markdown_bytes,
                source_mode=source_mode,
            )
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

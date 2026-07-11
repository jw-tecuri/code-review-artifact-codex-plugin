#!/usr/bin/env python3
from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


MARKER = ".codex-review-artifact"
PENDING_MARKER = ".codex-review-artifact.pending"
DEFAULT_ROOT_NAME = "codex-review-artifacts"
PRIVATE_DIR_MODE = 0o700
PRIVATE_FILE_MODE = 0o600
LOCK_FILE_NAME = ".writer.lock"


def default_output_root() -> Path:
    return Path(tempfile.gettempdir()).resolve() / DEFAULT_ROOT_NAME


def slugify(value: str) -> str:
    chars = []
    previous_dash = False
    for char in value.lower():
        if char.isalnum():
            chars.append(char)
            previous_dash = False
        elif not previous_dash:
            chars.append("-")
            previous_dash = True
    slug = "".join(chars).strip("-")
    return slug or "review"


def is_relative_to(path: Path, maybe_parent: Path) -> bool:
    try:
        path.relative_to(maybe_parent)
        return True
    except ValueError:
        return False


def secure_directory(path: Path) -> None:
    if path.is_symlink():
        raise SystemExit(f"Refusing symlinked review artifact directory: {path}")
    path.mkdir(parents=True, exist_ok=True)
    stat_result = path.stat()
    if hasattr(os, "getuid") and stat_result.st_uid != os.getuid():
        raise SystemExit(f"Refusing review artifact directory owned by another user: {path}")
    path.chmod(PRIVATE_DIR_MODE)


def write_private_bytes(path: Path, content: bytes, *, exclusive: bool = True) -> None:
    flags = os.O_WRONLY | os.O_CREAT
    flags |= os.O_EXCL if exclusive else os.O_TRUNC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, PRIVATE_FILE_MODE)
    try:
        os.fchmod(fd, PRIVATE_FILE_MODE)
        file = os.fdopen(fd, "wb")
        fd = -1
        with file:
            file.write(content)
    except Exception:
        if exclusive:
            try:
                path.unlink()
            except OSError:
                pass
        raise
    finally:
        if fd >= 0:
            os.close(fd)


def write_private_text(path: Path, content: str, *, exclusive: bool = True) -> None:
    write_private_bytes(path, content.encode("utf-8"), exclusive=exclusive)


def replace_private_text(path: Path, content: str) -> None:
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        write_private_text(temporary, content)
        os.replace(temporary, path)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


@contextmanager
def exclusive_output_lock(root: Path) -> Iterator[Path]:
    lock_path = root / LOCK_FILE_NAME
    flags = os.O_RDWR | os.O_CREAT
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(lock_path, flags, PRIVATE_FILE_MODE)
    try:
        os.fchmod(fd, PRIVATE_FILE_MODE)
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield lock_path
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def cleanup(
    root: Path,
    *,
    retention_days: int,
    max_dirs: int,
    protected_paths: frozenset[Path] = frozenset(),
) -> list[str]:
    if not root.exists():
        return []
    now = datetime.now(timezone.utc).timestamp()
    retention_seconds = retention_days * 24 * 60 * 60
    candidates: list[tuple[float, Path]] = []
    removed: list[str] = []
    for child in root.iterdir():
        marker = child / MARKER
        pending_marker = child / PENDING_MARKER
        if child.is_symlink() or marker.is_symlink() or pending_marker.is_symlink():
            continue
        if child.is_dir() and pending_marker.is_file() and not marker.is_file():
            shutil.rmtree(child)
            removed.append(str(child))
            continue
        if child.is_dir() and marker.is_file():
            if pending_marker.is_file():
                pending_marker.unlink()
            candidates.append((child.stat().st_mtime, child))

    for mtime, child in sorted(candidates):
        if (
            child not in protected_paths
            and retention_days >= 0
            and now - mtime > retention_seconds
        ):
            shutil.rmtree(child)
            removed.append(str(child))

    remaining = [(child.stat().st_mtime, child) for _, child in candidates if child.exists()]
    if max_dirs >= 0 and len(remaining) > max_dirs:
        removable = [item for item in sorted(remaining) if item[1] not in protected_paths]
        for _, child in removable[: len(remaining) - max_dirs]:
            shutil.rmtree(child)
            removed.append(str(child))
    return removed


def prepare_output_root(
    root: Path,
    workspace: Path,
    *,
    max_dirs: int,
    allow_workspace: bool,
) -> tuple[Path, Path]:
    root = root.expanduser()
    if root.is_symlink():
        raise SystemExit(f"Refusing symlinked review artifact root: {root}")
    root = root.resolve()
    workspace = workspace.expanduser().resolve()
    inside_workspace = is_relative_to(root, workspace)
    if inside_workspace and not allow_workspace:
        raise SystemExit(f"Refusing to create review artifacts inside workspace: {root}")
    if is_relative_to(workspace, root):
        raise SystemExit(f"Refusing review artifact root that contains the workspace: {root}")
    if max_dirs == 0:
        raise SystemExit("--max-dirs must be positive or negative to disable the directory limit")

    secure_directory(root)
    return root, workspace


def allocate_output_dir_locked(name: str, root: Path) -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    output_dir = root / f"{slugify(name)}-{timestamp}-{uuid.uuid4().hex[:8]}"
    output_dir.mkdir(mode=PRIVATE_DIR_MODE, parents=False)
    output_dir.chmod(PRIVATE_DIR_MODE)
    try:
        write_private_text(
            output_dir / PENDING_MARKER,
            "incomplete code-review-artifact output\n",
        )
    except BaseException:
        shutil.rmtree(output_dir, ignore_errors=True)
        raise
    return output_dir


def mark_output_complete_locked(output_dir: Path) -> None:
    write_private_text(output_dir / MARKER, "created by code-review-artifact skill\n")
    try:
        (output_dir / PENDING_MARKER).unlink()
    except FileNotFoundError:
        pass


def complete_output_dir_locked(
    output_dir: Path,
    root: Path,
    retention_days: int,
    max_dirs: int,
) -> list[str]:
    mark_output_complete_locked(output_dir)
    return cleanup(
        root,
        retention_days=retention_days,
        max_dirs=max_dirs,
        protected_paths=frozenset({output_dir}),
    )


def create_output_dir_locked(
    name: str,
    root: Path,
    retention_days: int,
    max_dirs: int,
) -> tuple[Path, list[str]]:
    output_dir = allocate_output_dir_locked(name, root)
    try:
        removed = complete_output_dir_locked(
            output_dir,
            root,
            retention_days,
            max_dirs,
        )
    except BaseException:
        if not (output_dir / MARKER).exists():
            shutil.rmtree(output_dir, ignore_errors=True)
        raise
    return output_dir, removed


def create_output_dir(
    name: str,
    root: Path,
    workspace: Path,
    retention_days: int,
    max_dirs: int,
    allow_workspace: bool = False,
) -> tuple[Path, list[str]]:
    root, _ = prepare_output_root(
        root,
        workspace,
        max_dirs=max_dirs,
        allow_workspace=allow_workspace,
    )
    with exclusive_output_lock(root):
        return create_output_dir_locked(name, root, retention_days, max_dirs)


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a temp output folder for code-review artifacts.")
    parser.add_argument("--name", default="review", help="Human-readable review/ticket name used in the folder name")
    parser.add_argument("--root", type=Path, default=default_output_root())
    parser.add_argument("--workspace", type=Path, default=Path.cwd(), help="Workspace path that output must stay outside of")
    parser.add_argument(
        "--allow-workspace",
        action="store_true",
        help="Allow output under --workspace; use only when the user explicitly requested repository-local artifacts",
    )
    parser.add_argument("--retention-days", type=int, default=14, help="Remove marked review folders older than this many days")
    parser.add_argument(
        "--max-dirs",
        type=int,
        default=40,
        help="Keep at most this many marked review folders including the new one; negative disables the limit",
    )
    parser.add_argument("--json", action="store_true", help="Print JSON instead of only the output directory path")
    args = parser.parse_args()

    root, workspace = prepare_output_root(
        args.root,
        args.workspace,
        max_dirs=args.max_dirs,
        allow_workspace=args.allow_workspace,
    )
    with exclusive_output_lock(root):
        output_dir = allocate_output_dir_locked(args.name, root)
        manifest = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "name": args.name,
            "workspace": str(workspace),
            "output_dir": str(output_dir),
            "cleanup_removed": [],
        }
        try:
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

        if args.json:
            print(json.dumps(manifest, indent=2), flush=True)
        else:
            print(output_dir, flush=True)


if __name__ == "__main__":
    main()

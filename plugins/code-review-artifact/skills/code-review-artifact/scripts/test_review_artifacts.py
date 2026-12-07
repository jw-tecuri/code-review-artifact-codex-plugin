#!/usr/bin/env python3
"""End-to-end and safety tests for code-review artifact creation."""

from __future__ import annotations

import json
import fcntl
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import time
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

import create_review_artifacts
from create_review_artifacts import artifact_filenames
from prepare_review_output import (
    LOCK_FILE_NAME,
    MARKER,
    PENDING_MARKER,
    allocate_output_dir_locked,
    create_output_dir,
    default_output_root,
    replace_private_text,
    write_private_text,
)


SCRIPT_DIR = Path(__file__).resolve().parent
CREATE_SCRIPT = SCRIPT_DIR / "create_review_artifacts.py"
SKILL_FILE = SCRIPT_DIR.parent / "SKILL.md"


class CodeBlockExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_pre = False
        self.in_code = False
        self.blocks: list[str] = []
        self.current: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "pre":
            self.in_pre = True
        elif tag == "code" and self.in_pre:
            self.in_code = True
            self.current = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "code" and self.in_code:
            self.blocks.append("".join(self.current))
            self.in_code = False
        elif tag == "pre":
            self.in_pre = False

    def handle_data(self, data: str) -> None:
        if self.in_code:
            self.current.append(data)


class TagBalanceParser(HTMLParser):
    VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in self.VOID_TAGS:
            self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if not self.stack or self.stack[-1] != tag:
            raise AssertionError(f"Unexpected closing tag {tag}; stack={self.stack}")
        self.stack.pop()


class ArtifactFilenameTests(unittest.TestCase):
    def test_skill_invokes_its_bundled_writer_portably(self) -> None:
        skill = SKILL_FILE.read_text(encoding="utf-8")

        self.assertIn("python3 <skill_dir>/scripts/create_review_artifacts.py", skill)
        self.assertNotIn("/Users/", skill)

    def test_skill_orders_findings_before_fix_sequence_and_uses_professional_label(self) -> None:
        skill = SKILL_FILE.read_text(encoding="utf-8")

        findings = skill.index("## 3. Befunde (nach Handlungsbedarf sortiert)")
        recommended_actions = skill.index("## 4. Empfohlene Maßnahmen")
        self.assertLess(findings, recommended_actions)
        self.assertNotIn("Empfohlene Reihenfolge der Korrekturen", skill)
        self.assertIn("**Technischer Kontext:** (optional)", skill)
        self.assertNotIn("Lernhinweis", skill)

    def test_default_and_valid_custom_filenames(self) -> None:
        self.assertEqual(
            artifact_filenames("RV 123", None, None),
            ("rv-123-review.md", "rv-123-review.html"),
        )
        self.assertEqual(
            artifact_filenames("ignored", "custom.MD", "custom.HTML"),
            ("custom.MD", "custom.HTML"),
        )

    def test_rejects_unsafe_wrong_reserved_and_duplicate_names(self) -> None:
        cases = [
            ("../review.md", "review.html"),
            ("review.txt", "review.html"),
            ("review.md", "review.txt"),
            ("manifest.json", "review.html"),
            ("review.md", ".codex-review-artifact"),
            ("same.md", "SAME.MD"),
        ]

        for markdown, html in cases:
            with self.subTest(markdown=markdown, html=html):
                with self.assertRaises(SystemExit):
                    artifact_filenames("review", markdown, html)

    def test_invalid_cli_arguments_leave_no_output_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(CREATE_SCRIPT),
                    "--name",
                    "invalid",
                    "--root",
                    str(root),
                    "--workspace",
                    str(workspace),
                    "--markdown-filename",
                    "invalid.txt",
                ],
                input="# Review\n",
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(root.exists())

    def test_markdown_file_input_is_byte_exact_and_hash_guarded(self) -> None:
        markdown_bytes = (
            "# File-backed review\r\n\r\nGrüße → byte exact\r\n".encode("utf-8")
        )
        digest = hashlib.sha256(markdown_bytes).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            source = base / "source.md"
            source.write_bytes(markdown_bytes)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()
            command = [
                sys.executable,
                "-B",
                str(CREATE_SCRIPT),
                "--name",
                "file-backed",
                "--root",
                str(root),
                "--workspace",
                str(workspace),
                "--markdown-file",
                str(source),
                "--expected-sha256",
                digest,
            ]

            result = subprocess.run(command, text=True, capture_output=True, check=True)
            manifest = json.loads(result.stdout)

            self.assertEqual(Path(manifest["markdown"]).read_bytes(), markdown_bytes)
            self.assertEqual(manifest["verification"]["source_mode"], "file")
            self.assertEqual(manifest["verification"]["markdown_bytes"], len(markdown_bytes))
            self.assertEqual(manifest["verification"]["markdown_sha256"], digest)
            self.assertTrue(manifest["verification"]["markdown_exact"])

            mismatch = subprocess.run(
                [*command[:-1], "0" * 64],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertNotEqual(mismatch.returncode, 0)
            self.assertIn("SHA-256 mismatch", mismatch.stderr)


class RetentionTests(unittest.TestCase):
    def test_default_root_uses_python_system_temp_directory(self) -> None:
        with mock.patch(
            "prepare_review_output.tempfile.gettempdir",
            return_value="/chosen/system-temp",
        ):
            self.assertEqual(
                default_output_root(),
                Path("/chosen/system-temp/codex-review-artifacts"),
            )

    def create_many(self, root: Path, workspace: Path, count: int, max_dirs: int) -> None:
        for index in range(count):
            create_output_dir(f"review-{index}", root, workspace, 14, max_dirs)

    def marked_directories(self, root: Path) -> list[Path]:
        return [path for path in root.iterdir() if path.is_dir() and (path / MARKER).exists()]

    def test_positive_limits_include_the_new_directory(self) -> None:
        for max_dirs in [1, 2, 40]:
            with self.subTest(max_dirs=max_dirs), tempfile.TemporaryDirectory() as temp:
                base = Path(temp)
                root = base / "artifacts"
                workspace = base / "workspace"
                workspace.mkdir()
                self.create_many(root, workspace, max_dirs + 2, max_dirs)
                self.assertEqual(len(self.marked_directories(root)), max_dirs)

    def test_negative_limit_is_unlimited(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()
            self.create_many(root, workspace, 4, -1)
            self.assertEqual(len(self.marked_directories(root)), 4)

    def test_zero_limit_is_rejected_before_root_creation(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()
            with self.assertRaises(SystemExit):
                create_output_dir("review", root, workspace, 14, 0)
            self.assertFalse(root.exists())

    def test_stale_marked_directories_are_removed_and_unmarked_are_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()
            root.mkdir()
            stale = root / "stale"
            stale.mkdir()
            (stale / MARKER).write_text("marker\n", encoding="utf-8")
            unmarked = root / "unmarked"
            unmarked.mkdir()
            old = time.time() - 15 * 24 * 60 * 60
            os.utime(stale, (old, old))
            os.utime(unmarked, (old, old))

            create_output_dir("fresh", root, workspace, 14, 10)

            self.assertFalse(stale.exists())
            self.assertTrue(unmarked.exists())

    def test_root_output_and_marker_permissions_are_private(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()

            output_dir, _ = create_output_dir("private", root, workspace, 14, 10)

            self.assertEqual(root.stat().st_mode & 0o777, 0o700)
            self.assertEqual(output_dir.stat().st_mode & 0o777, 0o700)
            self.assertEqual((output_dir / MARKER).stat().st_mode & 0o777, 0o600)
            self.assertFalse((output_dir / PENDING_MARKER).exists())
            self.assertEqual((root / LOCK_FILE_NAME).stat().st_mode & 0o777, 0o600)

    def test_next_successful_creation_removes_abandoned_pending_output(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()
            root.mkdir(mode=0o700)
            abandoned = allocate_output_dir_locked("abandoned", root.resolve())

            current, removed = create_output_dir("current", root, workspace, 14, 10)

            self.assertFalse(abandoned.exists())
            self.assertIn(str(abandoned), removed)
            self.assertTrue((current / MARKER).is_file())
            self.assertFalse((current / PENDING_MARKER).exists())

    def test_private_writer_refuses_symlink_targets(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            target = base / "target"
            target.write_text("unchanged", encoding="utf-8")
            link = base / "artifact.md"
            link.symlink_to(target)

            with self.assertRaises(OSError):
                write_private_text(link, "secret")

            self.assertEqual(target.read_text(encoding="utf-8"), "unchanged")

    def test_atomic_private_replacement_preserves_original_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            target = base / "manifest.json"
            target.write_text("original", encoding="utf-8")

            with (
                mock.patch(
                    "prepare_review_output.os.replace",
                    side_effect=OSError("replace failed"),
                ),
                self.assertRaisesRegex(OSError, "replace failed"),
            ):
                replace_private_text(target, "updated")

            self.assertEqual(target.read_text(encoding="utf-8"), "original")
            self.assertEqual(list(base.iterdir()), [target])

    def test_symlinked_root_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            target = base / "target"
            target.mkdir()
            root_link = base / "root-link"
            root_link.symlink_to(target, target_is_directory=True)
            workspace = base / "workspace"
            workspace.mkdir()

            with self.assertRaises(SystemExit):
                create_output_dir("unsafe", root_link, workspace, 14, 10)

            self.assertEqual(list(target.iterdir()), [])

    def test_workspace_output_requires_explicit_opt_in(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            workspace = Path(temp) / "workspace"
            workspace.mkdir()
            root = workspace / "review-artifacts"

            with self.assertRaises(SystemExit):
                create_output_dir("local", root, workspace, 14, 10)

            output_dir, _ = create_output_dir(
                "local",
                root,
                workspace,
                14,
                10,
                allow_workspace=True,
            )

            self.assertTrue(output_dir.is_dir())
            self.assertTrue((output_dir / MARKER).is_file())
            self.assertEqual(root.stat().st_mode & 0o777, 0o700)
            self.assertEqual(output_dir.stat().st_mode & 0o777, 0o700)

    def test_cli_waits_for_the_output_lock_before_writing(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            root.mkdir(mode=0o700)
            workspace = base / "workspace"
            workspace.mkdir()
            lock_path = root / LOCK_FILE_NAME
            lock_fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
            process: subprocess.Popen[str] | None = None
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX)
                process = subprocess.Popen(
                    [
                        sys.executable,
                        "-B",
                        str(CREATE_SCRIPT),
                        "--name",
                        "locked",
                        "--root",
                        str(root),
                        "--workspace",
                        str(workspace),
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                assert process.stdin is not None
                process.stdin.write("# Locked review\n")
                process.stdin.close()
                process.stdin = None
                time.sleep(0.2)

                self.assertIsNone(process.poll())
                self.assertEqual([path.name for path in root.iterdir()], [LOCK_FILE_NAME])
            finally:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
                os.close(lock_fd)

            assert process is not None
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 0, stderr)
            manifest = json.loads(stdout)
            self.assertTrue(Path(manifest["html"]).is_file())

    def test_root_containing_workspace_is_rejected_without_permission_changes(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            workspace = root / "workspace"
            workspace.mkdir()
            original_mode = root.stat().st_mode & 0o777

            with self.assertRaises(SystemExit):
                create_output_dir("unsafe-parent", root, workspace, 14, 10)

            self.assertEqual(root.stat().st_mode & 0o777, original_mode)

    def test_cleanup_ignores_symlinked_artifact_directories(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            root.mkdir()
            external = base / "external"
            external.mkdir()
            (external / MARKER).write_text("external\n", encoding="utf-8")
            (root / "linked").symlink_to(external, target_is_directory=True)
            workspace = base / "workspace"
            workspace.mkdir()

            create_output_dir("safe", root, workspace, 14, 10)

            self.assertTrue(external.exists())
            self.assertEqual((external / MARKER).read_text(encoding="utf-8"), "external\n")


class EndToEndTests(unittest.TestCase):
    def test_critical_severity_cannot_be_downgraded_to_optional_approval(self) -> None:
        markdown = """# Review – Contradictory finding

**Verdict:** Approved

---

## Validation status

| Check | Status | Outcome |
| --- | --- | --- |
| `pytest` | Passed | 42 passed |

## Findings

### Finding 1: Critical but optional

**Action required:** Optional
**Severity:** Critical

This metadata is contradictory.
"""
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(CREATE_SCRIPT),
                    "--name",
                    "critical-optional",
                    "--root",
                    str(root),
                    "--workspace",
                    str(workspace),
                ],
                input=markdown,
                text=True,
                capture_output=True,
                check=True,
            )
            html_text = Path(json.loads(result.stdout)["html"]).read_text(encoding="utf-8")

            self.assertIn('class="verdict changes">Changes requested</div>', html_text)
            self.assertIn('class="finding severity-critical action-optional"', html_text)

    def test_failed_generation_preserves_previous_artifact_and_removes_partial_output(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()
            command = [
                sys.executable,
                "-B",
                str(CREATE_SCRIPT),
                "--name",
                "valid",
                "--root",
                str(root),
                "--workspace",
                str(workspace),
                "--max-dirs",
                "1",
            ]
            first = subprocess.run(
                command,
                input="# Valid review\n",
                text=True,
                capture_output=True,
                check=True,
            )
            first_dir = Path(json.loads(first.stdout)["output_dir"])

            broken_argv = [
                str(CREATE_SCRIPT),
                "--name",
                "broken",
                "--root",
                str(root),
                "--workspace",
                str(workspace),
                "--max-dirs",
                "1",
            ]
            with (
                mock.patch.object(sys, "argv", broken_argv),
                mock.patch.object(sys, "stdin", io.StringIO("# Broken review\n")),
                mock.patch.object(
                    create_review_artifacts,
                    "build_html",
                    side_effect=RuntimeError("render failed"),
                ),
                self.assertRaisesRegex(RuntimeError, "render failed"),
            ):
                create_review_artifacts.main()

            self.assertTrue(first_dir.is_dir())
            self.assertEqual(
                [path.resolve() for path in root.iterdir() if path.is_dir()],
                [first_dir.resolve()],
            )

    def test_failed_validation_prevents_derived_approval(self) -> None:
        markdown = """# Code-Review: AUDIT-FAIL – Fehlgeschlagene Validierung

**Branch:** `audit/fail`

---

## Validierungsstatus

| Prüfung | Status | Ergebnis |
| --- | --- | --- |
| `npm test` | Fehlgeschlagen | 1 Test fehlgeschlagen |

---

## Fazit

Die Validierung ist fehlgeschlagen.
"""
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(CREATE_SCRIPT),
                    "--name",
                    "failed-validation-verdict",
                    "--root",
                    str(root),
                    "--workspace",
                    str(workspace),
                ],
                input=markdown,
                text=True,
                capture_output=True,
                check=True,
            )
            html_text = Path(json.loads(result.stdout)["html"]).read_text(encoding="utf-8")

            self.assertIn('class="verdict changes">Änderungen erforderlich</div>', html_text)
            self.assertIn('class="validation-badge validation-fail">Fehlgeschlagen</span>', html_text)
            self.assertIn('<span class="metric-label">Befunde: Vor Merge</span>', html_text)

            explicit_markdown = markdown.replace(
                "**Branch:** `audit/fail`",
                "**Branch:** `audit/fail`\n**Urteil:** Freigegeben",
            )
            explicit_result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(CREATE_SCRIPT),
                    "--name",
                    "explicit-validation-verdict",
                    "--root",
                    str(root),
                    "--workspace",
                    str(workspace),
                ],
                input=explicit_markdown,
                text=True,
                capture_output=True,
                check=True,
            )
            explicit_html = Path(json.loads(explicit_result.stdout)["html"]).read_text(encoding="utf-8")
            self.assertIn('class="verdict changes">Änderungen erforderlich</div>', explicit_html)

    def test_legacy_teststand_becomes_structured_validation_without_duplication(self) -> None:
        teststand = (
            "npx playwright test --list: 31 Tests erkannt; npm run lint: erfolgreich; "
            "npm run build: erfolgreich mit bestehender Budgetwarnung; TypeScript-Check: erfolgreich; "
            "npm test: SUCCESS, anschließend blieb der Prozess offen und wurde beendet; "
            "echter E2E nicht ausgeführt, da Backend fehlt; git diff --check: fehlgeschlagen."
        )
        markdown = f"""# Code-Review: RV-1228 – Playwright-E2E für Policennotizen

**Branch:** `RV-1228`
**Teststand:** {teststand}
**Verdict:** Changes requested

---

## Summary

Legacy report.
"""
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(CREATE_SCRIPT),
                    "--name",
                    "legacy-validation",
                    "--root",
                    str(root),
                    "--workspace",
                    str(workspace),
                ],
                input=markdown,
                text=True,
                capture_output=True,
                check=True,
            )
            html_text = Path(json.loads(result.stdout)["html"]).read_text(encoding="utf-8")

            self.assertIn('<h1>Code-Review: RV-1228</h1>', html_text)
            self.assertIn('<p class="subtitle">Playwright-E2E für Policennotizen</p>', html_text)
            self.assertEqual(html_text.count('class="validation-badge '), 7)
            self.assertNotIn('<div class="meta-label">Teststand</div>', html_text)
            self.assertNotIn("Reviewboard", html_text)

    def test_explicit_workspace_output_is_supported_end_to_end(self) -> None:
        markdown = "# Review - Local artifact\n\n## Summary\n\nRepository-local output requested.\n"
        with tempfile.TemporaryDirectory() as temp:
            workspace = Path(temp) / "workspace"
            workspace.mkdir()
            root = workspace / "review-artifacts"
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(CREATE_SCRIPT),
                    "--name",
                    "local",
                    "--root",
                    str(root),
                    "--workspace",
                    str(workspace),
                    "--allow-workspace",
                ],
                input=markdown,
                text=True,
                capture_output=True,
                check=True,
            )
            manifest = json.loads(result.stdout)

            self.assertTrue(Path(manifest["markdown"]).is_relative_to(root.resolve()))
            self.assertTrue(Path(manifest["html"]).is_relative_to(root.resolve()))
            self.assertEqual(Path(manifest["markdown"]).read_text(encoding="utf-8"), markdown)

    def test_creation_produces_distinct_self_contained_faithful_artifacts(self) -> None:
        code = 'const symbol = "→ — − …\u00a0Grüße";'
        markdown = f"""# Code Review - Unicode fidelity

**Branch:** `feature/unicode`
**Datum:** 2026-07-10

---

## Summary

Keep → — − … and\u00a0spacing exactly.

```typescript
{code}
```
"""
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(CREATE_SCRIPT),
                    "--name",
                    "end-to-end",
                    "--root",
                    str(root),
                    "--workspace",
                    str(workspace),
                ],
                input=markdown,
                text=True,
                capture_output=True,
                check=True,
            )
            manifest = json.loads(result.stdout)
            markdown_path = Path(manifest["markdown"])
            html_path = Path(manifest["html"])
            html_text = html_path.read_text(encoding="utf-8")

            self.assertNotEqual(markdown_path, html_path)
            self.assertEqual(markdown_path.read_text(encoding="utf-8"), markdown)
            self.assertTrue(html_path.exists())
            self.assertEqual(json.loads((html_path.parent / "manifest.json").read_text()), manifest)
            self.assertIn("color-scheme: light dark", html_text)
            self.assertIn("@media (prefers-color-scheme: dark)", html_text)
            self.assertIn("@media (prefers-reduced-motion: reduce)", html_text)
            self.assertIn("@media print", html_text)
            self.assertIn('http-equiv="Content-Security-Policy"', html_text)
            self.assertNotIn("<script", html_text.lower())
            self.assertNotIn("<link", html_text.lower())
            self.assertNotIn("@import", html_text.lower())
            self.assertNotIn("url(", html_text.lower())
            self.assertIn("Keep → — − … and\u00a0spacing exactly.", html_text)

            parser = CodeBlockExtractor()
            parser.feed(html_text)
            parser.close()
            self.assertEqual(parser.blocks, [code])

            structure = TagBalanceParser()
            structure.feed(html_text)
            structure.close()
            self.assertEqual(structure.stack, [])

            self.assertEqual(markdown_path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(html_path.stat().st_mode & 0o777, 0o600)
            self.assertEqual((html_path.parent / "manifest.json").stat().st_mode & 0o777, 0o600)

    def test_dashboard_derives_metrics_validation_and_script_free_findings(self) -> None:
        markdown = """# Code Review: feature/secure-profile – Secure profile API

**Branch:** `feature/secure-profile`
**Bereich:** `customer-api`
**Verdict:** Changes requested
**Files reviewed:** 18
**Datum:** 2026-07-11

---

## Validierungsstatus

| Prüfung | Ergebnis | Status |
| --- | --- | --- |
| `npm test` | 142 Tests bestanden | Erfolgreich |
| Integration tests | 10 passed, 1 assertion mismatch | Fehlgeschlagen |
| `git diff | sed` | Ausgabe enthält A \\| B | Erfolgreich |
| `git diff --check` | Keine Whitespace-Fehler | Erfolgreich |
| Notiz-E2E | Backend auf localhost:8080 nicht erreichbar; Umgebungsblocker | Nicht ausgeführt |

---

## 1. Summary

The change needs one security fix.

## 2. Findings

### Befund 1: Ownership check missing

**Handlungsbedarf:** Vor Merge
**Severity:** Critical
**ID:** SEC-001
**File:** `src/api/customer.ts:42-49`
**Category:** Security
**Confidence:** High

**Description:**

Authenticated users can cross account boundaries.

### Befund 2: Extract mapper

**Handlungsbedarf:** Optional
**Severity:** Low
**ID:** MAINT-002

**Recommendation:**

Extract the repeated mapping.
"""
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(CREATE_SCRIPT),
                    "--name",
                    "dashboard",
                    "--root",
                    str(root),
                    "--workspace",
                    str(workspace),
                ],
                input=markdown,
                text=True,
                capture_output=True,
                check=True,
            )
            html_path = Path(json.loads(result.stdout)["html"])
            html_text = html_path.read_text(encoding="utf-8")

            self.assertIn('class="document"', html_text)
            self.assertIn('<html lang="de">', html_text)
            self.assertIn('<h1>Code Review: feature/secure-profile</h1>', html_text)
            self.assertIn('<p class="subtitle">Secure profile API</p>', html_text)
            self.assertNotIn('class="report-sidebar"', html_text)
            self.assertNotIn("Reviewboard", html_text)
            self.assertIn('class="verdict changes">Changes requested', html_text)
            self.assertIn('<div class="metric-value">1</div>', html_text)
            self.assertIn('<div class="metric-value">18</div>', html_text)
            self.assertIn('class="validation-panel"', html_text)
            self.assertIn('<h2 id="validation-status-title">Validierungsstatus</h2>', html_text)
            self.assertIn('<th>Prüfung</th><th>Ergebnis</th><th>Status</th>', html_text)
            self.assertIn('<code>git diff | sed</code>', html_text)
            self.assertIn('Ausgabe enthält A | B', html_text)
            self.assertIn(
                '10 passed, 1 assertion mismatch</td>'
                '<td data-label="Status"><span class="validation-badge validation-fail">Fehlgeschlagen</span>',
                html_text,
            )
            self.assertIn(
                '<code>git diff --check</code></td><td data-label="Ergebnis">Keine Whitespace-Fehler</td>'
                '<td data-label="Status"><span class="validation-badge validation-pass">Erfolgreich</span>',
                html_text,
            )
            self.assertIn(
                '<td data-label="Prüfung">Notiz-E2E</td><td data-label="Ergebnis">'
                'Backend auf localhost:8080 nicht erreichbar; Umgebungsblocker</td>'
                '<td data-label="Status"><span class="validation-badge validation-skipped">Nicht ausgeführt</span>',
                html_text,
            )
            self.assertIn('<section class="metrics" aria-label="Review-Kennzahlen">', html_text)
            self.assertNotIn('<div class="meta-label">Teststand</div>', html_text)
            self.assertNotIn('<section class="section" id="validation-status">', html_text)
            self.assertIn('class="finding severity-critical action-before-merge"', html_text)
            self.assertIn('class="finding severity-suggestion action-optional"', html_text)
            self.assertIn('class="action-badge action-before-merge">Vor Merge</span>', html_text)
            self.assertIn('<span class="metric-label">Befunde: Vor Merge</span>', html_text)
            self.assertIn('<span class="metric-label">Dateien geprüft</span>', html_text)
            self.assertIn('<span class="finding-id">SEC-001</span>', html_text)
            self.assertNotIn("<script", html_text.lower())
            self.assertNotIn("onclick=", html_text.lower())

    def test_existing_rv_review_renders_as_is_with_severity_and_file_links(self) -> None:
        markdown = """# Code-Review: PR 42 / demo

## Findings

### [Kritisch] F1 – Gegenprobe

**Ort:** [src/app.py:42](/tmp/src/app.py:42) ·
[Bitbucket](https://bitbucket.org/example/demo/src/abc/src/app.py#lines-42)
**Problem:** Die Prüfung fehlt.

![Screenshot](data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a0uQAAAAASUVORK5CYII=)

![Remote](https://example.com/image.png)

```json
{"count": 42}
```

```markdown
**Ort:** Example text, not finding metadata
```

```jsonc
// comment
{"count": 42}
```

### [Niedrig] F2 – Ausgabe

**Ort:** `src/app.py:50`

### A plain finding heading

A finding by section context.

## Nicht geprüft

### [High] Another finding without an ID

A finding by severity heading.

```markdown
### [Hoch] F3 – Beispiel, kein Befund
```

### [Draft] Other heading
"""
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            source = base / "existing.md"
            source.write_bytes(markdown.encode("utf-8"))
            result = subprocess.run(
                [
                    sys.executable, "-B", str(CREATE_SCRIPT),
                    "--name", "rv-42", "--workspace", str(base / "workspace"),
                    "--root", str(base / "artifacts"), "--markdown-file", str(source),
                ],
                text=True, capture_output=True, check=True,
            )
            manifest = json.loads(result.stdout)
            self.assertTrue(manifest["verification"]["html_valid"])
            self.assertEqual(manifest["verification"]["findings"], 4)
            self.assertEqual(manifest["verification"]["severity_critical_or_high"], 2)
            self.assertEqual(manifest["verification"]["code_blocks"], 4)
            self.assertEqual(manifest["verification"]["scripts"], 0)
            self.assertEqual(manifest["verification"]["external_dependencies"], 0)
            self.assertEqual(Path(manifest["markdown"]).read_bytes(), source.read_bytes())
            html_text = Path(manifest["html"]).read_text(encoding="utf-8")
            self.assertIn('class="finding severity-critical"', html_text)
            self.assertIn('class="finding severity-suggestion"', html_text)
            self.assertIn('href="/tmp/src/app.py:42"', html_text)
            self.assertIn('href="https://bitbucket.org/example/demo/src/abc/src/app.py#lines-42"', html_text)
            self.assertIn("**Ort:** Example text, not finding metadata", html_text)
            self.assertIn("<strong>Problem:</strong> Die Prüfung fehlt.", html_text)
            self.assertIn('<img class="review-image" alt="Screenshot" src="data:image/png;base64,', html_text)
            self.assertNotIn('src="https://example.com/image.png"', html_text)
            self.assertEqual(html_text.count('<span class="tok-number">42</span>'), 2)
            self.assertIn('<span class="tok-comment">// comment</span>', html_text)

    def test_exports_titleless_chat_review_with_bulleted_validation(self) -> None:
        markdown = """## Findings

### Input is ignored

Edit the value before saving.

## Validation

- Unit tests: passed
- Integration tests: not run
"""
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            result = subprocess.run(
                [sys.executable, "-B", str(CREATE_SCRIPT), "--name", "chat",
                 "--root", str(root / "artifacts"), "--workspace", str(root / "workspace")],
                input=markdown, text=True, capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads(result.stdout)
            self.assertEqual(manifest["verification"]["findings"], 1)
            self.assertEqual(manifest["verification"]["validation_rows"], 2)
            self.assertEqual(Path(manifest["markdown"]).read_text(), markdown)

    def test_dashboard_derives_file_count_when_metadata_is_absent(self) -> None:
        markdown = """# Code Review - Derived scope

**Branch:** `feature/derived`

---

## Change

### Affected files

| Status | File |
| --- | --- |
| changed | `a.ts` |
| added | `b.ts` |
"""
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "artifacts"
            workspace = base / "workspace"
            workspace.mkdir()
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(CREATE_SCRIPT),
                    "--name",
                    "derived",
                    "--root",
                    str(root),
                    "--workspace",
                    str(workspace),
                ],
                input=markdown,
                text=True,
                capture_output=True,
                check=True,
            )
            html_text = Path(json.loads(result.stdout)["html"]).read_text(encoding="utf-8")

            self.assertIn('<html lang="en">', html_text)
            self.assertIn('<span class="metric-label">Blocking findings</span>', html_text)
            self.assertIn('<div class="metric-value">2</div>', html_text)
            self.assertIn("Derived from affected files", html_text)
            self.assertIn('<details class="affected-files" id="affected-files">', html_text)
            self.assertIn("2 files", html_text)
            self.assertNotIn('<details class="affected-files" id="affected-files" open', html_text)


if __name__ == "__main__":
    unittest.main()

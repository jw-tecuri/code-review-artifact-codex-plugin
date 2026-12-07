#!/usr/bin/env python3
"""Regression tests for semantic artifact validation."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from render_review_html import build_html
from validate_review_artifacts import (
    ArtifactValidationError,
    validate_artifacts,
    validate_manifest,
)


REVIEW_MARKDOWN = """# Review – Semantic validation

**Language:** en

---

## Validation status

| Check | Status | Outcome |
| --- | --- | --- |
| `pytest` | Passed | 4 passed, 0 failed |

## Findings

### Finding 1: Preserve semantic markers

**Action required:** Before merge
**Severity:** High

**Relevant code:**

```python
def ready() -> bool:
    return True
```
"""
VALIDATE_SCRIPT = Path(__file__).resolve().parent / "validate_review_artifacts.py"


class ReviewArtifactValidatorTests(unittest.TestCase):
    def create_artifacts(self, root: Path) -> tuple[Path, Path, bytes]:
        markdown_bytes = REVIEW_MARKDOWN.encode("utf-8")
        markdown_path = root / "review.md"
        html_path = root / "review.html"
        markdown_path.write_bytes(markdown_bytes)
        build_html(markdown_path, html_path)
        return markdown_path, html_path, markdown_bytes

    def test_validates_semantics_and_code_fidelity(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            markdown_path, html_path, markdown_bytes = self.create_artifacts(Path(temp))

            result = validate_artifacts(
                markdown_path,
                html_path,
                expected_markdown_bytes=markdown_bytes,
                source_mode="file",
            )

            self.assertTrue(result["markdown_exact"])
            self.assertTrue(result["html_valid"])
            self.assertEqual(result["findings"], 1)
            self.assertEqual(result["action_before_merge"], 1)
            self.assertEqual(result["severity_critical_or_high"], 1)
            self.assertEqual(result["validation_rows"], 1)
            self.assertEqual(result["code_blocks"], 1)
            self.assertEqual(result["scripts"], 0)
            self.assertEqual(result["external_dependencies"], 0)

    def test_class_order_does_not_affect_semantic_counts(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            markdown_path, html_path, markdown_bytes = self.create_artifacts(Path(temp))
            html = html_path.read_text(encoding="utf-8")
            html = html.replace(
                'class="finding severity-high action-before-merge"',
                'class="action-before-merge finding severity-high"',
            )
            html_path.write_text(html, encoding="utf-8")

            result = validate_artifacts(
                markdown_path,
                html_path,
                expected_markdown_bytes=markdown_bytes,
            )

            self.assertEqual(result["findings"], 1)
            self.assertEqual(result["action_before_merge"], 1)

    def test_rejects_scripts_external_dependencies_and_code_drift(self) -> None:
        mutations = {
            "script": ("</body>", "<script>alert(1)</script></body>"),
            "external dependency": ("</head>", '<link href="remote.css"></head>'),
            "remote resource attribute": ("</body>", '<img src="https://example.com/pixel.png"></body>'),
            "non-raster data image": ("</body>", '<img src="data:image/svg+xml;base64,PHN2Zy8+"></body>'),
            "blocked object": ("</body>", '<object data="https://example.com/payload"></object></body>'),
            "iframe srcdoc": ("</body>", '<iframe srcdoc="&lt;p&gt;embedded&lt;/p&gt;"></iframe></body>'),
            "meta refresh": ("</head>", '<meta http-equiv="refresh" content="0;url=https://example.com"></head>'),
            "event handler": ("<body>", '<body onload="alert(1)">'),
            "unsafe navigation link": ("</body>", '<a href="javascript:alert(1)">bad</a></body>'),
            "CSS URL attribute": ("</body>", '<div style="background:url(https://example.com/pixel.png)"></div></body>'),
            "code drift": ("True</span>", "False</span>"),
        }
        for label, (old, new) in mutations.items():
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temp:
                markdown_path, html_path, markdown_bytes = self.create_artifacts(Path(temp))
                html = html_path.read_text(encoding="utf-8").replace(old, new, 1)
                html_path.write_text(html, encoding="utf-8")

                with self.assertRaises(ArtifactValidationError):
                    validate_artifacts(
                        markdown_path,
                        html_path,
                        expected_markdown_bytes=markdown_bytes,
                    )

    def test_manifest_validation_detects_artifact_changes(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            markdown_path, html_path, markdown_bytes = self.create_artifacts(root)
            verification = validate_artifacts(
                markdown_path,
                html_path,
                expected_markdown_bytes=markdown_bytes,
                source_mode="file",
            )
            manifest_path = root / "manifest.json"
            manifest_path.write_text(
                json.dumps(
                    {
                        "output_dir": str(root.resolve()),
                        "markdown": str(markdown_path),
                        "html": str(html_path),
                        "verification": verification,
                    }
                ),
                encoding="utf-8",
            )

            self.assertEqual(
                validate_manifest(manifest_path)["verification"],
                verification,
            )
            markdown_path.write_text(REVIEW_MARKDOWN + "\nChanged.\n", encoding="utf-8")
            with self.assertRaisesRegex(
                ArtifactValidationError,
                "does not match current artifacts",
            ):
                validate_manifest(manifest_path)

    def test_cli_reports_missing_artifact_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            markdown_path, html_path, markdown_bytes = self.create_artifacts(root)
            verification = validate_artifacts(
                markdown_path,
                html_path,
                expected_markdown_bytes=markdown_bytes,
                source_mode="file",
            )
            manifest_path = root / "manifest.json"
            manifest_path.write_text(
                json.dumps(
                    {
                        "output_dir": str(root.resolve()),
                        "markdown": str(markdown_path),
                        "html": str(html_path),
                        "verification": verification,
                    }
                ),
                encoding="utf-8",
            )
            html_path.unlink()

            result = subprocess.run(
                [sys.executable, "-B", str(VALIDATE_SCRIPT), "--manifest", str(manifest_path)],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Cannot read HTML artifact", result.stderr)
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()

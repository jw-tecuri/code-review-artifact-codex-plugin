#!/usr/bin/env python3
"""Validate generated review artifacts using semantic HTML markers."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any


VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}
REQUIRED_CSP_DIRECTIVES = {
    "default-src 'none'",
    "style-src 'unsafe-inline'",
    "img-src data:",
    "base-uri 'none'",
    "form-action 'none'",
}


class ArtifactValidationError(ValueError):
    pass


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def extract_markdown_code_blocks(markdown: str) -> list[str]:
    blocks: list[str] = []
    current: list[str] = []
    in_fence = False
    for line in markdown.splitlines():
        if line.strip().startswith("```"):
            if in_fence:
                blocks.append("\n".join(current))
                current.clear()
            in_fence = not in_fence
            continue
        if in_fence:
            current.append(line)
    if in_fence:
        blocks.append("\n".join(current))
    return blocks


def normalize_section_title(title: str) -> str:
    normalized = title.casefold().strip()
    return re.sub(r"^\d+[.)]?\s*", "", normalized)


def markdown_semantics(markdown: str) -> tuple[int, int, list[str]]:
    findings = 0
    validation_table_lines: list[str] = []
    legacy_validation_items = 0
    in_fence = False
    in_validation = False
    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if stripped.startswith("## "):
            title = normalize_section_title(stripped[3:])
            in_validation = title in {
                "validation",
                "validation status",
                "validierung",
                "validierungsstatus",
                "test status",
                "teststand",
            }
            continue
        if stripped.startswith("### "):
            title = stripped[4:].casefold()
            if title.startswith(("finding ", "befund ")):
                findings += 1
        legacy_match = re.match(
            r"^\*\*(?:teststand|tests):\*\*\s*(.+)$",
            stripped,
            re.IGNORECASE,
        )
        if legacy_match:
            legacy_validation_items = len(
                [item for item in re.split(r";\s*", legacy_match.group(1)) if item.strip()]
            )
        if in_validation and stripped.startswith("|"):
            validation_table_lines.append(stripped)

    table_rows = [
        line
        for line in validation_table_lines
        if not all(
            re.fullmatch(r":?-{3,}:?", cell.strip())
            for cell in line.strip("|").split("|")
        )
    ]
    validation_rows = max(0, len(table_rows) - 1)
    if not validation_table_lines:
        validation_rows = legacy_validation_items
    return findings, validation_rows, extract_markdown_code_blocks(markdown)


class ReviewHTMLInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.structure_errors: list[str] = []
        self.has_doctype = False
        self.html_language = ""
        self.classes: set[str] = set()
        self.csp_policies: list[str] = []
        self.scripts = 0
        self.external_dependencies = 0
        self.findings = 0
        self.action_before_merge = 0
        self.action_recommended = 0
        self.action_optional = 0
        self.severity_critical_or_high = 0
        self.validation_rows = 0
        self.code_blocks: list[str] = []
        self._current_code: list[str] = []
        self._in_pre = 0
        self._in_code = 0
        self._in_style = 0
        self._style_text: list[str] = []
        self._validation_table = 0
        self._validation_tbody = 0

    def handle_decl(self, decl: str) -> None:
        if decl.strip().casefold() == "doctype html":
            self.has_doctype = True

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        tag = tag.casefold()
        attributes = {name.casefold(): value or "" for name, value in attrs}
        classes = set(attributes.get("class", "").split())
        self.classes.update(classes)
        if tag not in VOID_TAGS:
            self.stack.append(tag)

        if tag == "html":
            self.html_language = attributes.get("lang", "")
        if tag == "meta" and attributes.get("http-equiv", "").casefold() == "content-security-policy":
            self.csp_policies.append(attributes.get("content", ""))
        if tag == "script":
            self.scripts += 1
        if tag == "link":
            self.external_dependencies += 1
        for attribute in ("src", "poster", "srcset", "action"):
            value = attributes.get(attribute, "").strip()
            if value and not value.startswith(("#", "data:")):
                self.external_dependencies += 1

        if tag == "details" and "finding" in classes:
            self.findings += 1
            self.action_before_merge += "action-before-merge" in classes
            self.action_recommended += "action-recommended" in classes
            self.action_optional += "action-optional" in classes
            self.severity_critical_or_high += bool(
                {"severity-critical", "severity-high"} & classes
            )

        if tag == "table" and "validation-table" in classes:
            self._validation_table += 1
        elif tag == "tbody" and self._validation_table:
            self._validation_tbody += 1
        elif tag == "tr" and self._validation_tbody:
            self.validation_rows += 1

        if tag == "pre":
            self._in_pre += 1
        elif tag == "code" and self._in_pre:
            self._in_code += 1
            self._current_code = []
        if tag == "style":
            self._in_style += 1

    def handle_startendtag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        self.handle_starttag(tag, attrs)
        if tag.casefold() not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.casefold()
        if tag == "code" and self._in_code:
            self.code_blocks.append("".join(self._current_code))
            self._current_code = []
            self._in_code -= 1
        elif tag == "pre" and self._in_pre:
            self._in_pre -= 1
        if tag == "style" and self._in_style:
            self._in_style -= 1
        if tag == "tbody" and self._validation_tbody:
            self._validation_tbody -= 1
        elif tag == "table" and self._validation_table:
            self._validation_table -= 1

        if tag in VOID_TAGS:
            return
        if not self.stack or self.stack[-1] != tag:
            self.structure_errors.append(
                f"unexpected closing tag </{tag}> with stack {self.stack[-4:]}"
            )
            return
        self.stack.pop()

    def handle_data(self, data: str) -> None:
        if self._in_code:
            self._current_code.append(data)
        if self._in_style:
            self._style_text.append(data)

    def finish(self) -> None:
        if self.stack:
            self.structure_errors.append(f"unclosed HTML tags: {self.stack[-6:]}")
        style_text = "\n".join(self._style_text).casefold()
        self.external_dependencies += style_text.count("@import")
        self.external_dependencies += style_text.count("url(")


def validate_artifacts(
    markdown_path: Path,
    html_path: Path,
    *,
    expected_markdown_bytes: bytes | None = None,
    source_mode: str = "manifest",
) -> dict[str, Any]:
    markdown_bytes = markdown_path.read_bytes()
    html_bytes = html_path.read_bytes()
    try:
        markdown = markdown_bytes.decode("utf-8")
        html = html_bytes.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ArtifactValidationError(f"Artifacts must be valid UTF-8: {error}") from error

    errors: list[str] = []
    markdown_exact = (
        expected_markdown_bytes is not None
        and markdown_bytes == expected_markdown_bytes
    )
    if expected_markdown_bytes is not None and not markdown_exact:
        errors.append("written Markdown differs from the verified input bytes")

    markdown_findings, markdown_validation_rows, markdown_code_blocks = markdown_semantics(markdown)
    inspector = ReviewHTMLInspector()
    try:
        inspector.feed(html)
        inspector.close()
    except Exception as error:
        raise ArtifactValidationError(f"HTML parsing failed: {error}") from error
    inspector.finish()

    if not inspector.has_doctype:
        errors.append("HTML is missing <!doctype html>")
    if not inspector.html_language:
        errors.append("HTML is missing a document language")
    if inspector.structure_errors:
        errors.extend(inspector.structure_errors)
    if "document" not in inspector.classes or "metrics" not in inspector.classes:
        errors.append("HTML is missing required dashboard structure")
    if inspector.scripts:
        errors.append(f"HTML contains {inspector.scripts} script element(s)")
    if inspector.external_dependencies:
        errors.append(
            f"HTML contains {inspector.external_dependencies} external dependency reference(s)"
        )
    if len(inspector.csp_policies) != 1:
        errors.append("HTML must contain exactly one Content Security Policy")
    else:
        directives = {
            directive.strip()
            for directive in inspector.csp_policies[0].split(";")
            if directive.strip()
        }
        missing_directives = REQUIRED_CSP_DIRECTIVES - directives
        if missing_directives:
            errors.append(
                "Content Security Policy is missing: "
                + ", ".join(sorted(missing_directives))
            )
    if inspector.findings != markdown_findings:
        errors.append(
            f"finding count differs: Markdown={markdown_findings}, HTML={inspector.findings}"
        )
    if inspector.validation_rows != markdown_validation_rows:
        errors.append(
            "validation row count differs: "
            f"Markdown={markdown_validation_rows}, HTML={inspector.validation_rows}"
        )
    if inspector.code_blocks != markdown_code_blocks:
        errors.append("rendered code blocks differ from Markdown fenced code blocks")

    if errors:
        raise ArtifactValidationError("; ".join(errors))

    return {
        "source_mode": source_mode,
        "markdown_bytes": len(markdown_bytes),
        "markdown_sha256": sha256_bytes(markdown_bytes),
        "markdown_exact": markdown_exact,
        "html_bytes": len(html_bytes),
        "html_sha256": sha256_bytes(html_bytes),
        "html_valid": True,
        "findings": inspector.findings,
        "action_before_merge": inspector.action_before_merge,
        "action_recommended": inspector.action_recommended,
        "action_optional": inspector.action_optional,
        "severity_critical_or_high": inspector.severity_critical_or_high,
        "validation_rows": inspector.validation_rows,
        "code_blocks": len(inspector.code_blocks),
        "scripts": inspector.scripts,
        "external_dependencies": inspector.external_dependencies,
    }


def validate_manifest(manifest_path: Path) -> dict[str, Any]:
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ArtifactValidationError(f"Unsafe or missing manifest: {manifest_path}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ArtifactValidationError(f"Cannot read manifest: {error}") from error
    if not isinstance(manifest, dict):
        raise ArtifactValidationError("Manifest root must be a JSON object")

    try:
        output_dir = Path(manifest["output_dir"]).resolve()
        markdown_path = Path(manifest["markdown"])
        html_path = Path(manifest["html"])
        recorded = manifest["verification"]
    except (KeyError, TypeError) as error:
        raise ArtifactValidationError(f"Manifest is missing required data: {error}") from error
    if output_dir != manifest_path.parent.resolve():
        raise ArtifactValidationError("Manifest output_dir does not match its directory")
    for artifact_path in (markdown_path, html_path):
        if artifact_path.is_symlink() or artifact_path.parent.resolve() != output_dir:
            raise ArtifactValidationError(f"Unsafe artifact path in manifest: {artifact_path}")
    if not isinstance(recorded, dict):
        raise ArtifactValidationError("Manifest verification must be a JSON object")

    verification = validate_artifacts(
        markdown_path,
        html_path,
        expected_markdown_bytes=markdown_path.read_bytes(),
        source_mode=str(recorded.get("source_mode", "manifest")),
    )
    if verification != recorded:
        raise ArtifactValidationError("Manifest verification does not match current artifacts")
    return {
        "manifest": str(manifest_path.resolve()),
        "verification": verification,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate a code-review artifact manifest semantically."
    )
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = validate_manifest(args.manifest)
    except ArtifactValidationError as error:
        raise SystemExit(str(error)) from error
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()

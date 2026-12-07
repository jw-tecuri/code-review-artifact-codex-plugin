#!/usr/bin/env python3
"""Regression tests for the dependency-free review Markdown renderer."""

from __future__ import annotations

import unittest
from html.parser import HTMLParser
import re

from render_review_html import (
    CSS,
    ValidationEntry,
    action_required_key,
    affected_file_count,
    collect_findings,
    document_language,
    derived_verdict,
    extract_validation_section,
    highlight_code,
    inline_markdown,
    parse_header,
    parse_table,
    plain_inline_value,
    render_blocks,
    split_file_references,
    split_markdown_table_row,
    validation_status_key,
    validation_entries_from_section,
    validation_entries_from_text,
    render_validation_panel,
    validation_summary,
    verdict_style,
)


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def rendered_text(fragment: str) -> str:
    parser = TextExtractor()
    parser.feed(fragment)
    parser.close()
    return "".join(parser.parts)


class InlineMarkdownTests(unittest.TestCase):
    def test_bold_glob_paths_keep_globstar_inside_strong_element(self) -> None:
        rendered = inline_markdown(
            "Lint **e2e/**/*.ts** and templates in **src/**/*.html**."
        )

        self.assertEqual(
            rendered,
            "Lint <strong>e2e/**/*.ts</strong> and templates in "
            "<strong>src/**/*.html</strong>.",
        )

    def test_multiple_bold_spans_stay_separate(self) -> None:
        self.assertEqual(
            inline_markdown("**first** and **second**"),
            "<strong>first</strong> and <strong>second</strong>",
        )

    def test_path_separator_after_bold_text_is_not_treated_as_glob(self) -> None:
        self.assertEqual(
            inline_markdown("**folder**/child"),
            "<strong>folder</strong>/child",
        )

    def test_inline_code_protects_markdown_delimiters(self) -> None:
        self.assertEqual(
            inline_markdown("Use `**e2e/**/*.ts**` literally."),
            "Use <code>**e2e/**/*.ts**</code> literally.",
        )

    def test_inline_code_can_appear_inside_bold_text(self) -> None:
        self.assertEqual(
            inline_markdown("**Run `e2e/**/*.ts` checks**"),
            "<strong>Run <code>e2e/**/*.ts</code> checks</strong>",
        )

    def test_inline_text_preserves_unicode_punctuation(self) -> None:
        source = "Keep → — − … and\u00a0spacing exactly."
        self.assertEqual(rendered_text(inline_markdown(source)), source)

    def test_local_markdown_links_render_and_unsafe_schemes_do_not(self) -> None:
        rendered = inline_markdown(
            "See [component.ts:42](/workspace/component.ts:42) and "
            "[unsafe](javascript:alert(1))."
        )

        self.assertIn('<a href="/workspace/component.ts:42">component.ts:42</a>', rendered)
        self.assertNotIn('href="javascript:', rendered)
        self.assertIn("[unsafe](javascript:alert(1))", rendered_text(rendered))
        self.assertIn("[broken](http://[)", rendered_text(inline_markdown("[broken](http://[)")))

    def test_markdown_links_preserve_balanced_parentheses_in_paths(self) -> None:
        rendered = inline_markdown(
            "See [page.tsx:12](/workspace/src/app/(admin)/page.tsx:12)."
        )

        self.assertEqual(
            rendered,
            'See <a href="/workspace/src/app/(admin)/page.tsx:12">page.tsx:12</a>.',
        )

    def test_plain_metadata_unwraps_balanced_markup_only(self) -> None:
        self.assertEqual(plain_inline_value("`src/api.ts`"), "src/api.ts")
        self.assertEqual(
            plain_inline_value("`feature/test` compared with `main`"),
            "feature/test compared with main",
        )
        self.assertEqual(plain_inline_value("**High**"), "High")
        self.assertEqual(plain_inline_value("_private_field"), "_private_field")
        self.assertEqual(plain_inline_value("trailing_"), "trailing_")


class CodeFidelityTests(unittest.TestCase):
    def test_highlighters_preserve_unicode_code_text(self) -> None:
        source = 'value = "→ — − …\u00a0Grüße"'
        languages = ["typescript", "java", "html", "css", "bash", "sql", "text"]

        for language in languages:
            with self.subTest(language=language):
                self.assertEqual(rendered_text(highlight_code(source, language)), source)

    def test_python_highlighter_adds_token_classes_without_changing_text(self) -> None:
        source = 'def greet(name: str) -> str:\n    return f"Hi, {name}"  # friendly'
        rendered = highlight_code(source, "python")

        self.assertEqual(rendered_text(rendered), source)
        self.assertIn('<span class="tok-keyword">def</span>', rendered)
        self.assertIn('<span class="tok-builtin">str</span>', rendered)
        self.assertIn('<span class="tok-keyword">return</span>', rendered)
        self.assertIn('<span class="tok-string">f&quot;Hi, {name}&quot;</span>', rendered)
        self.assertIn('<span class="tok-comment"># friendly</span>', rendered)


def nested_css_block(marker: str, nested_marker: str | None = None) -> str:
    start = CSS.index(marker)
    if nested_marker is not None:
        start = CSS.index(nested_marker, start)
    opening = CSS.index("{", start)
    depth = 0
    for index in range(opening, len(CSS)):
        if CSS[index] == "{":
            depth += 1
        elif CSS[index] == "}":
            depth -= 1
            if depth == 0:
                return CSS[opening + 1 : index]
    raise AssertionError(f"Unclosed CSS block after {marker}")


def css_variables(block: str) -> dict[str, str]:
    return dict(re.findall(r"(--[a-z-]+):\s*(#[0-9a-fA-F]{6}|none);", block))


def contrast_ratio(foreground: str, background: str) -> float:
    def luminance(color: str) -> float:
        channels = [int(color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4 for channel in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    lighter, darker = sorted([luminance(foreground), luminance(background)], reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


class ThemeCssTests(unittest.TestCase):
    def test_theme_and_responsive_contracts_are_present(self) -> None:
        self.assertIn("color-scheme: light dark", CSS)
        self.assertIn("@media (prefers-color-scheme: dark)", CSS)
        self.assertIn("@media (prefers-reduced-motion: reduce)", CSS)
        self.assertIn("@media (max-width: 720px)", CSS)
        self.assertIn("@media print", CSS)
        self.assertIn("width: min(1160px, calc(100% - 36px))", CSS)
        self.assertIn("display: grid", nested_css_block(".meta-grid"))
        self.assertIn("grid-template-columns: 104px minmax(0, 1fr)", nested_css_block(".meta-item"))
        self.assertIn("font-weight: 500", nested_css_block(".meta-value"))
        self.assertIn("font-family: inherit", nested_css_block(".meta-value code"))
        self.assertIn("font-size: inherit", nested_css_block(".meta-value code"))
        self.assertIn("font: inherit", nested_css_block(".validation-table td:first-child code"))
        self.assertIn("table-layout: fixed", nested_css_block("\n.validation-table {"))
        self.assertIn("width: 9rem", nested_css_block(".validation-table col:last-child"))
        wrapping = nested_css_block(
            ".validation-table td:first-child,\n.validation-table td:nth-child(2)"
        )
        self.assertIn("overflow-wrap: anywhere", wrapping)
        self.assertIn("word-break: break-word", wrapping)
        self.assertIn(".finding.action-before-merge", CSS)
        self.assertIn("--finding-color: var(--critical)", nested_css_block(".finding.action-before-merge"))
        self.assertIn(".action-badge.action-before-merge", CSS)
        self.assertNotIn("\n.action-before-merge {", CSS)
        self.assertIn(".finding:not([open]) > .finding-body { display: block !important; }", CSS)
        self.assertIn(".affected-files:not([open]) > .affected-files-body { display: block !important; }", CSS)
        self.assertIn("summary:focus-visible", CSS)

    def test_colors_are_declared_through_semantic_variables(self) -> None:
        for line in CSS.splitlines():
            if re.search(r"#[0-9a-fA-F]{3,8}|rgba?\(", line):
                self.assertTrue(line.strip().startswith("--"), line)

    def test_light_and_dark_palettes_meet_normal_text_contrast(self) -> None:
        light = css_variables(nested_css_block(":root"))
        dark = css_variables(
            nested_css_block("@media (prefers-color-scheme: dark)", ":root")
        )
        pairs = [
            ("--text", "--surface"),
            ("--text-muted", "--surface"),
            ("--accent-strong", "--surface"),
            ("--inline-code-text", "--inline-code-bg"),
            ("--table-head-text", "--table-head"),
            ("--code-ink", "--code-bg"),
            ("--code-string", "--code-bg"),
            ("--code-keyword", "--code-bg"),
            ("--code-attr", "--code-bg"),
            ("--code-tag", "--code-bg"),
            ("--code-comment", "--code-bg"),
            ("--code-punctuation", "--code-bg"),
            ("--code-number", "--code-bg"),
            ("--code-builtin", "--code-bg"),
            ("--brand", "--brand-soft"),
            ("--critical", "--critical-soft"),
            ("--warning-card", "--warning-card-soft"),
            ("--suggestion", "--suggestion-soft"),
            ("--positive", "--positive-soft"),
        ]

        for theme_name, theme in [("light", light), ("dark", dark)]:
            for foreground, background in pairs:
                with self.subTest(theme=theme_name, foreground=foreground, background=background):
                    self.assertGreaterEqual(
                        contrast_ratio(theme[foreground], theme[background]),
                        4.5,
                    )


class FindingSeverityTests(unittest.TestCase):
    def render_finding(self, title: str, severity_line: str | None) -> str:
        lines = [f"### Befund 1: {title}", ""]
        if severity_line is not None:
            lines.extend([severity_line, ""])
        lines.append("Finding body.")
        return render_blocks(lines, set())

    def test_structured_severities_receive_semantic_classes(self) -> None:
        severity_lines = [
            ("**Schweregrad:** Hoch", "severity-high", True),
            ("**Schweregrad:** Mittel-Hoch", "severity-medium-high", False),
            ("**Severity:** High", "severity-high", True),
            ("**Severity:** Critical", "severity-critical", True),
            ("**Schweregrad:** `Hoch`", "severity-high", True),
        ]

        for severity_line, expected_class, expected_open in severity_lines:
            with self.subTest(severity_line=severity_line):
                rendered = self.render_finding("Neutral title", severity_line)
                self.assertIn(f'class="finding {expected_class}"', rendered)
                self.assertEqual(expected_open, " open>" in rendered)
                self.assertIn("<details", rendered)
                self.assertIn("<summary>", rendered)

    def test_structured_low_severity_overrides_high_word_in_title(self) -> None:
        rendered = self.render_finding(
            "High-level API remains stable",
            "**Schweregrad:** Niedrig",
        )

        self.assertIn('class="finding severity-suggestion"', rendered)
        self.assertNotIn(" open>", rendered)

    def test_title_fallback_supports_reports_without_severity_metadata(self) -> None:
        rendered = self.render_finding("Hauptbefund", None)

        self.assertIn('class="finding severity-high"', rendered)
        self.assertNotIn('class="severity-badge"', rendered)
        self.assertNotIn(">Hoch</span>", rendered)
        self.assertIn(" open>", rendered)

    def test_structured_fields_move_into_finding_header_and_facts(self) -> None:
        rendered = render_blocks(
            [
                "### Befund 1: Ownership check missing",
                "",
                "**Severity:** Critical",
                "**ID:** SEC-001",
                "**File:** `src/api/customer.ts:42`",
                "**Category:** Security",
                "**Confidence:** High",
                "",
                "**Description:**",
                "",
                "Authenticated users can cross account boundaries.",
            ],
            set(),
        )

        self.assertIn('<span class="finding-id">SEC-001</span>', rendered)
        self.assertIn('<ul class="finding-files"><li>src/api/customer.ts:42</li></ul>', rendered)
        self.assertIn("Kategorie <strong>Security</strong>", rendered)
        self.assertIn("Sicherheit <strong>High</strong>", rendered)
        self.assertEqual(rendered.count("Critical"), 1)
        self.assertIn('<h3 class="finding-title">', rendered)

    def test_each_finding_file_is_rendered_on_its_own_line(self) -> None:
        rendered = render_blocks(
            [
                "### Befund 1: Shared behavior",
                "",
                "**Severity:** Medium",
                "**File:** `src/first.ts:10`, `src/second.ts:20`; `src/third.ts:30`",
                "",
                "Body.",
            ],
            set(),
        )

        self.assertEqual(
            split_file_references("src/first.ts:10, src/second.ts:20; src/third.ts:30"),
            ["src/first.ts:10", "src/second.ts:20", "src/third.ts:30"],
        )
        self.assertEqual(rendered.count('<li>src/'), 3)

    def test_file_reference_splitting_preserves_link_and_filename_punctuation(self) -> None:
        references = (
            "[a,b.py:1](/tmp/src/(group)/a,b.py:1), "
            "`src/plain,name.py:2`; `src/third.py:3`"
        )

        self.assertEqual(
            split_file_references(references),
            [
                "[a,b.py:1](/tmp/src/(group)/a,b.py:1)",
                "`src/plain,name.py:2`",
                "`src/third.py:3`",
            ],
        )

    def test_action_required_is_prominent_and_file_links_remain_clickable(self) -> None:
        rendered = render_blocks(
            [
                "### Befund 1: Cleanup absichern",
                "",
                "**Handlungsbedarf:** Vor Merge",
                "**Schweregrad:** Mittel",
                "**Datei:** [notiz.spec.ts:42](/workspace/notiz.spec.ts:42)",
                "**Kategorie:** Tests",
                "**Sicherheit:** Hoch",
                "",
                "**Problem:**",
                "",
                "Cleanup kann ausbleiben.",
            ],
            set(),
        )

        self.assertEqual(action_required_key("Vor Merge"), "before-merge")
        self.assertEqual(action_required_key("Before-merge"), "before-merge")
        self.assertEqual(action_required_key("Empfohlen"), "recommended")
        self.assertEqual(action_required_key("Follow-up"), "recommended")
        self.assertEqual(action_required_key("Optional"), "optional")
        self.assertIn('class="finding severity-warning action-before-merge"', rendered)
        self.assertIn('class="action-badge action-before-merge">Vor Merge</span>', rendered)
        self.assertIn('<a href="/workspace/notiz.spec.ts:42">notiz.spec.ts:42</a>', rendered)
        self.assertIn("Kategorie <strong>Tests</strong>", rendered)
        self.assertIn("Sicherheit <strong>Hoch</strong>", rendered)
        self.assertIn(" open>", rendered)

    def test_english_action_finding_without_severity_does_not_invent_german_badge(self) -> None:
        rendered = render_blocks(
            [
                "### Finding 1: Add ownership check",
                "",
                "**Action required:** Before merge",
                "",
                "**Problem:**",
                "",
                "A user can access another account.",
            ],
            set(),
        )

        self.assertIn('class="finding severity-suggestion action-before-merge"', rendered)
        self.assertIn('class="action-badge action-before-merge">Before merge</span>', rendered)
        self.assertNotIn('class="severity-badge"', rendered)
        self.assertNotIn("Niedrig", rendered)

    def test_english_finding_headings_are_supported(self) -> None:
        rendered = render_blocks(
            ["### Finding 1: Unsafe redirect", "", "**Severity:** High", "", "Body."],
            set(),
        )

        self.assertIn('class="finding severity-high"', rendered)
        self.assertEqual(len(collect_findings(["### Finding 1: Unsafe redirect", "", "Body."])), 1)

    def test_unknown_severity_is_conservatively_a_warning(self) -> None:
        rendered = self.render_finding("Ambiguous severity", "**Severity:** Custom")
        blocker = self.render_finding("Explicit blocker", "**Severity:** Blocker")

        self.assertIn('class="finding severity-warning"', rendered)
        self.assertIn('class="finding severity-critical"', blocker)

    def test_heading_like_code_inside_finding_does_not_split_it(self) -> None:
        lines = [
            "### Finding 1: Markdown parser",
            "",
            "```text",
            "### This is code, not a heading",
            "```",
            "",
            "Recommendation remains part of the finding.",
        ]

        findings = collect_findings(lines)
        rendered = render_blocks(lines, set())

        self.assertEqual(len(findings), 1)
        self.assertIn("Recommendation remains part of the finding.", rendered)
        self.assertIn("### This is code, not a heading", rendered_text(rendered))


class StructureTests(unittest.TestCase):
    def test_preamble_before_first_section_does_not_emit_unmatched_close(self) -> None:
        rendered = render_blocks(["Intro paragraph.", "", "## Summary", "Body."], set())

        self.assertTrue(rendered.startswith("<p>Intro paragraph.</p><section"))
        self.assertEqual(rendered.count("<section"), rendered.count("</section>"))

    def test_header_metadata_is_removed_without_horizontal_rule(self) -> None:
        header = parse_header(
            "# Review - Subject\n\n**Branch:** `feature/test`\n\n## Summary\nBody.\n"
        )

        self.assertEqual(header.metadata, [("Branch", "`feature/test`")])
        self.assertEqual(header.body_lines[0], "## Summary")

    def test_en_dash_splits_branch_title_from_subject(self) -> None:
        header = parse_header(
            "# Code-Review: RV-1228-E2E-Notiz – Playwright-E2E für Policennotizen\n"
        )

        self.assertEqual(header.title, "Code-Review: RV-1228-E2E-Notiz")
        self.assertEqual(header.subtitle, "Playwright-E2E für Policennotizen")

    def test_affected_file_count_is_derived_from_the_table(self) -> None:
        lines = [
            "### Betroffene Dateien",
            "",
            "| Status | Datei |",
            "| --- | --- |",
            "| geändert | `a.ts` |",
            "| neu | `b.ts` |",
        ]

        self.assertEqual(affected_file_count(lines), 2)
        rendered = render_blocks(lines, set())
        self.assertIn('<details class="affected-files"', rendered)
        self.assertNotIn('<details class="affected-files" id="betroffene-dateien" open', rendered)
        self.assertIn("2 Dateien", rendered)

    def test_affected_file_count_uses_singular_nouns(self) -> None:
        german = render_blocks(
            [
                "### Betroffene Dateien",
                "",
                "| Status | Datei |",
                "| --- | --- |",
                "| geändert | `a.ts` |",
            ],
            set(),
        )
        english = render_blocks(
            [
                "### Affected files",
                "",
                "| Status | File |",
                "| --- | --- |",
                "| changed | `a.ts` |",
            ],
            set(),
        )

        self.assertIn("1 Datei", german)
        self.assertNotIn("1 Dateien", german)
        self.assertIn("1 file", english)
        self.assertNotIn("1 files", english)

    def test_trailing_section_separator_is_not_rendered_inside_finding(self) -> None:
        rendered = render_blocks(
            [
                "## Findings",
                "",
                "### Finding 1: Focused card",
                "",
                "**Action required:** Optional",
                "",
                "Body.",
                "",
                "---",
                "",
                "## Summary",
                "",
                "Done.",
            ],
            set(),
        )

        finding_html = rendered.split("</details>", 1)[0]
        self.assertNotIn("<hr>", finding_html)
        self.assertIn("<h2>Summary</h2>", rendered)

    def test_document_language_uses_metadata_then_content_inference(self) -> None:
        self.assertEqual(document_language({"language": "en-GB"}, ["## Befunde"]), "en-GB")
        self.assertEqual(document_language({}, ["## 3. Befunde"]), "de")
        self.assertEqual(document_language({}, ["## Validierungsstatus"]), "de")
        self.assertEqual(document_language({}, ["**Handlungsbedarf:** Vor Merge"]), "de")
        self.assertEqual(document_language({}, ["## 3. Findings"]), "en")
        self.assertEqual(document_language({"language": "not valid!"}, ["## Findings"]), "en")

    def test_verdict_classification_prioritizes_actionable_changes(self) -> None:
        self.assertEqual(verdict_style("Approved"), "approved")
        self.assertEqual(verdict_style("Needs review"), "discussion")
        self.assertEqual(verdict_style("Changes required after review"), "changes")
        self.assertEqual(verdict_style("Not approved; changes required"), "changes")
        self.assertEqual(verdict_style("Nicht freigegeben"), "changes")
        self.assertEqual(verdict_style("Approved once tests pass"), "discussion")
        self.assertEqual(verdict_style("Conditionally approved pending CI"), "discussion")
        self.assertEqual(verdict_style("Freigegeben sobald die Tests grün sind"), "discussion")
        self.assertEqual(verdict_style("Approve after fixing SEC-001"), "changes")
        self.assertEqual(verdict_style("Approved if tests pass"), "discussion")
        self.assertEqual(verdict_style("Freigegeben wenn CI grün ist"), "discussion")
        self.assertEqual(verdict_style("Approved by the reviewer"), "changes")

    def test_derived_verdict_includes_validation_outcomes(self) -> None:
        no_findings = {"blocking": 0, "warning": 0, "suggestion": 0}
        pass_entry = ValidationEntry("tests", "Erfolgreich", "42 bestanden", "pass")
        fail_entry = ValidationEntry("tests", "Fehlgeschlagen", "1 fehlgeschlagen", "fail")
        warning_entry = ValidationEntry("build", "Warnung", "Budget überschritten", "warning")
        skipped_entry = ValidationEntry("e2e", "Nicht ausgeführt", "Backend fehlt", "skipped")
        info_entry = ValidationEntry("manual", "Info", "Status unbekannt", "info")

        self.assertEqual(derived_verdict(no_findings, [pass_entry], "de"), "Freigegeben")
        self.assertEqual(derived_verdict(no_findings, [fail_entry], "de"), "Änderungen erforderlich")
        for entry in (warning_entry, skipped_entry, info_entry):
            with self.subTest(entry=entry.status_key):
                self.assertEqual(derived_verdict(no_findings, [entry], "de"), "Rückfrage")
        self.assertEqual(derived_verdict(no_findings, [fail_entry], "en"), "Changes requested")
        self.assertEqual(derived_verdict(no_findings, [warning_entry], "en"), "Needs discussion")
        self.assertEqual(derived_verdict(no_findings, [], "de"), "Rückfrage")
        self.assertEqual(derived_verdict(no_findings, [], "en"), "Needs discussion")


class ValidationTests(unittest.TestCase):
    LEGACY_STATUS = (
        "npx playwright test --list: 31 Tests erkannt; "
        "npm run lint: erfolgreich; "
        "npm run build: erfolgreich mit bestehender Budgetwarnung; "
        "strikter TypeScript-Check: erfolgreich; "
        "npm test: 1.583 Tests meldeten SUCCESS, anschließend blieb der Karma-Prozess offen und wurde beendet; "
        "echter Notiz-E2E nicht ausgeführt, da Backend und Keycloak nicht liefen; "
        "git diff --check: fehlgeschlagen wegen Leerzeilen am Dateiende."
    )

    def test_legacy_teststand_is_split_and_classified(self) -> None:
        entries = validation_entries_from_text(self.LEGACY_STATUS, "de")

        self.assertEqual(len(entries), 7)
        self.assertEqual(
            [entry.status_key for entry in entries],
            ["pass", "pass", "warning", "pass", "pass", "skipped", "fail"],
        )
        self.assertEqual(
            validation_summary(entries, "de"),
            "4 erfolgreich · 1 Warnung · 1 fehlgeschlagen · 1 nicht ausgeführt",
        )

    def test_successful_tests_remain_passed_when_runner_stays_open(self) -> None:
        self.assertEqual(
            validation_status_key(
                "Warnung 1.583 Tests meldeten SUCCESS; Karma-Prozess blieb anschließend offen"
            ),
            "pass",
        )
        self.assertEqual(
            validation_status_key("Warnung Build erfolgreich; bestehende Budgetwarnung"),
            "warning",
        )

    def test_legacy_zero_failure_counts_do_not_become_failures(self) -> None:
        for outcome in (
            "10 passed, 0 failed",
            "10 passed, no failures",
            "10 bestanden, keine Fehler",
            "10 Tests bestanden, 0 Tests fehlgeschlagen",
        ):
            with self.subTest(outcome=outcome):
                self.assertEqual(validation_status_key(outcome), "pass")

        entries = validation_entries_from_text("pytest: 10 passed, 0 failed", "en")
        self.assertEqual(entries[0].status_key, "pass")

        for outcome in (
            "8 passed, 2 failures",
            "8 passed, 2 errors",
            "8 bestanden, 2 Tests nicht bestanden",
        ):
            with self.subTest(outcome=outcome):
                self.assertEqual(validation_status_key(outcome), "fail")

    def test_non_execution_evidence_wins_over_zero_error_wording(self) -> None:
        for outcome in (
            "No errors because the command did not run",
            "Keine Fehler, weil der Befehl nicht ausgeführt wurde",
            "0 failed; command not found",
            "Keine Whitespace-Fehler; Test nicht gestartet",
        ):
            with self.subTest(outcome=outcome):
                self.assertEqual(validation_status_key(outcome), "skipped")

    def test_equivalent_environment_blockers_are_not_reported_as_failures(self) -> None:
        for outcome in (
            "Identity provider unavailable; 1 login error",
            "Identitätsanbieter nicht erreichbar; 1 Login-Fehler",
            "Database connection refused; test runner failed",
        ):
            with self.subTest(outcome=outcome):
                self.assertEqual(validation_status_key(outcome), "skipped")

    def test_validation_table_is_extracted_from_report_body(self) -> None:
        lines = [
            "## Validierungsstatus",
            "",
            "| Prüfung | Status | Ergebnis |",
            "| --- | --- | --- |",
            "| `npm test` | Erfolgreich | 42 Tests bestanden |",
            "| E2E | Nicht ausgeführt | Backend fehlt |",
            "",
            "## Summary",
            "Body.",
        ]

        title, section, remaining = extract_validation_section(lines)
        entries = validation_entries_from_section(section, "de")

        self.assertEqual(title, "Validierungsstatus")
        self.assertEqual([entry.status_key for entry in entries], ["pass", "skipped"])
        self.assertEqual(remaining[0], "## Summary")

    def test_explicit_status_is_not_overridden_by_negative_zero_count(self) -> None:
        entries = validation_entries_from_section(
            [
                "| Check | Status | Outcome |",
                "| --- | --- | --- |",
                "| `npm test` | Passed | 120 passed, 0 failed |",
                "| `pytest` | Failed | 119 passed, 1 failed |",
            ],
            "en",
        )

        self.assertEqual([entry.status_key for entry in entries], ["pass", "fail"])
        self.assertEqual([entry.status for entry in entries], ["Passed", "Failed"])

    def test_explicit_status_wins_over_result_prose(self) -> None:
        entries = validation_entries_from_section(
            [
                "| Check | Result | Status |",
                "| --- | --- | --- |",
                "| unit | 10 passed; one test covers expected errors | Passed |",
                "| integration | 10 passed, 1 assertion mismatch | Failed |",
                "| build | All checks passed; the warning text is expected | Passed |",
                "| E2E | Backend unavailable | Failed |",
            ],
            "en",
        )

        self.assertEqual([entry.status_key for entry in entries], ["pass", "fail", "pass", "fail"])
        self.assertEqual([entry.status for entry in entries], ["Passed", "Failed", "Passed", "Failed"])

    def test_result_prose_is_used_without_a_recognized_status(self) -> None:
        entries = validation_entries_from_section(
            [
                "| Prüfung | Status | Ergebnis |",
                "| --- | --- | --- |",
                "| `git diff --check` | | Keine Whitespace-Fehler |",
                "| E2E | unbekannt | Backend nicht erreichbar; Umgebungsblocker |",
            ],
            "de",
        )

        self.assertEqual([entry.status_key for entry in entries], ["pass", "skipped"])
        self.assertEqual([entry.status for entry in entries], ["Erfolgreich", "Nicht ausgeführt"])

    def test_new_status_last_table_order_is_parsed_by_header(self) -> None:
        entries = validation_entries_from_section(
            [
                "| Prüfung | Ergebnis | Status |",
                "| --- | --- | --- |",
                "| `git diff --check` | Keine Whitespace-Fehler | Erfolgreich |",
                "| E2E | Backend nicht erreichbar | Nicht ausgeführt |",
            ],
            "de",
        )

        self.assertEqual([entry.check for entry in entries], ["`git diff --check`", "E2E"])
        self.assertEqual([entry.status_key for entry in entries], ["pass", "skipped"])
        self.assertEqual([entry.outcome for entry in entries], ["Keine Whitespace-Fehler", "Backend nicht erreichbar"])

    def test_validation_panel_places_compact_status_column_last(self) -> None:
        rendered = render_validation_panel(
            [ValidationEntry("`npm test`", "Erfolgreich", "42 Tests bestanden", "pass")],
            "de",
        )

        self.assertIn("<th>Prüfung</th><th>Ergebnis</th><th>Status</th>", rendered)
        self.assertLess(rendered.index("42 Tests bestanden"), rendered.index("validation-badge"))
        self.assertIn("<colgroup><col><col><col></colgroup>", rendered)

    def test_table_rows_preserve_inline_code_and_escaped_pipes(self) -> None:
        row = r"| `git diff | sed` | Erfolgreich | Ausgabe enthält A \| B |"
        table_lines = [
            "| Prüfung | Status | Ergebnis |",
            "| --- | --- | --- |",
            row,
        ]

        self.assertEqual(
            split_markdown_table_row(row),
            ["`git diff | sed`", "Erfolgreich", "Ausgabe enthält A | B"],
        )
        rendered = parse_table(table_lines)
        self.assertEqual(rendered.count("<td>"), 3)
        self.assertIn("<code>git diff | sed</code>", rendered)
        self.assertIn("Ausgabe enthält A | B", rendered)

        entries = validation_entries_from_section(table_lines, "de")
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].check, "`git diff | sed`")
        self.assertEqual(entries[0].status_key, "pass")
        self.assertEqual(entries[0].outcome, "Ausgabe enthält A | B")


if __name__ == "__main__":
    unittest.main()

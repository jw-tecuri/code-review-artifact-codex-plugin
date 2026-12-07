---
name: code-review-artifact
description: Create code-review artifact files only when the user explicitly asks for generated review artifacts, files, a Markdown/HTML report, a rendered review document, or reusable review output. Produces both Markdown and standalone HTML for branch, PR, patch, or local-diff reviews across languages. Do not use for ordinary inline or chat-only code reviews.
---

# Code Review Artifact

Use this skill only when the user asks for review artifacts/files. Always create:

1. A Markdown review file.
2. A self-contained, script-free HTML dashboard rendering of that Markdown with embedded CSS and highlighted fenced code blocks.

Use `scripts/create_review_artifacts.py` for new and existing Markdown. It writes both artifacts to a safe temporary directory and prints their paths. Use the other scripts only for renderer maintenance.

## Workflow

If the user already has a review, including `rv-review` output, render the existing Markdown unchanged with `--markdown-file`. Do not re-review or reformat it.

If no review exists:

1. Establish review scope: branch, PR, patch, changed files, base branch, or user-provided files.
2. Inspect the diff, surrounding code, project conventions, and existing tests before judging. Prefer `rg`, `git diff`, and `git show`.
3. Review correctness first: regressions, edge cases, security, data integrity, accessibility, API contracts, migrations, and missing tests.
4. Run relevant repo-native validation. Record exact results; state clearly when a check is skipped or blocked.
5. Compose the report using the structure below.
6. Pass an existing verified Markdown source with `--markdown-file`. Otherwise use non-interactive stdin without a TTY; add `--expected-sha256` when a source digest is available.
7. Require the writer's successful `verification` result. It validates byte fidelity, semantic markers, code blocks, CSP, balanced HTML, and the absence of scripts or external dependencies before completing the artifact.

## Markdown Structure

Use this structure unless the user provides a stronger format:

````markdown
# Code-Review: <ticket-or-branch> – <short subject>

**Branch:** `<branch>` verglichen mit `<base>`
**Autor:** `<name/email when known>`
**Bereich:** `<module/package/app area>`
**Tech-Stack:** `<languages/frameworks detected>`
**Urteil:** `<Freigegeben / Änderungen erforderlich / Rückfrage>`
**Dateien geprüft:** `<number>`
**Datum:** YYYY-MM-DD

---

## Validierungsstatus

| Prüfung | Ergebnis | Status |
| --- | --- | --- |
| `npm run lint` | Keine Lint-Befunde | Erfolgreich |
| `npm run build` | Build erfolgreich; bestehende Budgetwarnung | Warnung |
| `npm test` | 1 von 1.583 Tests fehlgeschlagen | Fehlgeschlagen |
| Notiz-E2E | Backend und Keycloak nicht verfügbar | Nicht ausgeführt |

---

## 1. Das Feature / Die Änderung

Briefly describe what changed and why it matters.

### Betroffene Dateien

| Status | Datei |
| --- | --- |
| geändert | `path/to/file` |

---

## 2. Was gut gelöst ist

- Name at least one concrete, evidence-based strength when one exists. Explain which practice should be repeated.

---

## 3. Befunde (nach Handlungsbedarf sortiert)

### Befund 1: <specific finding title>

**Handlungsbedarf:** <Vor Merge / Empfohlen / Optional>
**Datei:** [path/to/file:line](/absolute/path/to/file:line)
**Kategorie:** <Correctness / Architektur / Tests / Security / Performance / Accessibility / Maintainability / Style> (optional)
**Schweregrad:** <Hoch / Mittel-Hoch / Mittel / Niedrig / Sehr niedrig> (optional)
**ID:** <stable short identifier, for example SEC-001> (optional)
**Sicherheit:** <Hoch / Mittel / Niedrig> (optional)

**Problem:**

Describe the observed behavior in plain language and, where useful, as a short `If X, then Y` failure scenario.

**Warum relevant:**

Explain the concrete user impact, failure mode, or maintenance cost.

**Relevanter Code:**

```typescript
// Exact 3–12 line excerpt that demonstrates the finding
```

```typescript
// Suggested change (optional second snippet)
```

**Vorschlag:**

Give a practical change and explain the reasoning without implementing an entire feature.

**So prüfst du es:**

1. Describe the regression test or manual scenario.
2. Name the validation command when known.

**Technischer Kontext:** (optional)

Briefly explain the reusable engineering principle behind the finding.

---

## 4. Empfohlene Maßnahmen

1. List required pre-merge changes first.
2. Then list recommended follow-ups and optional improvements.

---

## 5. Fazit

Short conclusion with risk level and readiness.

````

Keep the report candid. If there are no findings, say that clearly and list residual risks or test gaps.

Use the title separator ` – ` between branch/ticket and subject; the HTML renderer presents the subject as a smaller subtitle on its own line.

For validation results:

- Put exactly one executed, skipped, or blocked check in each table row; never combine multiple commands in one row.
- Keep the column order `Prüfung | Ergebnis | Status` so the compact status column stays at the end.
- Put the exact command or a concise manual-check name in `Prüfung`.
- Use only `Erfolgreich`, `Warnung`, `Fehlgeschlagen`, or `Nicht ausgeführt` in `Status`.
- Keep `Ergebnis` short and factual; record counts, warnings, failure details, or the reason a check could not run.
- Classify the check result, not the lifecycle of its runner. If all assertions report `SUCCESS` / `PASSED` but a watch or Karma process remains open and must be terminated, use `Erfolgreich` and mention that lifecycle issue in `Ergebnis`. Use `Warnung` only when the check result itself is degraded or uncertain.
- Use `Erfolgreich` when `git diff --check` exits cleanly or reports no whitespace errors. A displayed commit range or abbreviated command is context, not failure evidence.
- Use `Nicht ausgeführt` when missing infrastructure (for example an unreachable backend, database, or identity provider) prevents an E2E suite from exercising the reviewed behavior. Record the blocker and any runner exit in `Ergebnis`; do not label the check `Fehlgeschlagen` unless the application behavior was actually exercised and an assertion failed.
- Omit header-level `Teststand` metadata and never duplicate validation results elsewhere in the report.

The renderer converts legacy semicolon-separated `Teststand` metadata for compatibility. It initially collapses `Betroffene Dateien` / `Affected files`. Include `Urteil`, `Dateien geprüft`, `Handlungsbedarf`, and `Datei` in new reports. Treat category, technical severity, ID, and confidence as optional tracking metadata.

## Review Guidelines

- Write for a junior developer: be direct, respectful, and blame-free. Critique the code, not the author; briefly explain unfamiliar terms and assumptions. Assume capability without assuming prior knowledge of the pattern.
- Keep each finding independently actionable and concise. Prefer short paragraphs, concrete failure scenarios, and explicit next steps over audit-style prose.
- Require `Was gut gelöst ist` when there is a genuine strength. Cite the code or design choice and explain what to repeat; never add generic praise.
- Ground every finding in code. Include paths, symbols, line numbers when available, and expected versus actual behavior.
- For each actionable code finding, normally include one short fenced snippet (about 3–12 lines) that demonstrates the problem. Add a second `Suggested change` snippet only when it teaches the intended pattern more clearly. Use correct language tags so the HTML renderer colorizes both.
- Keep snippets focused: include only the lines needed to prove the point, preserve their text exactly, and never invent code or dump whole files.
- Sort by `Handlungsbedarf`: `Vor Merge`, then `Empfohlen`, then `Optional`. Do not pad the report with cosmetic issues.
- Include `So prüfst du es` for every actionable finding. Prefer a regression test plus the exact validation command when available.
- Keep the report language consistent. Translate labels and explanations together; do not mix German headings with English metadata.
- State whether validation warnings or failures were introduced by the reviewed change, pre-existing, or of unknown origin when that can be determined.
- Present uncertain domain behavior as an assumption or question, not as a defect.
- Do not claim tests are green unless you ran them or the user supplied trustworthy output.
- Do not invent domain rules. Mark assumptions explicitly.

## Artifact Creation

Resolve `skill_dir` as the directory containing this `SKILL.md`; do not run scripts relative to the
user workspace or assume the plugin is installed in a personal skills directory. Prefer a verified
Markdown source file so its bytes never pass through an interactive terminal:

```bash
python3 <skill_dir>/scripts/create_review_artifacts.py \
  --name '<ticket-or-branch>' \
  --workspace "$PWD" \
  --markdown-file '<absolute-path-to-review.md>' \
  --expected-sha256 '<sha256-when-known>'
```

For newly composed Markdown that does not exist as a file, use the execution tool's non-interactive stdin mechanism without allocating a TTY. Never send terminal control characters or retry content in manual chunks. Avoid heredocs, shell redirection, pipes, or `apply_patch` solely to stage temporary artifacts because they can trigger unnecessary approval prompts. If stdin integrity has an independently computed digest, pass it with `--expected-sha256`.

Parse the returned manifest and require `verification.markdown_exact` and `verification.html_valid` to be `true`, with zero scripts and external dependencies. Trust its semantic counts; do not add raw HTML substring checks or depend on CSS class order. To recheck an existing artifact later, run:

```bash
python3 <skill_dir>/scripts/validate_review_artifacts.py \
  --manifest '<artifact-directory>/manifest.json'
```

The dependency-free renderer supports German `### Befund …` and English `### Finding …` cards, as well as `rv-review` headings like `### [Kritisch] F1 – …` with `Ort` links. Known bracketed severity headings and third-level headings inside a Findings/Befunde section also become finding cards. Fenced JSON/JSONC is highlighted. Embed screenshots as base64 PNG, JPEG, GIF, or WebP Markdown images for offline HTML; remote and local image references are not loaded. The validator treats HTML classes as unordered semantic tokens.

After changing scripts, run `python3 -m unittest discover -s scripts -p 'test_*.py'`.

## Output Conventions

- Default to `create_review_artifacts.py` and its temporary output root; do not write into the repository workspace unless the user asks.
- Use stable artifact names inside the temp directory, such as `<ticket-or-branch>-review.md` and `<ticket-or-branch>-review.html`.
- For a requested repository-local path, use a dedicated subdirectory with `--root <path> --allow-workspace`; never use the workspace root or an ancestor. For a custom path outside the workspace, use `--root <path>` without `--allow-workspace`.
- Keep temporary output roots and artifact directories private (`0700`) and their Markdown, HTML, marker, and manifest files private (`0600`). Never follow symlinked artifact roots or marked cleanup directories.
- Serialize cleanup, directory creation, artifact writes, manifest creation, and success output with the writer's private root lock. Pending markers let the next invocation remove output abandoned by a terminated writer without touching unrelated directories.
- Keep generated HTML self-contained and script-free: embedded CSS, no JavaScript, no external fonts, no CDN links. Use native HTML such as `<details>` for expandable findings.
- In the final response, present exactly two clickable links—the Markdown and HTML files—using their actual filenames. Do not link the output directory.

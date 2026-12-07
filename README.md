# Code Review Artifact Codex Plugin

Code Review Artifact is a Codex plugin for reviewing branches, pull requests, patches, and local diffs. Use `$project-review` for findings in chat or `$code-review-artifact` for Markdown and standalone, script-free HTML. Both use the same review guide.

The report is designed primarily for constructive feedback to junior developers. It emphasizes evidence-based strengths, prioritized next actions, focused syntax-highlighted snippets, concrete recommendations, and verification steps. Generated artifacts stay outside the active repository by default in a private system-temp directory. On subsequent runs, the plugin prunes marked output folders older than 14 days and keeps at most 40. Copy reports you want to keep to a permanent location.

## Install

Add this repository as a Codex plugin marketplace:

```bash
codex plugin marketplace add jw-tecuri/code-review-artifact-codex-plugin
```

Then open the Codex plugin directory and install **Code Review Artifact** from the `code-review-artifact-codex-plugin` marketplace.

## Use

Start a new Codex thread after installing. For a chat-only review, ask:

```text
Use $project-review to review this branch and report findings in chat.
```

To review and export in one step, ask:

```text
Use $code-review-artifact to review this branch and create Markdown and HTML review artifacts.
```

To export an existing review, ask `Use $code-review-artifact to export the review above as Markdown and HTML`. It reuses the findings without re-reviewing the code.

The artifact skill records validation commands individually, distinguishes executed and blocked checks, renders affected files as a collapsed section, and presents each finding with priority, evidence, impact, a focused code excerpt, a recommended change, and verification guidance. Artifact creation and pruning are serialized across concurrent invocations, files are created with private permissions from the first write, and abandoned pending output is recovered by the next invocation.

For reliable transport, the writer can consume an existing UTF-8 Markdown file with `--markdown-file` and optionally reject a mismatched `--expected-sha256`. Every successful manifest includes byte counts, SHA-256 digests, code-block fidelity, and class-order-independent semantic HTML validation. Existing artifacts can be rechecked with the bundled `validate_review_artifacts.py --manifest ...` command.

## Contents

- `.agents/plugins/marketplace.json`: plugin marketplace catalog.
- `plugins/code-review-artifact`: Codex plugin package.
- `plugins/code-review-artifact/skills/project-review`: chat-only review entry point and shared review guide.
- `plugins/code-review-artifact/skills/code-review-artifact`: bundled skill, renderer, artifact writer, and regression tests.

## License

MIT

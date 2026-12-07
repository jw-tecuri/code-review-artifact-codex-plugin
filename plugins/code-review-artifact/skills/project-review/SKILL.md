---
name: project-review
description: Review a pull request, branch, patch, or local diff in any project and report findings in chat. Use when asked for a findings-first code review without files. Leave explicitly requested artifacts to code-review-artifact and dedicated project workflows to their own skills.
---

# Project Review

Read [the shared review guide](references/review.md) and review the requested change. For a re-review, check the latest revision and compare it with the earlier findings instead of assuming they are still open.

Return findings in chat, most important first. For each, cite the affected path and lines, explain the trigger and concrete impact, and suggest the smallest useful fix. Then note what you checked and what remains unverified. If there are no actionable findings, say so plainly and note any material gaps.

Do not generate files unless the user asks for an export. If they do, follow the sibling `../code-review-artifact/SKILL.md` and reuse the reviewed findings; do not review the change again merely to produce files.

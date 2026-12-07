#!/usr/bin/env python3
from __future__ import annotations

import argparse
import html
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from prepare_review_output import write_private_text


CSS = r"""
:root {
  color-scheme: light dark;
  --page: #f3f5f7;
  --surface: #ffffff;
  --surface-subtle: #f7f9fa;
  --surface-raised: #ffffff;
  --text: #17202d;
  --text-strong: #0f1722;
  --text-muted: #667386;
  --border: #dce2e8;
  --border-strong: #c7d0d9;
  --accent: #2563eb;
  --accent-strong: #1d4ed8;
  --accent-soft: #eff6ff;
  --accent-contrast: #ffffff;
  --warning: #a16207;
  --warning-soft: #fff7df;
  --table-head: #1e4f8a;
  --table-head-text: #ffffff;
  --inline-code-bg: #eef4ff;
  --inline-code-text: #1e3a8a;
  --code-bg: #111820;
  --code-ink: #e6edf3;
  --code-string: #9fe3c2;
  --code-keyword: #8fc7ff;
  --code-attr: #f1ca72;
  --code-tag: #6bd9d0;
  --code-comment: #8b9aaa;
  --code-punctuation: #c5b3f5;
  --code-number: #f3a4a4;
  --code-builtin: #f5d98b;
  --shadow: 0 12px 32px rgba(22, 32, 45, 0.08);
  --shadow-subtle: 0 4px 14px rgba(22, 32, 45, 0.05);
  --brand: #0d6978;
  --brand-soft: #dff3f5;
  --critical: #b42318;
  --critical-soft: #fef0ee;
  --warning-card: #a15c07;
  --warning-card-soft: #fff5df;
  --suggestion: #245fad;
  --suggestion-soft: #edf4ff;
  --positive: #16734b;
  --positive-soft: #e9f7f0;
}

@media (prefers-color-scheme: dark) {
  :root {
    --page: #0d1218;
    --surface: #131a22;
    --surface-subtle: #18212b;
    --surface-raised: #17202a;
    --text: #dbe3eb;
    --text-strong: #f2f6fa;
    --text-muted: #9aa8b7;
    --border: #2b3744;
    --border-strong: #3b4958;
    --accent: #60a5fa;
    --accent-strong: #93c5fd;
    --accent-soft: #172554;
    --accent-contrast: #0b1f3a;
    --warning: #f6c453;
    --warning-soft: #3b2d12;
    --table-head: #1e3a5f;
    --table-head-text: #eff6ff;
    --inline-code-bg: #1e293b;
    --inline-code-text: #bfdbfe;
    --code-bg: #090e14;
    --code-ink: #dce7f1;
    --code-string: #9fe3c2;
    --code-keyword: #8fc7ff;
    --code-attr: #f1ca72;
    --code-tag: #70e0d5;
    --code-comment: #91a0b0;
    --code-punctuation: #c9b7f6;
    --code-number: #f4aaaa;
    --code-builtin: #f5d98b;
    --shadow: 0 16px 40px rgba(0, 0, 0, 0.24);
    --shadow-subtle: 0 5px 18px rgba(0, 0, 0, 0.18);
    --brand: #66c8d4;
    --brand-soft: #15383e;
    --critical: #ff8a80;
    --critical-soft: #3a2020;
    --warning-card: #f3bd69;
    --warning-card-soft: #382b18;
    --suggestion: #8dbbff;
    --suggestion-soft: #1d2d45;
    --positive: #72d4a9;
    --positive-soft: #18372a;
  }
}

* { box-sizing: border-box; }

html { scroll-behavior: smooth; }

body {
  margin: 0;
  color: var(--text);
  background: var(--page);
  font: 15px/1.58 ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

.layout {
  width: min(920px, calc(100% - 32px));
  margin: 18px auto;
}

.document {
  overflow: hidden;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--surface);
  box-shadow: var(--shadow);
}

.hero {
  padding: 28px 32px 18px;
  border-bottom: 1px solid var(--border);
  background: linear-gradient(135deg, var(--accent-soft), var(--surface) 68%);
}

.eyebrow {
  margin: 0 0 6px;
  color: var(--accent-strong);
  font-size: 0.74rem;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}

h1 {
  max-width: 800px;
  margin: 0;
  color: var(--text-strong);
  font-size: clamp(1.8rem, 4vw, 2.65rem);
  line-height: 1.08;
  letter-spacing: -0.025em;
}

.subtitle {
  max-width: 720px;
  margin: 8px 0 0;
  color: var(--text-muted);
  font-size: 1rem;
  line-height: 1.42;
}

.meta-grid {
  display: grid;
  gap: 8px;
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
}

.meta-item {
  display: grid;
  grid-template-columns: 104px minmax(0, 1fr);
  min-width: 0;
  align-items: baseline;
  gap: 12px;
}

.meta-label {
  color: var(--text-muted);
  font-size: 0.7rem;
  font-weight: 750;
  letter-spacing: 0.045em;
  text-transform: uppercase;
}

.meta-value {
  min-width: 0;
  color: var(--text-strong);
  font-size: 0.86rem;
  font-weight: 500;
}

.meta-value code {
  font-family: inherit;
  font-size: inherit;
  font-weight: inherit;
}

.content {
  padding: 28px 32px 40px;
}

.section { padding-top: 4px; }
.section + .section { margin-top: 28px; }

h2, h3, h4 {
  line-height: 1.25;
  letter-spacing: -0.01em;
}

h2 {
  margin: 0 0 14px;
  color: var(--accent-strong);
  font-size: clamp(1.35rem, 2.2vw, 1.7rem);
}

h3 {
  margin: 22px 0 10px;
  color: var(--text-strong);
  font-size: 1.16rem;
}

h4 {
  margin: 18px 0 7px;
  color: var(--text-strong);
  font-size: 1rem;
}

p { margin: 0 0 12px; }
strong { color: var(--text-strong); font-weight: 750; }
a { color: var(--brand); text-decoration-thickness: 1px; text-underline-offset: 2px; }
a:hover { color: var(--accent-strong); }
img.review-image { display: block; max-width: 100%; height: auto; }
hr { height: 1px; margin: 22px 0; border: 0; background: var(--border); }

ul, ol {
  margin: 8px 0 14px;
  padding-left: 1.35rem;
}

li {
  margin: 5px 0;
  padding-left: 0.2rem;
}

li::marker {
  color: var(--accent);
  font-weight: 800;
}

code {
  border: 1px solid var(--border);
  border-radius: 5px;
  padding: 0.06rem 0.28rem;
  color: var(--inline-code-text);
  background: var(--inline-code-bg);
  font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
  font-size: 0.88em;
}

.table-wrap {
  overflow-x: auto;
  margin: 14px 0 20px;
  border: 1px solid var(--border);
  border-radius: 8px;
}

table {
  width: 100%;
  min-width: 560px;
  border-collapse: collapse;
}

th {
  padding: 9px 11px;
  color: var(--table-head-text);
  background: var(--table-head);
  font-size: 0.8rem;
  font-weight: 750;
  text-align: left;
}

td {
  padding: 8px 11px;
  border-top: 1px solid var(--border);
  color: var(--text);
  font-size: 0.86rem;
  vertical-align: top;
}

tbody tr:nth-child(even) { background: var(--surface-subtle); }

.finding {
  margin: 18px 0;
  border: 1px solid var(--border);
  border-left: 4px solid var(--accent);
  border-radius: 9px;
  background: var(--surface-raised);
  box-shadow: var(--shadow-subtle);
}

.finding-body { padding: 14px 16px 16px; }
.finding-body > :first-child { margin-top: 0; }
.finding-body > :last-child { margin-bottom: 0; }

.pre-wrap {
  overflow-x: auto;
  margin: 13px 0 18px;
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  background: var(--code-bg);
}

pre {
  margin: 0;
  padding: 14px 16px;
  color: var(--code-ink);
  font: 0.84rem/1.52 "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
  tab-size: 2;
  white-space: pre;
}

pre code {
  display: block;
  border: 0;
  padding: 0;
  color: inherit;
  background: transparent;
  font: inherit;
}

.tok-comment { color: var(--code-comment); font-style: italic; }
.tok-keyword { color: var(--code-keyword); font-weight: 700; }
.tok-tag { color: var(--code-tag); }
.tok-attr { color: var(--code-attr); }
.tok-string { color: var(--code-string); }
.tok-punc { color: var(--code-punctuation); }
.tok-number { color: var(--code-number); }
.tok-builtin { color: var(--code-builtin); }

@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
}

@media (max-width: 720px) {
  body { background: var(--surface); }
  .layout { width: 100%; margin: 0; }
  .document { border: 0; border-radius: 0; box-shadow: none; }
  .hero { padding: 24px 20px 16px; }
  .content { padding: 24px 20px 34px; }
  .meta-grid { gap: 7px; }
  .meta-item { grid-template-columns: 82px minmax(0, 1fr); gap: 10px; }
}

@media print {
  :root {
    color-scheme: light;
    --page: #ffffff;
    --surface: #ffffff;
    --surface-subtle: #f7f7f7;
    --surface-raised: #ffffff;
    --text: #20252b;
    --text-strong: #111418;
    --text-muted: #555f69;
    --border: #d7dce1;
    --border-strong: #c7cdd3;
    --accent: #2563eb;
    --accent-strong: #1e40af;
    --accent-soft: #eff6ff;
    --warning: #854d0e;
    --warning-soft: #fff8e8;
    --inline-code-bg: #f1f3f4;
    --inline-code-text: #1e3a8a;
    --code-bg: #f3f4f6;
    --code-ink: #1f2933;
    --code-string: #166534;
    --code-keyword: #1d4ed8;
    --code-attr: #92400e;
    --code-tag: #0f766e;
    --code-comment: #5f6b76;
    --code-punctuation: #6d28d9;
    --code-number: #b91c1c;
    --code-builtin: #854d0e;
    --shadow: none;
    --shadow-subtle: none;
  }
  body { background: var(--page); }
  .layout { width: 100%; margin: 0; }
  .document { border: 0; border-radius: 0; box-shadow: none; }
  .hero, .content { padding-left: 0; padding-right: 0; }
  .finding, .pre-wrap, .table-wrap { break-inside: avoid; }
}
"""

# Dashboard presentation layered over the conservative document renderer above.
# Keep this CSS dependency-free and script-free so reports remain safe to open locally.
CSS += r"""
.layout {
  width: min(1160px, calc(100% - 36px));
  margin: 22px auto;
}

.document {
  overflow: hidden;
  border: 1px solid var(--border);
  border-radius: 15px;
  background: var(--surface);
  box-shadow: var(--shadow);
}

.metric-label {
  color: var(--text-muted);
  font-size: 0.68rem;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.hero { padding: 34px 38px 24px; background: var(--surface); }
.hero-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 20px; }
.hero .eyebrow { color: var(--brand); }
.hero-heading { min-width: 0; }
h1 { font-size: clamp(1.55rem, 2.6vw, 1.9rem); line-height: 1.12; }
.subtitle {
  margin-top: 7px;
  color: var(--text-muted);
  font-size: clamp(0.95rem, 1.6vw, 1.12rem);
  font-weight: 560;
}
.verdict {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 8px;
  padding: 8px 11px;
  border: 1px solid color-mix(in srgb, var(--verdict-color) 35%, var(--border));
  border-radius: 9px;
  color: var(--verdict-color);
  background: var(--verdict-bg);
  font-size: 0.77rem;
  font-weight: 800;
}
.verdict::before { width: 7px; height: 7px; border-radius: 50%; background: currentColor; content: ""; }
.verdict.changes { --verdict-color: var(--critical); --verdict-bg: var(--critical-soft); }
.verdict.discussion { --verdict-color: var(--warning-card); --verdict-bg: var(--warning-card-soft); }
.verdict.approved { --verdict-color: var(--positive); --verdict-bg: var(--positive-soft); }

.meta-grid { margin-top: 22px; }
.content { padding: 24px 38px 50px; }

.metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(110px, 1fr));
  gap: 11px;
  margin-bottom: 26px;
}
.metric {
  padding: 15px 16px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--surface-raised);
  box-shadow: var(--shadow-subtle);
}
.metric-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.metric-label::after {
  display: inline-block;
  width: 7px;
  height: 7px;
  margin-left: 8px;
  border-radius: 50%;
  background: var(--metric-color);
  content: "";
}
.metric-value { margin-top: 9px; color: var(--text-strong); font-size: 1.6rem; font-weight: 820; line-height: 1; }
.metric-note { margin-top: 6px; color: var(--text-muted); font-size: 0.7rem; }

.section + .section { margin-top: 34px; }
h2 { color: var(--text-strong); font-size: clamp(1.25rem, 2vw, 1.55rem); }

.finding {
  --finding-color: var(--suggestion);
  --finding-soft: var(--suggestion-soft);
  overflow: hidden;
  border-left-color: var(--finding-color);
}
.finding.severity-critical,
.finding.severity-high { --finding-color: var(--critical); --finding-soft: var(--critical-soft); }
.finding.severity-warning,
.finding.severity-medium-high,
.finding.severity-medium { --finding-color: var(--warning-card); --finding-soft: var(--warning-card-soft); }
.finding.severity-low,
.finding.severity-suggestion { --finding-color: var(--suggestion); --finding-soft: var(--suggestion-soft); }
.finding.action-before-merge { --finding-color: var(--critical); --finding-soft: var(--critical-soft); }
.finding.action-recommended { --finding-color: var(--warning-card); --finding-soft: var(--warning-card-soft); }
.finding.action-optional { --finding-color: var(--suggestion); --finding-soft: var(--suggestion-soft); }
.finding[open] { box-shadow: var(--shadow-subtle); }
.finding summary {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 14px;
  padding: 15px 17px;
  cursor: pointer;
  list-style: none;
  background: var(--surface-raised);
}
.finding summary::-webkit-details-marker { display: none; }
.finding summary::after { align-self: center; color: var(--text-muted); content: "+"; font-size: 1.2rem; }
.finding[open] summary::after { content: "−"; }
.finding summary:hover { background: var(--surface-subtle); }
.finding summary:focus-visible {
  outline: 3px solid var(--brand);
  outline-offset: -3px;
}
.finding-heading { min-width: 0; }
.finding-tags { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; }
.severity-badge,
.action-badge {
  padding: 2px 7px;
  border: 1px solid color-mix(in srgb, var(--finding-color) 30%, transparent);
  border-radius: 999px;
  color: var(--finding-color);
  background: var(--finding-soft);
  font-size: 0.6rem;
  font-weight: 850;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}
.action-badge { --action-color: var(--brand); color: var(--action-color); background: var(--brand-soft); border-color: color-mix(in srgb, var(--action-color) 30%, transparent); }
.action-badge.action-before-merge { --action-color: var(--critical); background: var(--critical-soft); }
.action-badge.action-recommended { --action-color: var(--warning-card); background: var(--warning-card-soft); }
.action-badge.action-optional { --action-color: var(--suggestion); background: var(--suggestion-soft); }
.finding-id { color: var(--text-muted); font: 0.68rem "SFMono-Regular", Consolas, monospace; }
.finding h3.finding-title {
  margin: 6px 0 0;
  padding: 0;
  border: 0;
  color: var(--text-strong);
  background: transparent;
  font-size: 0.98rem;
  font-weight: 760;
}
.finding-file { margin-top: 3px; color: var(--brand); font: 0.72rem "SFMono-Regular", Consolas, monospace; overflow-wrap: anywhere; }
.finding-files { display: grid; gap: 2px; margin: 0; padding: 0; list-style: none; }
.finding-files li { margin: 0; padding: 0; }
.finding-body { border-top: 1px solid var(--border); padding: 17px 18px 19px; }
.finding-facts { display: flex; flex-wrap: wrap; gap: 7px 18px; margin: 0 0 15px; color: var(--text-muted); font-size: 0.72rem; }
.finding-facts strong { color: var(--text-strong); }

.validation-panel {
  margin-bottom: 28px;
  border: 1px solid var(--border);
  border-radius: 12px;
  overflow: hidden;
  background: var(--surface-raised);
}
.validation-panel-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border);
  background: var(--surface-subtle);
}
.validation-panel-header h2 { margin: 0; font-size: 1rem; }
.validation-summary { color: var(--text-muted); font-size: 0.72rem; }
.validation-table-wrap { overflow-x: auto; }
.validation-table { min-width: 720px; table-layout: fixed; }
.validation-table col:last-child { width: 9rem; }
.validation-table th { color: var(--text-muted); background: var(--surface); }
.validation-table td:first-child { color: var(--text-strong); font-family: "SFMono-Regular", Consolas, monospace; }
.validation-table td:first-child code { font: inherit; }
.validation-table td:first-child,
.validation-table td:nth-child(2) {
  overflow-wrap: anywhere;
  word-break: break-word;
}
.validation-table th:last-child,
.validation-table td:last-child { white-space: nowrap; }
.validation-badge {
  display: inline-block;
  padding: 2px 7px;
  border: 1px solid color-mix(in srgb, var(--validation-color) 32%, transparent);
  border-radius: 999px;
  color: var(--validation-color);
  background: var(--validation-soft);
  font-size: 0.62rem;
  font-weight: 820;
  letter-spacing: 0.04em;
  white-space: nowrap;
}
.validation-pass { --validation-color: var(--positive); --validation-soft: var(--positive-soft); }
.validation-warning { --validation-color: var(--warning-card); --validation-soft: var(--warning-card-soft); }
.validation-fail { --validation-color: var(--critical); --validation-soft: var(--critical-soft); }
.validation-skipped,
.validation-info { --validation-color: var(--suggestion); --validation-soft: var(--suggestion-soft); }

.affected-files {
  margin: 16px 0 22px;
  overflow: hidden;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--surface-raised);
}
.affected-files summary {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 12px;
  align-items: center;
  padding: 12px 14px;
  cursor: pointer;
  list-style: none;
}
.affected-files summary::-webkit-details-marker { display: none; }
.affected-files summary::after { color: var(--text-muted); content: "+"; font-size: 1.2rem; }
.affected-files[open] summary::after { content: "−"; }
.affected-files summary:hover { background: var(--surface-subtle); }
.affected-files summary:focus-visible { outline: 3px solid var(--brand); outline-offset: -3px; }
.affected-files-heading { display: flex; align-items: baseline; gap: 10px; min-width: 0; }
.affected-files-heading h3 { margin: 0; font-size: 1rem; }
.affected-files-count { color: var(--text-muted); font-size: 0.72rem; }
.affected-files-body { padding: 0 14px 14px; border-top: 1px solid var(--border); }
.affected-files-body .table-wrap { margin-bottom: 0; }

@media (max-width: 980px) {
  .layout { width: min(920px, calc(100% - 28px)); }
}

@media (max-width: 720px) {
  .layout { width: 100%; margin: 0; }
  .document { border: 0; border-radius: 0; box-shadow: none; }
  .hero { padding: 24px 20px 18px; }
  .hero-top { display: block; }
  .verdict { margin-top: 16px; }
  .content { padding: 20px 20px 34px; }
  .metrics { grid-template-columns: repeat(2, 1fr); }
  .validation-panel-header { align-items: flex-start; flex-direction: column; gap: 3px; }
  .validation-table-wrap { overflow: visible; }
  .validation-table { min-width: 0; }
  .validation-table thead { display: none; }
  .validation-table,
  .validation-table tbody,
  .validation-table tr,
  .validation-table td { display: block; width: 100%; }
  .validation-table tr {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 5px 10px;
    padding: 10px 12px;
    border-top: 1px solid var(--border);
  }
  .validation-table tbody tr:first-child { border-top: 0; }
  .validation-table td { padding: 0; border: 0; }
  .validation-table td:first-child,
  .validation-table td:nth-child(3) { width: auto; }
  .validation-table td:nth-child(2) { grid-column: 1 / -1; color: var(--text-muted); }
  .validation-table td:nth-child(3) { grid-column: 2; grid-row: 1; }
  .validation-table td:nth-child(2)::before {
    margin-right: 5px;
    color: var(--text-strong);
    content: attr(data-label) ":";
    font-size: 0.68rem;
    font-weight: 780;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }
}

@media print {
  .layout { width: 100%; margin: 0; }
  .document { border: 0; box-shadow: none; }
  .hero { padding-top: 0; }
  .finding { break-inside: avoid; }
  .finding:not([open]) > .finding-body { display: block !important; }
  .finding summary::after { display: none; }
  .affected-files:not([open]) > .affected-files-body { display: block !important; }
  .affected-files summary::after { display: none; }
}
"""


COMMON_KEYWORDS = {
    "abstract", "as", "async", "await", "boolean", "break", "case", "catch", "class", "const",
    "continue", "default", "do", "double", "else", "enum", "export", "extends", "false", "final",
    "finally", "float", "for", "from", "function", "if", "implements", "import", "in", "instanceof",
    "int", "interface", "let", "long", "new", "null", "override", "package", "private", "protected",
    "public", "readonly", "record", "return", "sealed", "static", "string", "super", "switch",
    "synchronized", "this", "throws", "true", "try", "type", "undefined", "var", "void", "when",
    "while", "yield",
}

JAVA_BUILTINS = {
    "BigDecimal", "Boolean", "Builder", "Collections", "Exception", "Integer", "List", "LocalDate",
    "LocalDateTime", "Long", "Map", "Mono", "Objects", "Optional", "ResponseEntity", "Set", "String",
    "Stream", "Throwable", "UUID",
}

PYTHON_KEYWORDS = {
    "False", "None", "True", "and", "as", "assert", "async", "await", "break", "case",
    "class", "continue", "def", "del", "elif", "else", "except", "finally", "for", "from",
    "global", "if", "import", "in", "is", "lambda", "match", "nonlocal", "not", "or", "pass",
    "raise", "return", "try", "while", "with", "yield",
}

PYTHON_BUILTINS = {
    "bool", "bytes", "dict", "enumerate", "Exception", "filter", "float", "int", "len", "list",
    "map", "max", "min", "object", "open", "Path", "print", "range", "set", "str", "sum", "tuple",
    "type", "zip",
}


@dataclass
class Header:
    title: str
    subtitle: str
    metadata: list[tuple[str, str]]
    body_lines: list[str]


@dataclass
class FindingInfo:
    title: str
    lines: list[str]
    severity: str
    category: str
    finding_id: str
    file: str
    confidence: str
    action_required: str


@dataclass
class ValidationEntry:
    check: str
    status: str
    outcome: str
    status_key: str


STRUCTURED_FIELD_RE = re.compile(r"^\*\*(.+?):\*\*\s*(.*)$")


def plain_inline_value(value: str) -> str:
    value = value.strip()
    value = re.sub(r"`([^`\n]+)`", r"\1", value)
    for delimiter in ("**", "__", "*", "_"):
        if len(value) > len(delimiter) * 2 and value.startswith(delimiter) and value.endswith(delimiter):
            inner = value[len(delimiter) : -len(delimiter)]
            if delimiter not in inner:
                return inner
    return value


def finding_fields(lines: list[str]):
    in_fence = False
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
        elif not in_fence and (match := STRUCTURED_FIELD_RE.match(stripped)):
            yield index, match[1].strip().casefold(), match[2]


def severity_key(value: str) -> str:
    normalized = normalize_anchor_text(value).casefold().replace("_", "-").strip()
    if re.search(r"\b(?:blocker|blocking|critical|kritisch)\b", normalized):
        return "critical"
    if re.search(r"\b(?:mittel[- ]hoch|medium[- ]high)\b", normalized):
        return "medium-high"
    if re.search(r"\b(?:hoch|high)\b", normalized):
        return "high"
    if re.search(r"\b(?:major|mittel|medium|moderate|warning|warnung)\b", normalized):
        return "warning"
    if re.search(r"\b(?:info|informational|minor|niedrig|low|suggestion|hinweis)\b", normalized):
        return "suggestion"
    return "warning"


def action_required_key(value: str) -> str:
    normalized = normalize_anchor_text(value).casefold().replace("_", "-").strip()
    normalized = re.sub(r"[-\s]+", " ", normalized)
    if re.search(r"\b(?:vor merge|before merge|must fix|required|blocker|blocking)\b", normalized):
        return "before-merge"
    if re.search(r"\b(?:empfohlen|recommended|follow up|should fix)\b", normalized):
        return "recommended"
    if re.search(r"\b(?:optional|suggestion|hinweis|nice to have)\b", normalized):
        return "optional"
    return "info"


FINDING_SEVERITY_HEADING = re.compile(
    r"^\[\s*(kritisch|hoch|mittel[- ]hoch|mittel|niedrig|sehr niedrig|hinweis|"
    r"critical|blocker|high|medium[- ]high|medium|low|very low|warning|info|minor|major|suggestion)"
    r"\s*\]\s*\S",
    re.I,
)


def finding_info(title: str, lines: list[str]) -> FindingInfo:
    heading = FINDING_SEVERITY_HEADING.match(title)
    if heading:
        # rv-review can wrap the Bitbucket link onto the next line.
        lines = list(lines)
        for i, key, value in finding_fields(lines):
            if (
                key == "ort"
                and value.rstrip().endswith("·")
                and i + 1 < len(lines)
                and lines[i + 1].lstrip().startswith("[")
            ):
                lines[i:i + 2] = [lines[i].rstrip() + " " + lines[i + 1].lstrip()]
                break
    fields = {key: plain_inline_value(value) for _, key, value in finding_fields(lines)}
    severity = fields.get("schweregrad") or fields.get("severity") or (heading[1] if heading else "")
    return FindingInfo(
        title=title,
        lines=lines,
        severity=severity,
        category=fields.get("kategorie") or fields.get("category", ""),
        finding_id=fields.get("id", ""),
        file=fields.get("datei") or fields.get("file") or fields.get("ort", ""),
        confidence=fields.get("confidence") or fields.get("konfidenz") or fields.get("sicherheit", ""),
        action_required=(
            fields.get("handlungsbedarf")
            or fields.get("action required")
            or fields.get("action")
            or fields.get("priorität")
            or fields.get("priority", "")
        ),
    )


def split_file_references(value: str) -> list[str]:
    """Split top-level, whitespace-delimited file references into display rows."""
    references: list[str] = []
    current: list[str] = []
    square_depth = 0
    paren_depth = 0
    code_delimiter = ""
    index = 0
    while index < len(value):
        char = value[index]
        if char == "\\" and index + 1 < len(value):
            current.extend(value[index : index + 2])
            index += 2
            continue
        if char == "`":
            end = index + 1
            while end < len(value) and value[end] == "`":
                end += 1
            delimiter = value[index:end]
            if not code_delimiter:
                code_delimiter = delimiter
            elif delimiter == code_delimiter:
                code_delimiter = ""
            current.append(delimiter)
            index = end
            continue
        if not code_delimiter:
            if char == "[":
                square_depth += 1
            elif char == "]" and square_depth:
                square_depth -= 1
            elif char == "(":
                paren_depth += 1
            elif char == ")" and paren_depth:
                paren_depth -= 1
            elif (
                char in {",", ";"}
                and square_depth == 0
                and paren_depth == 0
                and index + 1 < len(value)
                and value[index + 1].isspace()
            ):
                reference = "".join(current).strip()
                if reference:
                    references.append(reference)
                current.clear()
                index += 1
                while index < len(value) and value[index].isspace():
                    index += 1
                continue
        current.append(char)
        index += 1
    reference = "".join(current).strip()
    if reference:
        references.append(reference)
    return references


def render_file_references(value: str) -> str:
    items = "".join(f"<li>{inline_markdown(reference)}</li>" for reference in split_file_references(value))
    return f'<div class="finding-file"><ul class="finding-files">{items}</ul></div>'


def is_finding_section(title: str) -> bool:
    normalized = normalize_anchor_text(title).strip()
    return bool(re.match(r"^(?:\d+[.)]\s*)?(?:befunde?|findings?)\b", normalized, re.I))


def is_finding_title(title: str, *, in_findings: bool = False) -> bool:
    normalized = normalize_anchor_text(title).casefold()
    return not is_affected_files_title(title) and (
        in_findings
        or normalized.startswith(("befund ", "finding "))
        or bool(FINDING_SEVERITY_HEADING.match(title))
    )


def collect_nested_lines(lines: list[str], index: int) -> tuple[list[str], int]:
    nested: list[str] = []
    in_fence = False
    while index < len(lines):
        stripped = lines[index].strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
        elif not in_fence and stripped.startswith(("### ", "## ")):
            break
        nested.append(lines[index])
        index += 1
    return nested, index


def collect_findings(lines: list[str]) -> list[FindingInfo]:
    findings: list[FindingInfo] = []
    index = 0
    in_fence = False
    in_findings = False
    while index < len(lines):
        stripped = lines[index].strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
        if not in_fence and stripped.startswith("## "):
            in_findings = is_finding_section(stripped[3:])
        if not in_fence and stripped.startswith("### ") and is_finding_title(
            stripped[4:].strip(), in_findings=in_findings
        ):
            title = stripped[4:].strip()
            nested, index = collect_nested_lines(lines, index + 1)
            findings.append(finding_info(title, nested))
            continue
        index += 1
    return findings


def metadata_map(header: Header) -> dict[str, str]:
    return {label.casefold(): plain_inline_value(value) for label, value in header.metadata}


def document_language(metadata: dict[str, str], lines: list[str]) -> str:
    declared = metadata.get("language") or metadata.get("sprache")
    if declared and re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", declared):
        return declared
    german_markers = re.compile(
        r"\b(?:befund\w*|beschreibung\w*|empfehlung\w*|fazit|kategorie\w*|schweregrad\w*|"
        r"änderung\w*|validierungsstatus|handlungsbedarf|warum relevant|dateien geprüft|so prüfst du es)\b",
        re.I,
    )
    return "de" if any(german_markers.search(line) for line in lines) else "en"


def verdict_style(verdict: str) -> str:
    normalized = re.sub(r"\s+", " ", verdict.casefold()).strip()
    if re.search(r"\b(?:not approved|not approve|nicht freigegeben)\b", normalized):
        return "changes"
    if re.search(
        r"\b(?:changes? (?:requested|required)|change requested|required changes?|abgelehnt|änderung(?:en)? erforderlich)\b",
        normalized,
    ):
        return "changes"
    if re.search(
        r"\b(?:after (?:fix|fixing|addressing|resolving)|once .*\b(?:fixed|resolved)|nach (?:behebung|korrektur))\b",
        normalized,
    ):
        return "changes"
    if re.search(
        r"\b(?:conditionally|pending|once|after|if|when|provided|assuming|subject to|sobald|wenn|unter vorbehalt|vorbehaltlich)\b",
        normalized,
    ):
        return "discussion"
    if any(word in normalized for word in ("discussion", "diskussion", "needs review", "rückfrage")):
        return "discussion"
    canonical = normalized.strip(" .!…")
    if canonical in {"approved", "approve", "freigegeben"}:
        return "approved"
    return "changes"


def derived_verdict(
    counts: dict[str, int],
    validation_entries: list[ValidationEntry],
    language: str,
) -> str:
    german = language.casefold().startswith("de")
    validation_states = {entry.status_key for entry in validation_entries}
    if counts["blocking"] or "fail" in validation_states:
        return "Änderungen erforderlich" if german else "Changes requested"
    if not validation_entries:
        return "Rückfrage" if german else "Needs discussion"
    if counts["warning"] or validation_states.intersection({"warning", "skipped", "info"}):
        return "Rückfrage" if german else "Needs discussion"
    return "Freigegeben" if german else "Approved"


def validation_status_key(value: str) -> str:
    normalized = normalize_anchor_text(plain_inline_value(value)).casefold()
    zero_failure_pattern = (
        r"\b(?:0|zero|no|kein(?:e|en)?)\s+"
        r"(?:(?:tests?|whitespace|nachgewiesene[nr]?|proven)\s*[- ]?)?"
        r"(?:fehlgeschlagen|failed|fail(?:ure)?s?|errors?|fehler|nicht bestanden)\b"
    )
    has_zero_failures = bool(re.search(zero_failure_pattern, normalized))
    without_zero_failures = re.sub(
        zero_failure_pattern,
        "",
        normalized,
    )
    environment_blocked = re.search(
        r"\b(?:umgebungsblocker|environment blocker|"
        r"(?:backend|keycloak|service|server|database|datenbank|identity provider|identitätsanbieter|idp)"
        r"\b.{0,50}\b(?:nicht erreichbar|nicht verfügbar|not reachable|unreachable|unavailable|"
        r"not available|connection refused|verbindung abgelehnt))",
        normalized,
    )
    not_executed = re.search(
        r"\b(?:nicht ausgeführt|wurde nicht ausgeführt|nicht gestartet|"
        r"not run|not executed|did not run|was not run|not started|"
        r"skipped|übersprungen|command not found|befehl nicht gefunden)\b",
        normalized,
    )
    if environment_blocked or not_executed:
        return "skipped"
    if re.search(
        r"\b(?:fehlgeschlagen|failed|fail(?:ure)?s?|errors?|fehler|nicht bestanden)\b",
        without_zero_failures,
    ):
        return "fail"
    successful = re.search(r"\b(?:erfolgreich|success|successful|passed|bestanden|erkannt|green)\b", normalized)
    lifecycle_only = re.search(r"\b(?:offen|beendet|terminated|stayed open|remained open)\b", normalized)
    material_warning = re.search(r"\b(?:budgetwarnung|budget warning|abgebrochen|incomplete|unvollständig)\b", normalized)
    if successful and lifecycle_only and not material_warning:
        return "pass"
    if re.search(r"\b(?:warnung|budgetwarnung|warning|offen|abgebrochen|beendet|incomplete|unvollständig)\b", normalized):
        return "warning"
    if successful:
        return "pass"
    if has_zero_failures:
        return "pass"
    return "info"


def explicit_validation_status_key(value: str) -> str | None:
    normalized = normalize_anchor_text(plain_inline_value(value)).casefold().strip()
    normalized = re.sub(r"\s+", " ", normalized)
    labels = {
        "erfolgreich": "pass",
        "passed": "pass",
        "success": "pass",
        "successful": "pass",
        "warnung": "warning",
        "warning": "warning",
        "fehlgeschlagen": "fail",
        "failed": "fail",
        "failure": "fail",
        "nicht ausgeführt": "skipped",
        "not run": "skipped",
        "not executed": "skipped",
        "skipped": "skipped",
        "info": "info",
    }
    return labels.get(normalized)


def validation_status_label(status_key: str, language: str) -> str:
    german = language.casefold().startswith("de")
    labels = {
        "pass": ("Erfolgreich", "Passed"),
        "warning": ("Warnung", "Warning"),
        "fail": ("Fehlgeschlagen", "Failed"),
        "skipped": ("Nicht ausgeführt", "Not run"),
        "info": ("Info", "Info"),
    }
    return labels[status_key][0 if german else 1]


def split_validation_item(item: str) -> tuple[str, str]:
    item = item.strip().rstrip(".")
    if ":" in item:
        check, outcome = item.split(":", 1)
        return check.strip(), outcome.strip()
    skipped = re.match(r"^(.*?)(\s+(?:nicht ausgeführt|not run|not executed)\b.*)$", item, re.I)
    if skipped:
        return skipped.group(1).strip(), skipped.group(2).strip()
    return item, item


def validation_entries_from_text(value: str, language: str) -> list[ValidationEntry]:
    entries: list[ValidationEntry] = []
    for item in re.split(r";\s*", plain_inline_value(value)):
        if not item.strip():
            continue
        check, outcome = split_validation_item(item)
        status_key = validation_status_key(outcome)
        entries.append(
            ValidationEntry(
                check=check,
                status=validation_status_label(status_key, language),
                outcome=outcome,
                status_key=status_key,
            )
        )
    return entries


def is_validation_title(title: str) -> bool:
    normalized = normalize_anchor_text(title).casefold().strip()
    normalized = re.sub(r"^\d+[.)]?\s*", "", normalized)
    return normalized in {
        "validierung", "validierungsstatus", "validation", "validation status", "teststand", "test status"
    }


def extract_validation_section(lines: list[str]) -> tuple[str | None, list[str], list[str]]:
    in_fence = False
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            index += 1
            continue
        if not in_fence and stripped.startswith("## ") and is_validation_title(stripped[3:].strip()):
            title = stripped[3:].strip()
            section_start = index
            section_lines: list[str] = []
            index += 1
            section_fence = False
            while index < len(lines):
                current = lines[index].strip()
                if current.startswith("```"):
                    section_fence = not section_fence
                elif not section_fence and current.startswith("## "):
                    break
                section_lines.append(lines[index])
                index += 1
            return title, section_lines, lines[:section_start] + lines[index:]
        index += 1
    return None, [], lines


def split_markdown_table_row(line: str) -> list[str]:
    """Split one Markdown table row while preserving inline-code and escaped pipes."""
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        preceding_backslashes = 0
        cursor = len(text) - 2
        while cursor >= 0 and text[cursor] == "\\":
            preceding_backslashes += 1
            cursor -= 1
        if preceding_backslashes % 2 == 0:
            text = text[:-1]

    cells: list[str] = []
    current: list[str] = []
    code_delimiter = ""
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text) and text[index + 1] == "|":
            current.append("|")
            index += 2
            continue
        if char == "`":
            end = index + 1
            while end < len(text) and text[end] == "`":
                end += 1
            delimiter = text[index:end]
            if not code_delimiter:
                code_delimiter = delimiter
            elif delimiter == code_delimiter:
                code_delimiter = ""
            current.append(delimiter)
            index = end
            continue
        if char == "|" and not code_delimiter:
            cells.append("".join(current).strip())
            current.clear()
        else:
            current.append(char)
        index += 1
    cells.append("".join(current).strip())
    return cells


def is_markdown_table_separator(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def validation_entries_from_section(lines: list[str], language: str) -> list[ValidationEntry]:
    table_lines: list[str] = []
    for index, line in enumerate(lines):
        if line.strip().startswith("|"):
            cursor = index
            while cursor < len(lines) and lines[cursor].strip().startswith("|"):
                table_lines.append(lines[cursor])
                cursor += 1
            break

    if table_lines:
        rows: list[list[str]] = []
        for line in table_lines:
            cells = split_markdown_table_row(line)
            if is_markdown_table_separator(cells):
                continue
            rows.append(cells)
        header_cells = [normalize_anchor_text(plain_inline_value(cell)).casefold() for cell in rows[0]] if rows else []

        def header_index(names: set[str], fallback: int) -> int:
            return next((index for index, cell in enumerate(header_cells) if cell in names), fallback)

        check_index = header_index({"prüfung", "check"}, 0)
        status_index = header_index({"status"}, 1)
        outcome_index = header_index({"ergebnis", "outcome", "result"}, 2)
        entries: list[ValidationEntry] = []
        for cells in rows[1:]:
            if not cells or not cells[0]:
                continue
            if len(cells) >= 3 and max(check_index, status_index, outcome_index) < len(cells):
                check = cells[check_index]
                status = cells[status_index]
                outcome = cells[outcome_index]
                status_key = explicit_validation_status_key(status)
                if status_key is None:
                    status_key = validation_status_key(f"{status} {outcome}")
                    status = validation_status_label(status_key, language)
                else:
                    status = plain_inline_value(status)
            elif len(cells) == 2:
                check, outcome = cells
                status_key = validation_status_key(outcome)
                status = validation_status_label(status_key, language)
            else:
                check, outcome = split_validation_item(cells[0])
                status_key = validation_status_key(outcome)
                status = validation_status_label(status_key, language)
            entries.append(ValidationEntry(check, status, outcome, status_key))
        return entries

    items = [re.sub(r"^-\s+", "", line.strip()) for line in lines if re.match(r"^-\s+", line.strip())]
    if items:
        return validation_entries_from_text("; ".join(items), language)
    paragraph = " ".join(line.strip() for line in lines if line.strip())
    return validation_entries_from_text(paragraph, language) if paragraph else []


def validation_summary(entries: list[ValidationEntry], language: str) -> str:
    counts = {key: sum(entry.status_key == key for entry in entries) for key in ("pass", "warning", "fail", "skipped", "info")}
    german = language.casefold().startswith("de")
    labels = {
        "pass": (("erfolgreich", "erfolgreich"), ("passed", "passed")),
        "warning": (("Warnung", "Warnungen"), ("warning", "warnings")),
        "fail": (("fehlgeschlagen", "fehlgeschlagen"), ("failed", "failed")),
        "skipped": (("nicht ausgeführt", "nicht ausgeführt"), ("not run", "not run")),
        "info": (("informativ", "informativ"), ("informational", "informational")),
    }
    parts = []
    for key, count in counts.items():
        if count:
            localized = labels[key][0 if german else 1]
            parts.append(f"{count} {localized[0 if count == 1 else 1]}")
    return " · ".join(parts)


def render_validation_panel(entries: list[ValidationEntry], language: str) -> str:
    if not entries:
        return ""
    german = language.casefold().startswith("de")
    headers = ("Prüfung", "Ergebnis", "Status") if german else ("Check", "Outcome", "Status")
    title = "Validierungsstatus" if german else "Validation status"
    rows = []
    for entry in entries:
        rows.append(
            "<tr>"
            f'<td data-label="{html.escape(headers[0], quote=True)}">{inline_markdown(entry.check)}</td>'
            f'<td data-label="{html.escape(headers[1], quote=True)}">{inline_markdown(entry.outcome)}</td>'
            f'<td data-label="{html.escape(headers[2], quote=True)}"><span class="validation-badge validation-{entry.status_key}">{inline_markdown(entry.status)}</span></td>'
            "</tr>"
        )
    return (
        '<section class="validation-panel" aria-labelledby="validation-status-title">'
        '<div class="validation-panel-header">'
        f'<h2 id="validation-status-title">{title}</h2>'
        f'<span class="validation-summary">{html.escape(validation_summary(entries, language))}</span>'
        "</div>"
        '<div class="validation-table-wrap"><table class="validation-table">'
        '<colgroup><col><col><col></colgroup><thead><tr>'
        + "".join(f"<th>{html.escape(header)}</th>" for header in headers)
        + "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div></section>"
    )


def is_affected_files_title(title: str) -> bool:
    normalized = normalize_anchor_text(title).casefold().strip()
    normalized = re.sub(r"^\d+[.)]?\s*", "", normalized)
    return normalized in {"betroffene dateien", "affected files", "changed files"}


def affected_file_count(lines: list[str]) -> int | None:
    target_heading = False
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if stripped.startswith("### "):
            target_heading = is_affected_files_title(stripped[4:].strip())
            index += 1
            continue
        if stripped.startswith("## "):
            target_heading = False
        if target_heading and stripped.startswith("|"):
            table_lines: list[str] = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                table_lines.append(lines[index])
                index += 1
            data_rows = [
                line for line in table_lines[1:]
                if not is_markdown_table_separator(split_markdown_table_row(line))
            ]
            return len(data_rows)
        index += 1
    return None


def normalize_anchor_text(text: str) -> str:
    return (
        text.replace("\u00a0", " ")
        .replace("\u2010", "-")
        .replace("\u2011", "-")
        .replace("\u2012", "-")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2212", "-")
        .replace("\u2026", "...")
        .replace("\u2192", "->")
    )


def slugify(text: str, used: set[str]) -> str:
    slug = normalize_anchor_text(text).lower()
    slug = re.sub(r"`([^`]+)`", r"\1", slug)
    slug = re.sub(r"<[^>]+>", "", slug)
    slug = re.sub(r"[^a-z0-9]+", "-", slug).strip("-")
    slug = slug or "section"
    original = slug
    suffix = 2
    while slug in used:
        slug = f"{original}-{suffix}"
        suffix += 1
    used.add(slug)
    return slug


def _looks_like_globstar(text: str, index: int) -> bool:
    """Return whether ``**`` at index belongs to a path glob inside strong text."""
    if index == 0 or text[index - 1] not in "/\\":
        return False

    next_delimiter = text.find("**", index + 2)
    if next_delimiter == -1:
        return False

    # A glob token and its eventual closing strong delimiter remain in the same
    # whitespace-free path expression, for example ``e2e/**/*.ts**``.
    return not any(char.isspace() for char in text[index + 2 : next_delimiter])


def _find_strong_end(text: str, start: int) -> int:
    index = start
    while index < len(text) - 1:
        if text[index] == "`":
            code_end = text.find("`", index + 1)
            if code_end != -1:
                index = code_end + 1
                continue

        if text.startswith("**", index):
            if _looks_like_globstar(text, index):
                index += 2
                continue
            return index
        index += 1
    return -1


def safe_link_target(target: str) -> str | None:
    target = target.strip()
    if not target or target.startswith("//") or any(ord(char) < 32 for char in target):
        return None
    try:
        scheme = urlsplit(target).scheme.casefold()
    except ValueError:
        return None
    if scheme and scheme not in {"file", "http", "https", "mailto"}:
        return None
    return target


def find_link_target_end(text: str, start: int) -> int:
    depth = 1
    index = start
    while index < len(text):
        if text[index] == "\\" and index + 1 < len(text):
            index += 2
            continue
        if text[index] == "(":
            depth += 1
        elif text[index] == ")":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return -1


INLINE_IMAGE_TARGET = re.compile(r"data:image/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/]+={0,2}")


def inline_markdown(text: str) -> str:
    parts: list[str] = []
    index = 0
    plain_start = 0

    while index < len(text):
        if text.startswith("![", index):
            label_end = text.find("](", index + 2)
            target_end = find_link_target_end(text, label_end + 2) if label_end != -1 else -1
            if target_end != -1:
                parts.append(html.escape(text[plain_start:index]))
                target = text[label_end + 2:target_end].strip()
                if INLINE_IMAGE_TARGET.fullmatch(target):
                    alt = html.escape(text[index + 2:label_end], quote=True)
                    parts.append(f'<img class="review-image" alt="{alt}" src="{target}">')
                else:
                    parts.append(html.escape(text[index:target_end + 1]))
                index = plain_start = target_end + 1
                continue
        if text[index] == "[":
            label_end = text.find("](", index + 1)
            target_end = find_link_target_end(text, label_end + 2) if label_end != -1 else -1
            if label_end > index + 1 and target_end != -1:
                target = safe_link_target(text[label_end + 2 : target_end])
                if target is not None:
                    parts.append(html.escape(text[plain_start:index]))
                    label = inline_markdown(text[index + 1 : label_end])
                    parts.append(f'<a href="{html.escape(target, quote=True)}">{label}</a>')
                    index = target_end + 1
                    plain_start = index
                    continue

        if text[index] == "`":
            code_end = text.find("`", index + 1)
            if code_end != -1:
                parts.append(html.escape(text[plain_start:index]))
                parts.append(f"<code>{html.escape(text[index + 1 : code_end])}</code>")
                index = code_end + 1
                plain_start = index
                continue

        if text.startswith("**", index):
            strong_end = _find_strong_end(text, index + 2)
            if strong_end > index + 2:
                parts.append(html.escape(text[plain_start:index]))
                parts.append(
                    f"<strong>{inline_markdown(text[index + 2 : strong_end])}</strong>"
                )
                index = strong_end + 2
                plain_start = index
                continue

        index += 1

    parts.append(html.escape(text[plain_start:]))
    return "".join(parts)


def highlight_c_like(code: str) -> str:
    source = code
    token_re = re.compile(
        r"(//[^\n]*|/\*.*?\*/|@[A-Za-z_][\w.]*|'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`(?:\\.|[^`\\])*`|\b\d+(?:\.\d+)?\b|\b[A-Za-z_$][\w$]*\b|[{}()[\].,;:<>/=+\-*|&!?])",
        re.S,
    )
    parts: list[str] = []
    pos = 0
    for match in token_re.finditer(source):
        if match.start() > pos:
            parts.append(html.escape(source[pos : match.start()]))
        token = match.group(0)
        if token.startswith("//") or token.startswith("/*"):
            cls = "tok-comment"
        elif token.startswith("@"):
            cls = "tok-attr"
        elif token[0] in {"'", '"', "`"}:
            cls = "tok-string"
        elif token in COMMON_KEYWORDS:
            cls = "tok-keyword"
        elif token in JAVA_BUILTINS:
            cls = "tok-builtin"
        elif re.fullmatch(r"\d+(?:\.\d+)?", token):
            cls = "tok-number"
        elif re.fullmatch(r"[{}()[\].,;:<>/=+\-*|&!?]", token):
            cls = "tok-punc"
        else:
            parts.append(html.escape(token))
            pos = match.end()
            continue
        parts.append(f'<span class="{cls}">{html.escape(token)}</span>')
        pos = match.end()
    parts.append(html.escape(source[pos:]))
    return "".join(parts)


def highlight_python(code: str) -> str:
    string_pattern = (
        r"(?:[rRuUbBfF]{0,2})(?:"
        r"'''(?:\\.|[^\\])*?'''"
        r'|"""(?:\\.|[^\\])*?"""'
        r"|'(?:\\.|[^'\\])*'"
        r'|"(?:\\.|[^"\\])*")'
    )
    token_re = re.compile(
        r"(#.*?$|" + string_pattern + r"|\b\d+(?:\.\d+)?\b|\b[A-Za-z_]\w*\b|[{}()[\].,;:<>/=+\-*|&!?@])",
        re.M | re.S,
    )
    parts: list[str] = []
    pos = 0
    for match in token_re.finditer(code):
        if match.start() > pos:
            parts.append(html.escape(code[pos : match.start()]))
        token = match.group(0)
        if token.startswith("#"):
            cls = "tok-comment"
        elif re.match(r"^[rRuUbBfF]{0,2}(?:'''|\"\"\"|'|\")", token):
            cls = "tok-string"
        elif token in PYTHON_KEYWORDS:
            cls = "tok-keyword"
        elif token in PYTHON_BUILTINS:
            cls = "tok-builtin"
        elif re.fullmatch(r"\d+(?:\.\d+)?", token):
            cls = "tok-number"
        elif re.fullmatch(r"[{}()[\].,;:<>/=+\-*|&!?@]", token):
            cls = "tok-punc"
        else:
            parts.append(html.escape(token))
            pos = match.end()
            continue
        parts.append(f'<span class="{cls}">{html.escape(token)}</span>')
        pos = match.end()
    parts.append(html.escape(code[pos:]))
    return "".join(parts)


def highlight_html(code: str) -> str:
    text = code
    out: list[str] = []
    pos = 0
    tag_re = re.compile(r"<!--.*?-->|</?[A-Za-z0-9_.:-]+(?:\s+[^<>]*?)?/?>", re.S)
    attr_re = re.compile(r"([:@#*\[\]\(\)A-Za-z0-9_.-]+)(\s*=\s*)(\"[^\"]*\"|'[^']*')?")
    for match in tag_re.finditer(text):
        out.append(html.escape(text[pos : match.start()]))
        tag = match.group(0)
        if tag.startswith("<!--"):
            out.append(f'<span class="tok-comment">{html.escape(tag)}</span>')
        else:
            name_match = re.match(r"(</?)([A-Za-z0-9_.:-]+)(.*?)(/?>)$", tag, re.S)
            if not name_match:
                out.append(html.escape(tag))
            else:
                open_part, tag_name, attrs, close_part = name_match.groups()
                out.append(f'<span class="tok-punc">{html.escape(open_part)}</span>')
                out.append(f'<span class="tok-tag">{html.escape(tag_name)}</span>')
                attr_pos = 0
                for attr_match in attr_re.finditer(attrs):
                    out.append(html.escape(attrs[attr_pos : attr_match.start()]))
                    name, eq, value = attr_match.groups()
                    out.append(f'<span class="tok-attr">{html.escape(name)}</span>')
                    if eq:
                        out.append(f'<span class="tok-punc">{html.escape(eq)}</span>')
                    if value:
                        out.append(f'<span class="tok-string">{html.escape(value)}</span>')
                    attr_pos = attr_match.end()
                out.append(html.escape(attrs[attr_pos:]))
                out.append(f'<span class="tok-punc">{html.escape(close_part)}</span>')
        pos = match.end()
    out.append(html.escape(text[pos:]))
    highlighted = "".join(out)
    highlighted = re.sub(r"(@(?:if|for|else|switch|case|default)\b)", r'<span class="tok-keyword">\1</span>', highlighted)
    highlighted = re.sub(r"(\{\{.*?\}\})", r'<span class="tok-string">\1</span>', highlighted)
    return highlighted


def highlight_css(code: str) -> str:
    escaped = html.escape(code)
    escaped = re.sub(r"(/\*.*?\*/)", r'<span class="tok-comment">\1</span>', escaped, flags=re.S)
    escaped = re.sub(r"([.#]?[A-Za-z_-][\w-]*)(\s*:)", r'<span class="tok-attr">\1</span>\2', escaped)
    escaped = re.sub(r"(:\s*)([^;{}]+)", r'\1<span class="tok-string">\2</span>', escaped)
    return escaped


def highlight_shell(code: str) -> str:
    source = code
    token_re = re.compile(r"(#[^\n]*|'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|\b(?:if|then|else|fi|for|do|done|case|esac|export|set|cd|echo|python3?|mvn|gradle|npm|pnpm|git)\b|--?[A-Za-z0-9][\w-]*)")
    parts: list[str] = []
    pos = 0
    for match in token_re.finditer(source):
        if match.start() > pos:
            parts.append(html.escape(source[pos : match.start()]))
        token = match.group(0)
        if token.startswith("#"):
            cls = "tok-comment"
        elif token[0] in {"'", '"'}:
            cls = "tok-string"
        elif token.startswith("-"):
            cls = "tok-attr"
        else:
            cls = "tok-keyword"
        parts.append(f'<span class="{cls}">{html.escape(token)}</span>')
        pos = match.end()
    parts.append(html.escape(source[pos:]))
    return "".join(parts)


def highlight_sql(code: str) -> str:
    source = code
    token_re = re.compile(r"(--[^\n]*|'(?:''|[^'])*'|\b(?:select|from|where|join|left|right|inner|outer|on|group|by|order|insert|update|delete|create|alter|drop|table|index|into|values|set|and|or|null|not|exists|case|when|then|else|end)\b|\b\d+(?:\.\d+)?\b)", re.I)
    parts: list[str] = []
    pos = 0
    for match in token_re.finditer(source):
        if match.start() > pos:
            parts.append(html.escape(source[pos : match.start()]))
        token = match.group(0)
        if token.startswith("--"):
            cls = "tok-comment"
        elif token.startswith("'"):
            cls = "tok-string"
        elif re.fullmatch(r"\d+(?:\.\d+)?", token):
            cls = "tok-number"
        else:
            cls = "tok-keyword"
        parts.append(f'<span class="{cls}">{html.escape(token)}</span>')
        pos = match.end()
    parts.append(html.escape(source[pos:]))
    return "".join(parts)


def highlight_code(code: str, lang: str) -> str:
    lang = lang.lower().strip()
    if lang in {"py", "py3", "python", "python3"}:
        return highlight_python(code)
    if lang in {"html", "xml", "angular"}:
        return highlight_html(code)
    if lang in {"css", "scss", "sass", "less"}:
        return highlight_css(code)
    if lang in {"sh", "shell", "bash", "zsh"}:
        return highlight_shell(code)
    if lang in {"sql", "postgres", "mysql"}:
        return highlight_sql(code)
    if lang in {"ts", "tsx", "typescript", "js", "jsx", "javascript", "java", "kt", "kotlin", "cs", "csharp", "c", "cpp", "go", "swift", "json", "jsonc"}:
        return highlight_c_like(code)
    return html.escape(code)


def parse_header(markdown: str) -> Header:
    lines = markdown.splitlines()
    has_title = bool(lines and lines[0].startswith("# "))
    raw_title = lines[0][2:].strip() if has_title else "Code Review"
    title = raw_title
    subtitle = ""
    title_parts = re.split(r"\s+(?:-|\u2013|\u2014)\s+", title, maxsplit=1)
    if len(title_parts) == 2:
        title, subtitle = title_parts
    metadata: list[tuple[str, str]] = []
    body_start = index = int(has_title)
    meta_re = re.compile(r"^\*\*(.+?):\*\*\s*(.+)$")
    while index < len(lines):
        stripped = lines[index].strip()
        if stripped == "---":
            body_start = index + 1
            break
        match = meta_re.match(stripped)
        if match:
            metadata.append((match.group(1), match.group(2)))
            body_start = index + 1
            index += 1
            continue
        if not stripped:
            body_start = index + 1
            index += 1
            continue
        body_start = index
        break
    return Header(title, subtitle, metadata, lines[body_start:])


def parse_table(lines: list[str]) -> str:
    parsed: list[list[str]] = []
    for line in lines:
        cells = split_markdown_table_row(line)
        if is_markdown_table_separator(cells):
            continue
        parsed.append(cells)
    if not parsed:
        return ""
    header, *body = parsed
    thead = "".join(f"<th>{inline_markdown(cell)}</th>" for cell in header)
    rows = []
    for row in body:
        rows.append("<tr>" + "".join(f"<td>{inline_markdown(cell)}</td>" for cell in row) + "</tr>")
    return f'<div class="table-wrap"><table><thead><tr>{thead}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def finding_is_high(title: str, lines: list[str]) -> bool:
    severity_re = re.compile(r"^\*\*(?:Schweregrad|Severity):\*\*\s*(.+)$", re.I)
    for line in lines:
        match = severity_re.match(line.strip())
        if match:
            severity = re.sub(r"[`*_]", "", match.group(1)).casefold()
            return bool(re.search(r"\b(?:hoch|high|critical)\b", severity))

    normalized_title = normalize_anchor_text(title).casefold()
    return "haupt" in normalized_title or bool(
        re.search(r"\b(?:hoch|high|critical)\b", normalized_title)
    )


def render_blocks(
    lines: list[str],
    used_anchors: set[str],
    *,
    inner: bool = False,
) -> str:
    blocks: list[str] = []
    paragraph_lines: list[str] = []
    index = 0
    section_open = False
    in_findings = False

    def flush_paragraph() -> None:
        if paragraph_lines:
            text = " ".join(line.strip() for line in paragraph_lines)
            blocks.append(f"<p>{inline_markdown(text)}</p>")
            paragraph_lines.clear()

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            flush_paragraph()
            index += 1
            continue
        if stripped == "---":
            flush_paragraph()
            blocks.append("<hr>")
            index += 1
            continue
        if stripped.startswith("```"):
            flush_paragraph()
            lang = stripped.strip("`").strip().lower()
            index += 1
            code_lines: list[str] = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code_lines.append(lines[index])
                index += 1
            if index < len(lines):
                index += 1
            code = "\n".join(code_lines)
            lang_class = f"language-{html.escape(lang)}" if lang else ""
            blocks.append(f'<div class="pre-wrap"><pre><code class="{lang_class}">{highlight_code(code, lang)}</code></pre></div>')
            continue
        if stripped.startswith("|"):
            flush_paragraph()
            table_lines: list[str] = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                table_lines.append(lines[index])
                index += 1
            blocks.append(parse_table(table_lines))
            continue
        if re.match(r"^-\s+", stripped):
            flush_paragraph()
            items: list[str] = []
            while index < len(lines) and re.match(r"^-\s+", lines[index].strip()):
                items.append(re.sub(r"^-\s+", "", lines[index].strip()))
                index += 1
            blocks.append("<ul>" + "".join(f"<li>{inline_markdown(item)}</li>" for item in items) + "</ul>")
            continue
        if re.match(r"^\d+\.\s+", stripped):
            flush_paragraph()
            items = []
            while index < len(lines) and re.match(r"^\d+\.\s+", lines[index].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[index].strip()))
                index += 1
            blocks.append("<ol>" + "".join(f"<li>{inline_markdown(item)}</li>" for item in items) + "</ol>")
            continue
        if stripped.startswith("## "):
            flush_paragraph()
            title = stripped[3:].strip()
            in_findings = is_finding_section(title)
            anchor = slugify(title, used_anchors)
            if inner:
                blocks.append(f'<h2 id="{anchor}">{inline_markdown(title)}</h2>')
            else:
                if section_open:
                    blocks.append("</section>")
                blocks.append(f'<section class="section" id="{anchor}"><h2>{inline_markdown(title)}</h2>')
                section_open = True
            index += 1
            continue
        if stripped.startswith("#### "):
            flush_paragraph()
            title = stripped[5:].strip()
            anchor = slugify(title, used_anchors)
            blocks.append(f'<h4 id="{anchor}">{inline_markdown(title)}</h4>')
            index += 1
            continue
        if stripped.startswith("### "):
            flush_paragraph()
            title = stripped[4:].strip()
            if is_affected_files_title(title):
                anchor = slugify(title, used_anchors)
                nested, index = collect_nested_lines(lines, index + 1)
                while nested and nested[-1].strip() in {"", "---"}:
                    nested.pop()
                file_count = affected_file_count([f"### {title}", *nested]) or 0
                if "dateien" in title.casefold():
                    file_noun = "Datei" if file_count == 1 else "Dateien"
                else:
                    file_noun = "file" if file_count == 1 else "files"
                count_label = f"{file_count} {file_noun}"
                blocks.append(
                    f'<details class="affected-files" id="{anchor}">'
                    '<summary><div class="affected-files-heading">'
                    f'<h3>{inline_markdown(title)}</h3>'
                    f'<span class="affected-files-count">{html.escape(count_label)}</span>'
                    '</div></summary>'
                    f'<div class="affected-files-body">{render_blocks(nested, used_anchors, inner=True)}</div>'
                    '</details>'
                )
                continue
            if is_finding_title(title, in_findings=in_findings):
                anchor = slugify(title, used_anchors)
                nested, index = collect_nested_lines(lines, index + 1)
                while nested and nested[-1].strip() in {"", "---"}:
                    nested.pop()
                info = finding_info(title, nested)
                legacy_severity = "Hoch" if finding_is_high(title, nested) else "Niedrig"
                severity = severity_key(info.severity or legacy_severity)
                action_key = action_required_key(info.action_required)
                known_fields = {
                    "kategorie", "category", "schweregrad", "severity", "id",
                    "datei", "file", "ort", "confidence", "konfidenz", "sicherheit",
                    "handlungsbedarf", "action required", "action", "priorität", "priority",
                }
                fields = {i: key for i, key, _ in finding_fields(info.lines)}
                body_lines = [line for i, line in enumerate(info.lines) if fields.get(i) not in known_fields]
                german_finding = title.casefold().startswith("befund ") or any(
                    key in {"kategorie", "schweregrad", "datei", "ort", "sicherheit", "handlungsbedarf"}
                    for key in fields.values()
                )
                tags = []
                if info.action_required:
                    tags.append(
                        f'<span class="action-badge action-{action_key}">{html.escape(info.action_required)}</span>'
                    )
                if info.severity:
                    tags.append(f'<span class="severity-badge">{html.escape(info.severity)}</span>')
                if info.finding_id:
                    tags.append(f'<span class="finding-id">{html.escape(info.finding_id)}</span>')
                facts = []
                if info.category:
                    label = "Kategorie" if german_finding else "Category"
                    facts.append(f'<span>{label} <strong>{html.escape(info.category)}</strong></span>')
                if info.confidence:
                    label = "Sicherheit" if german_finding else "Confidence"
                    facts.append(f'<span>{label} <strong>{html.escape(info.confidence)}</strong></span>')
                file_html = render_file_references(info.file) if info.file else ""
                facts_html = f'<div class="finding-facts">{"".join(facts)}</div>' if facts else ""
                open_attr = " open" if (
                    action_key == "before-merge"
                    or severity in {"critical", "high"}
                ) else ""
                action_class = f" action-{action_key}" if action_key != "info" else ""
                blocks.append(
                    f'<details class="finding severity-{severity}{action_class}" id="{anchor}"{open_attr}>'
                    '<summary><div class="finding-heading">'
                    f'<div class="finding-tags">{"".join(tags)}</div>'
                    f'<h3 class="finding-title">{inline_markdown(title)}</h3>'
                    f'{file_html}</div></summary>'
                    f'<div class="finding-body">{facts_html}{render_blocks(body_lines, used_anchors, inner=True)}</div>'
                    "</details>"
                )
                continue
            anchor = slugify(title, used_anchors)
            blocks.append(f'<h3 id="{anchor}">{inline_markdown(title)}</h3>')
            index += 1
            continue
        paragraph_lines.append(stripped)
        index += 1

    flush_paragraph()
    if section_open:
        blocks.append("</section>")
    return "".join(blocks)


def review_validation(header: Header, language: str) -> tuple[list[ValidationEntry], list[str]]:
    _, validation_lines, report_lines = extract_validation_section(header.body_lines)
    entries = validation_entries_from_section(validation_lines, language)
    if not entries:
        metadata = metadata_map(header)
        legacy_status = metadata.get("teststand") or metadata.get("tests")
        if legacy_status:
            entries = validation_entries_from_text(legacy_status, language)
    return entries, report_lines


def build_html(markdown_path: Path, output_path: Path, *, exclusive: bool = False) -> None:
    header = parse_header(markdown_path.read_text(encoding="utf-8"))
    metadata = metadata_map(header)
    language = document_language(metadata, header.body_lines)
    validation_entries, report_lines = review_validation(header, language)
    findings = collect_findings(report_lines)
    counts = {"blocking": 0, "warning": 0, "suggestion": 0}
    for finding in findings:
        action_key = action_required_key(finding.action_required)
        legacy_severity = "Hoch" if finding_is_high(finding.title, finding.lines) else "Niedrig"
        severity = severity_key(finding.severity or legacy_severity)
        if action_key == "before-merge" or severity in {"critical", "high"}:
            counts["blocking"] += 1
        elif action_key == "recommended" or (action_key == "info" and severity in {"warning", "medium", "medium-high"}):
            counts["warning"] += 1
        else:
            counts["suggestion"] += 1

    declared_files_reviewed = metadata.get("files reviewed") or metadata.get("dateien geprüft")
    inferred_files_reviewed = affected_file_count(report_lines)
    german = language.casefold().startswith("de")
    files_reviewed = declared_files_reviewed or (
        str(inferred_files_reviewed) if inferred_files_reviewed is not None else ("Nicht angegeben" if german else "Not declared")
    )
    file_metric_note = (
        ("Angegebener Prüfumfang" if german else "Declared review scope")
        if declared_files_reviewed
        else (
            ("Aus betroffenen Dateien abgeleitet" if german else "Derived from affected files")
            if inferred_files_reviewed is not None
            else ("Metadatum ergänzen" if german else "Add Files reviewed metadata")
        )
    )
    declared_verdict = metadata.get("verdict") or metadata.get("urteil")
    evidence_verdict = derived_verdict(counts, validation_entries, language)
    verdict_rank = {"approved": 0, "discussion": 1, "changes": 2}
    if (
        declared_verdict
        and verdict_rank[verdict_style(declared_verdict)]
        >= verdict_rank[verdict_style(evidence_verdict)]
    ):
        verdict = declared_verdict
    else:
        verdict = evidence_verdict
    verdict_class = verdict_style(verdict)

    used_anchors: set[str] = set()
    body_html = render_blocks(report_lines, used_anchors)
    meta_items = []
    for label, value in header.metadata:
        if label.casefold() in {
            "verdict", "urteil", "files reviewed", "dateien geprüft",
            "teststand", "tests", "validation status", "validierung",
        }:
            continue
        meta_items.append(
            '<div class="meta-item">'
            f'<div class="meta-label">{html.escape(label)}</div>'
            f'<div class="meta-value">{inline_markdown(value)}</div>'
            "</div>"
        )
    subtitle = header.subtitle or ("Code-Review-Bericht" if german else "Code review report")
    validation_html = render_validation_panel(validation_entries, language)
    metric_cards = (
        [
            ("Befunde: Vor Merge", counts["blocking"], "Muss behoben werden", "var(--critical)"),
            ("Befunde: Empfohlen", counts["warning"], "Sollte bearbeitet werden", "var(--warning-card)"),
            ("Befunde: Optional", counts["suggestion"], "Nicht blockierend", "var(--suggestion)"),
            ("Dateien geprüft", files_reviewed, file_metric_note, "var(--brand)"),
        ]
        if german
        else [
            ("Blocking findings", counts["blocking"], "Must be resolved", "var(--critical)"),
            ("Recommended findings", counts["warning"], "Should be addressed", "var(--warning-card)"),
            ("Optional findings", counts["suggestion"], "Non-blocking", "var(--suggestion)"),
            ("Files reviewed", files_reviewed, file_metric_note, "var(--brand)"),
        ]
    )
    metrics_html = "".join(
        '<div class="metric" style="--metric-color: '
        f'{color}"><div class="metric-top"><span class="metric-label">{html.escape(label)}</span>'
        '</div>'
        f'<div class="metric-value">{html.escape(str(value))}</div>'
        f'<div class="metric-note">{html.escape(note)}</div></div>'
        for label, value, note, color in metric_cards
    )
    metrics_aria_label = "Review-Kennzahlen" if german else "Review metrics"
    document = f"""<!doctype html>
<html lang="{html.escape(language)}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'">
  <title>{html.escape(header.title)} - {html.escape(subtitle)}</title>
  <style>{CSS}</style>
</head>
<body>
  <main class="layout">
    <article class="document">
      <header class="hero">
        <div class="hero-top">
          <div class="hero-heading">
            <p class="eyebrow">Code Review</p>
            <h1>{html.escape(header.title)}</h1>
            <p class="subtitle">{html.escape(subtitle)}</p>
          </div>
          <div class="verdict {verdict_class}">{html.escape(verdict)}</div>
        </div>
        <div class="meta-grid">{"".join(meta_items)}</div>
      </header>
      <div class="content">
        <section class="metrics" aria-label="{metrics_aria_label}">{metrics_html}</section>
        {validation_html}
        {body_html}
      </div>
    </article>
  </main>
</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    write_private_text(output_path, document, exclusive=exclusive)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a structured Markdown code review to standalone HTML.")
    parser.add_argument("markdown", type=Path, help="Input Markdown review file")
    parser.add_argument("html", type=Path, help="Output standalone HTML file")
    args = parser.parse_args()
    build_html(args.markdown, args.html)


if __name__ == "__main__":
    main()

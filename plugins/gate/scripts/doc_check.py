#!/usr/bin/env python3
"""Check markdown docs against the doc-conventions skill: a prose word budget, short sections, diagrams that render.

Usage: doc_check.py [--budget N] [--no-render] FILE...
Exits 0 when every file passes, 1 when one has a problem, 2 when a file can't be read.
Code blocks and <details> blocks don't count toward the budget or the section limits.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from prose import FENCE, LIST_ITEM, prose_lines

WORD_BUDGET = 600
SECTION_MAX_ITEMS = 6
SECTION_MAX_TABLES = 1
HEADING = re.compile(r" {0,3}#{1,6}\s")
SETEXT_RULE = re.compile(r" {0,3}(=+|-+)\s*$")
TOP_ITEM = re.compile(r" {0,3}([-*+]|\d+[.)])\s")
LINK_TARGET = re.compile(r"\]\([^)]*\)")
WORD = re.compile(r"[A-Za-z0-9][\w'-]*")
MERMAID_INFO = re.compile(r"[`~]{3,}\s*mermaid\s*$")
RENDER_TIMEOUT = 60
BROWSER_FAILED = ("Failed to launch the browser", "Could not find Chrome", "Tried to find the browser")


class RenderUnavailable(Exception):
    """mmdc can't start its browser, so no diagram can be rendered."""


def front_matter_end(text: str) -> int:
    """Return the line number that closes a leading YAML front matter block, or 0 when the doc has none."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return 0
    return next((n for n, line in enumerate(lines[1:], start=2) if line.strip() in ("---", "...")), 0)


def visible_lines(text: str) -> list[tuple[int, str]]:
    """Return (line number, line) pairs a reader sees at once: outside code blocks and <details> blocks."""
    lines: list[tuple[int, str]] = []
    depth = 0
    skip = front_matter_end(text)
    for n, line in prose_lines(text):
        if n <= skip:
            continue
        opens, closes = line.count("<details"), line.count("</details>")
        if depth == 0 and not opens:
            lines.append((n, line))
        depth = max(0, depth + opens - closes)
    return lines


def word_count(lines: list[tuple[int, str]]) -> int:
    """Return the number of words in lines, without link targets or table rules."""
    return sum(len(WORD.findall(LINK_TARGET.sub("]", line))) for _, line in lines)


def is_paragraph(line: str) -> bool:
    """Report whether line is paragraph text, which a setext rule under it turns into a heading."""
    stripped = line.strip()
    return bool(stripped) and not (HEADING.match(line) or LIST_ITEM.match(stripped) or stripped.startswith(("|", ">", "<")))


def section_problems(lines: list[tuple[int, str]]) -> list[str]:
    """Return a problem for each section with too many top-level list items or tables."""
    problems: list[str] = []
    sections: list[tuple[int, str, list[str]]] = [(1, "top", [])]
    prev, prev_n = "", 0
    for n, line in lines:
        if HEADING.match(line):
            sections.append((n, line.strip("# \t"), []))
        # A code or details block between them hides the paragraph, so the rule is a thematic break.
        elif SETEXT_RULE.match(line) and n == prev_n + 1 and is_paragraph(prev) and sections[-1][2]:
            # The line above is the heading text: move it out of the section before.
            sections[-1][2].pop()
            sections.append((n - 1, prev.strip(), []))
        else:
            sections[-1][2].append(line)
        prev, prev_n = line, n
    for n, name, body in sections:
        items = sum(1 for line in body if TOP_ITEM.match(line))
        tables = sum(1 for prev, line in zip(["", *body], body) if line.lstrip().startswith("|") and not prev.lstrip().startswith("|"))
        if items > SECTION_MAX_ITEMS:
            problems.append(f"line {n}: section {name!r} has {items} list items. Aim for 5, or move the rest to a <details> block.")
        if tables > SECTION_MAX_TABLES:
            problems.append(f"line {n}: section {name!r} has {tables} tables. Keep one, or split the section.")
    return problems


def mermaid_blocks(text: str) -> list[tuple[int, str]]:
    """Return (fence line number, source) for each top-level ```mermaid block, not one nested in another code block."""
    blocks: list[tuple[int, str]] = []
    fence, start, mermaid = "", 0, False
    code = in_item = False
    body: list[str] = []
    for n, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if fence:
            if stripped.startswith(fence) and not stripped.lstrip(fence[0]):
                if mermaid:
                    blocks.append((start, "\n".join(body)))
                fence = ""
            else:
                body.append(line)
        # An indented line outside a list item is code, so a fence in it is only text.
        elif line.startswith(("    ", "\t")) and (code or not in_item):
            code = True
        elif opener := FENCE.match(stripped):
            fence, start, body = opener.group(1) or opener.group(2), n, []
            mermaid = bool(MERMAID_INFO.match(stripped))
            code = in_item = False
        else:
            code = False
            in_item = bool(LIST_ITEM.match(stripped)) or (in_item and bool(stripped))
    return blocks


def render_problems(text: str, mmdc: str) -> list[str]:
    """Render each Mermaid block with mmdc and return a problem for each one that fails, with mmdc's error line.

    Raises RenderUnavailable when mmdc can't start its browser.
    """
    problems: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp, "d.mmd"), Path(tmp, "d.svg")
        for n, source in mermaid_blocks(text):
            src.write_text(source, encoding="utf-8")
            cmd = [mmdc, "-q", "-i", str(src), "-o", str(out)]
            try:
                run = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=RENDER_TIMEOUT)
            except subprocess.TimeoutExpired:
                problems.append(f"line {n}: mmdc didn't finish in {RENDER_TIMEOUT}s.")
                continue
            if not run.returncode:
                continue
            lines = [line.strip() for line in run.stderr.splitlines() if line.strip()]
            # Node may print a warning first, so prefer mmdc's own error line.
            error = next((line for line in lines if line.startswith("Error")), lines[0] if lines else "unknown error")
            if any(sign in run.stderr for sign in BROWSER_FAILED):
                raise RenderUnavailable(error)
            problems.append(f"line {n}: the diagram doesn't render: {error}")
    return problems


def check(text: str, budget: int, mmdc: str | None) -> list[str]:
    """Return every problem in one doc's text. Raises RenderUnavailable when mmdc can't start its browser."""
    lines = visible_lines(text)
    problems: list[str] = []
    words = word_count(lines)
    if words > budget:
        problems.append(f"{words} words of visible prose, over the budget of {budget}. Cut, draw it, or move reference tables into <details>.")
    problems += section_problems(lines)
    if mmdc:
        problems += render_problems(text, mmdc)
    return problems


def main() -> int:
    """Check each file named on the command line and print its problems."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--budget", type=int, default=WORD_BUDGET, help="max words of visible prose per doc")
    parser.add_argument("--no-render", action="store_true", help="skip rendering Mermaid blocks")
    args = parser.parse_args()
    mmdc = None if args.no_render else shutil.which("mmdc")
    if not args.no_render and not mmdc:
        print("mmdc not found: diagrams not rendered. Install @mermaid-js/mermaid-cli.", file=sys.stderr)
    status = 0
    for path in args.files:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as e:
            print(f"{path}: {e.strerror}", file=sys.stderr)
            status = 2
            continue
        except UnicodeDecodeError:
            print(f"{path}: not UTF-8", file=sys.stderr)
            status = 2
            continue
        try:
            problems = check(text, args.budget, mmdc)
        except RenderUnavailable as e:
            print(f"mmdc can't start its browser: diagrams not rendered. {e}", file=sys.stderr)
            mmdc = None
            problems = check(text, args.budget, mmdc)
        words = word_count(visible_lines(text))
        print(f"{path}: {words} words" + ("" if problems else ", ok"))
        for p in problems:
            print(f"  {p}")
        status = max(status, int(bool(problems)))
    return status


if __name__ == "__main__":
    sys.exit(main())

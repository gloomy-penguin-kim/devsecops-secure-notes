#!/usr/bin/env python3
"""Audit local Markdown documentation in a repository (Python 3.10+).

By default checks README.md and documents/**/*.md. No network calls or writes.
Exit codes: 0 = pass, 1 = findings above the selected threshold, 2 = usage/I/O error.
"""
from __future__ import annotations

import argparse
import html
import re
import os
from collections import Counter
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str
    file: Path
    line: int
    message: str


FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
REFERENCE = re.compile(r"^\s{0,3}\[([^\]]+)\]:\s*(.+)$")
LINK = re.compile(r"!?\[(?:\\.|[^\[\]]|\[[^\]]*\])*\]\(")
PLACEHOLDER = re.compile(r"\b(?:TODO|FIXME|TBD)\b|\[\s*(?:insert|add) (?:screenshot|diagram|link|image|text)[^\]]*\]|\b(?:placeholder text|coming soon)\b", re.I)
INLINE_CODE = re.compile(r"(`+)(.*?)\1")


def visible_lines(text: str):
    """Ignore fenced examples and HTML comments while retaining line numbers."""
    fence = None
    comment = False
    for number, line in enumerate(text.splitlines(), 1):
        if fence:
            marker = FENCE.match(line)
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
            continue
        if not comment:
            marker = FENCE.match(line)
            if marker:
                fence = marker[1]
                continue
        # Remove comments, including those spanning multiple lines.
        pieces = []
        while line:
            if comment:
                end = line.find("-->")
                if end < 0:
                    break
                line = line[end + 3:]
                comment = False
            else:
                start = line.find("<!--")
                if start < 0:
                    pieces.append(line)
                    break
                pieces.append(line[:start])
                line = line[start + 4:]
                comment = True
        yield number, "".join(pieces)


def mask_inline_code(line: str) -> str:
    return INLINE_CODE.sub(lambda m: " " * len(m[0]), line)


def destination(text: str, start: int = 0) -> str | None:
    """Read a Markdown destination, including nested/escaped parentheses."""
    text = text[start:].lstrip()
    if not text:
        return None
    if text.startswith("<"):
        end = text.find(">", 1)
        return text[1:end] if end != -1 else None
    depth = 0
    result = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text) and text[i + 1] in "()[]<> \\":
            result.append(text[i + 1])
            i += 2
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            if depth == 0:
                break
            depth -= 1
        elif ch.isspace() and depth == 0:
            break
        result.append(ch)
        i += 1
    return "".join(result) or None


class HTMLLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[int, str]] = []
        self.anchors: set[str] = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if value and ((tag == "img" and name == "src") or (tag == "a" and name == "href")):
                self.links.append((self.getpos()[0], value))
            if value and (name == "id" or (tag == "a" and name == "name")):
                self.anchors.add(value)


def heading_text(value: str) -> str:
    value = re.sub(r"!?\[([^\]]+)\]\([^)]*\)", r"\1", value)
    value = re.sub(r"<[^>]+>", "", value)
    # Remove common Markdown emphasis and inline code delimiters.
    value = value.replace("`", "").replace("**", "").replace("__", "")
    return html.unescape(value).strip().strip("*_~")


def slug(value: str) -> str:
    # Approximation of GitHub's heading anchor generation.
    value = heading_text(value).lower()
    value = re.sub(r"[^\w\-\s]", "", value, flags=re.UNICODE)
    return re.sub(r"\s", "-", value)


def parse_document(path: Path):
    text = path.read_text(encoding="utf-8-sig")
    headings, links, placeholders = [], [], []
    lines = list(visible_lines(text))
    previous = None
    for number, line in lines:
        match = HEADING.match(line)
        if match:
            headings.append((number, len(match[1]), heading_text(match[2])))
        elif previous and previous[1].strip() and re.fullmatch(r"\s{0,3}(=+|-+)\s*", line) and not HEADING.match(previous[1]):
            # Setext heading; horizontal rules following a blank are excluded.
            headings.append((previous[0], 1 if line.strip()[0] == "=" else 2, heading_text(previous[1])))
        previous = (number, line)
        masked = mask_inline_code(line)
        for match in LINK.finditer(masked):
            target = destination(line, match.end())
            if target:
                links.append((number, target))
        ref = REFERENCE.match(masked)
        if ref:
            target = destination(line, ref.start(2))
            if target:
                links.append((number, target))
        for match in PLACEHOLDER.finditer(masked):
            placeholders.append((number, match[0]))
    # Preserve original line numbers in the HTML parser, even across fences.
    by_number = {n: mask_inline_code(line) for n, line in lines}
    parser = HTMLLinks()
    parser.feed("\n".join(by_number.get(n, "") for n in range(1, len(text.splitlines()) + 1)))
    links.extend(parser.links)
    anchors = set(parser.anchors)
    used = set()
    for _, _, title in headings:
        base = slug(title)
        anchor = base
        count = 1
        while anchor in used:
            anchor = f"{base}-{count}"
            count += 1
        used.add(anchor)
        anchors.add(anchor)
    return text, headings, sorted(set(links)), placeholders, anchors


def case_checked(root: Path, target: Path):
    """Resolve each component by directory listing, even on Windows."""
    current = root
    differences = []
    for part in target.relative_to(root).parts:
        if not current.is_dir():
            return current / part, differences, False
        names = {p.name for p in current.iterdir()}
        if part in names:
            current = current / part
            continue
        matches = sorted(name for name in names if name.casefold() == part.casefold())
        if len(matches) != 1:
            return current / part, differences, False
        differences.append(f"{part!r} should be {matches[0]!r}")
        current = current / matches[0]
    return current, differences, current.exists()


def audit(root: Path, paths: list[Path], check_anchors: bool):
    findings = []
    parsed = {}
    for path in paths:
        def add(severity, code, line, message):
            findings.append(Finding(severity, code, path.relative_to(root), line, message))
        try:
            parsed[path] = parse_document(path)
        except (OSError, UnicodeError, ValueError) as exc:
            add("ERROR", "READ", 1, str(exc))
            continue
        text, headings, links, placeholders, _ = parsed[path]
        if not text.strip() or (len(headings) == 1 and text.strip().splitlines()[-1].strip().startswith("#") and len(text.strip().splitlines()) == 1):
            add("WARN", "EMPTY", 1, "Empty or heading-only document")
        previous = None
        seen = set()
        numbered_levels = {}
        for line, level, title in headings:
            if previous is not None and level > previous + 1:
                add("WARN", "HEADING_LEVEL", line, f"Heading jumps from H{previous} to H{level}: {title}")
            key = (level, title.casefold())
            if key in seen:
                add("WARN", "DUPLICATE_HEADING", line, f"Repeated H{level}: {title}")
            seen.add(key)
            number = re.match(r"^(\d+(?:\.\d+)*)(?:\.)?\s+", title)
            if number:
                parts = number[1].split(".")
                # Compare siblings, e.g. 4.5 and 4.6, rather than unrelated sections.
                group = (len(parts), tuple(parts[:-1]))
                expected = numbered_levels.setdefault(group, level)
                if level != expected:
                    add("WARN", "NUMBERED_HEADING", line, f"Numbered sibling uses H{level}; earlier sibling uses H{expected}: {title}")
            previous = level
        for line, marker in placeholders:
            add("WARN", "PLACEHOLDER", line, f"Review marker: {marker}")
        for line, raw in links:
            raw = html.unescape(raw)
            try:
                url = urlsplit(raw)
            except ValueError:
                add("WARN", "LINK_SYNTAX", line, f"Cannot parse: {raw}")
                continue
            if url.scheme or url.netloc or raw.startswith("//"):
                continue  # External URLs deliberately not checked.
            path_text = unquote(url.path)
            if not path_text:
                target = path
            elif path_text.startswith("/"):
                target = root / path_text.lstrip("/")
            else:
                target = path.parent / path_text
            # Normalize dot segments without losing case on Windows.
            target = Path(os.path.abspath(target))
            try:
                target.relative_to(root)
            except ValueError:
                add("ERROR", "OUTSIDE_REPO", line, f"Local link escapes repository: {raw}")
                continue
            try:
                actual, differences, exists = case_checked(root, target)
            except OSError as exc:
                add("ERROR", "LINK_READ", line, f"{raw}: {exc}")
                continue
            if not exists:
                add("ERROR", "MISSING_TARGET", line, raw)
                continue
            if differences:
                add("ERROR", "PATH_CASE", line, f"{raw}: {'; '.join(differences)}")
            if check_anchors and url.fragment and actual.is_file() and actual.suffix.lower() == ".md":
                fragment = unquote(url.fragment)
                try:
                    if actual not in parsed:
                        parsed[actual] = parse_document(actual)
                    if fragment not in parsed[actual][4]:
                        add("WARN", "ANCHOR", line, f"Heading anchor not found: {raw}")
                except (OSError, UnicodeError, ValueError) as exc:
                    add("WARN", "ANCHOR_READ", line, f"{raw}: {exc}")
    return sorted(set(findings), key=lambda f: (str(f.file), f.line, f.code, f.message))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent,
                        help="Repository root (default: parent of scripts/)")
    parser.add_argument("--strict", action="store_true", help="Fail on warnings as well as errors")
    parser.add_argument("--anchors", action="store_true", help="Also check approximate Markdown heading anchors")
    args = parser.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        parser.error(f"Repository directory not found: {root}")
    paths = sorted(set([p for p in [root / "README.md"] if p.is_file()] + list((root / "documents").rglob("*.md"))))
    if not paths:
        parser.error("No README.md or documents/**/*.md found. Check --root.")
    findings = audit(root, paths, args.anchors)
    for finding in findings:
        print(f"{finding.file.as_posix()}:{finding.line}: {finding.severity} [{finding.code}] {finding.message}")
    totals = Counter(f.severity for f in findings)
    print(f"\nScanned {len(paths)} Markdown files: {totals['ERROR']} errors, {totals['WARN']} warnings.")
    if totals["ERROR"] or (args.strict and totals["WARN"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

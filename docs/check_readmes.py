#!/usr/bin/env python3
"""Checks that the folder READMEs match the folders: run `python3 docs/check_readmes.py` from the repository root.

Rules, per README.md (the root README and docs/README.md only need the links to resolve):
- it has a `## Purpose` section;
- when the folder holds source files, a `## Files` table lists exactly those files in its first column
  (names relative to the folder); every sub-folder that has no README of its own is listed there with a
  trailing slash, and nothing is listed that does not exist;
- every relative Markdown link resolves;
- it never mentions the files it replaces (the old agent notes and the old management document).
docs/README.md must link to every README. Only files git knows (tracked or not yet ignored) count.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE_SUFFIXES = {".py", ".js", ".jsx", ".css", ".sh", ".tf", ".lua", ".j2", ".toml", ".json", ".html", ".yml", ".yaml"}
SKIPPED_NAMES = {"__init__.py", "package-lock.json", "README.md"}
SKIPPED_PARTS = {"node_modules", "dist", "__pycache__", ".git", "exam_questions", "expample_pdf_upload"}
BANNED = ["CLAUDE" + ".md", "AGENTS" + ".md", "technical-" + "management"]
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")


def tracked_files():
    output = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [ROOT / line for line in output.splitlines() if line and not SKIPPED_PARTS & set(Path(line).parts)]


def is_source(path):
    name = path.name
    if name in SKIPPED_NAMES or re.match(r"test_.*\.py$|.*\.test\.jsx?$", name):
        return False
    return (
        path.suffix in CODE_SUFFIXES
        or name.startswith("Dockerfile")
        or name.endswith(".Dockerfile")
        or re.match(r"requirements.*\.txt$", name) is not None
    )


def section(text, title):
    match = re.search(rf"^## {re.escape(title)}\s*$(.*?)(?=^## |\Z)", text, re.S | re.M)
    return match.group(1) if match else None


def first_column(block):
    names = []
    for line in block.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not line.strip().startswith("|") or not cells or set(cells[0]) <= set("-: "):
            continue
        names.append(cells[0].strip("`"))
    return names[1:]  # the header row


def check_readme(readme, files, readmes):
    problems = []
    folder = readme.parent
    rel = readme.relative_to(ROOT)
    text = readme.read_text()
    for word in BANNED:
        if word in text:
            problems.append(f"{rel}: mentions {word}")
    for target in LINK.findall(text):
        if re.match(r"(https?:|mailto:|#)", target):
            continue
        if not (folder / target.split("#")[0]).exists():
            problems.append(f"{rel}: broken link {target}")
    if folder == ROOT or folder == ROOT / "docs":
        return problems
    if section(text, "Purpose") is None:
        problems.append(f"{rel}: no '## Purpose' section")
    here = [f for f in files if f.parent == folder and is_source(f)]
    subfolders = {
        f.relative_to(folder).parts[0]
        for f in files
        if folder in f.parents and f.parent != folder and (folder / f.relative_to(folder).parts[0] / "README.md") not in readmes
    }
    expected = {f.name for f in here} | {f"{name}/" for name in subfolders}
    block = section(text, "Files")
    if not expected and block is None:
        return problems
    if block is None:
        return problems + [f"{rel}: no '## Files' table (expected {sorted(expected)[:4]}...)"]
    listed = set(first_column(block))
    for name in sorted(expected - listed):
        problems.append(f"{rel}: not listed in Files: {name}")
    for name in sorted(listed - expected):
        problems.append(f"{rel}: listed in Files but missing or not source: {name}")
    return problems


def main():
    files = tracked_files()
    readmes = {f for f in files if f.name == "README.md"}
    problems = []
    for readme in sorted(readmes):
        problems += check_readme(readme, files, readmes)
    index = ROOT / "docs" / "README.md"
    if index in readmes:
        linked = {(index.parent / t.split("#")[0]).resolve() for t in LINK.findall(index.read_text())}
        for readme in sorted(readmes - {index}):
            if readme.resolve() not in linked:
                problems.append(f"docs/README.md: does not link to {readme.relative_to(ROOT)}")
    for problem in problems:
        print(problem)
    print(f"{len(readmes)} READMEs checked, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

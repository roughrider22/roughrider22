#!/usr/bin/env python3
"""
validate_playbooks.py
Production-grade automated validation harness for ITSM & SecOps Playbooks.

Validates:
1. Markdown structure & required sections per playbook type.
2. Metadata header block existence and completeness.
3. Mermaid diagram block syntax, declarations, and delimiter balance.
4. Internal markdown link integrity (relative paths and anchor slugs).
"""

import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple


# Recognised Mermaid diagram starter tokens
VALID_MERMAID_TYPES = {
    "graph",
    "flowchart",
    "sequencediagram",
    "gantt",
    "classdiagram",
    "statediagram",
    "statediagram-v2",
    "erdiagram",
    "journey",
    "gitgraph",
    "pie",
    "mindmap",
    "timeline",
    "quadrantchart",
    "c4context",
    "sankey-beta",
}

# Required sections by playbook directory
REQUIRED_SECTIONS_BY_DIR = {
    "sops": ["Overview", "Roles", "Procedure", "Verification", "References"],
    "runbooks": ["Overview", "Roles", "Execution", "Verification", "References"],
    "change-management": ["Overview", "Roles", "Plan", "Verification", "References"],
    "disaster-recovery": ["Overview", "Roles", "Shutdown", "Verification", "References"],
    "tabletop": ["Overview", "Roles", "Injects", "Rubric", "References"],
}

# General required sections for any operational document
GENERAL_REQUIRED_SECTIONS = [
    r"(?i)(overview|scope|objective)",
    r"(?i)(roles|raci|participants|authority)",
    r"(?i)(procedure|execution|steps|plan|injects|shutdown)",
    r"(?i)(verification|validation|testing|checklist|rubric|audit)",
    r"(?i)(references|documentation)",
]


def slugify_heading(heading_text: str) -> str:
    """Convert heading text to GitHub Markdown anchor slug."""
    text = heading_text.strip().lower()
    # Remove HTML tags if present
    text = re.sub(r"<[^>]+>", "", text)
    # Remove characters that aren't letters, numbers, spaces, or hyphens
    text = re.sub(r"[^\w\s-]", "", text)
    # Replace spaces and multiple hyphens with single hyphen
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"-+", "-", text)
    return text.strip("-")


def extract_headings(content: str) -> Tuple[List[Tuple[int, str]], Set[str]]:
    """Extract headings with levels and anchor slugs."""
    headings = []
    slugs = set()
    for line in content.splitlines():
        match = re.match(r"^(#{1,6})\s+(.+)$", line)
        if match:
            level = len(match.group(1))
            raw_text = match.group(2).strip()
            # Clean formatting characters from heading text (e.g. bold, italics, backticks)
            clean_text = re.sub(r"[*`_]", "", raw_text)
            slug = slugify_heading(clean_text)
            headings.append((level, clean_text))
            slugs.add(slug)
    return headings, slugs


def validate_metadata(content: str, rel_path: str) -> List[str]:
    """Verify presence of metadata table for operational playbooks."""
    errors = []
    required_fields = ["Document ID", "Version", "Status", "Owner", "Classification"]
    header_block = content[:1500]  # Metadata table is within the first 1500 chars

    for field in required_fields:
        if not re.search(rf"\b{re.escape(field)}\b", header_block, re.IGNORECASE):
            errors.append(f"Missing required metadata field: '{field}'")
    return errors


def validate_sections(headings: List[Tuple[int, str]], rel_path: str) -> List[str]:
    """Validate that required sections exist based on directory category."""
    errors = []
    h2_titles = [text for level, text in headings if level == 2]

    # Check that at least one top-level title exists
    h1_titles = [text for level, text in headings if level == 1]
    if not h1_titles:
        errors.append("Missing top-level (# ) document title")

    # If it is README.md, check README specific sections
    if rel_path == "README.md":
        readme_reqs = ["Architecture", "Catalog", "Validation", "License"]
        for req in readme_reqs:
            if not any(re.search(rf"(?i){re.escape(req)}", title) for title in h2_titles):
                errors.append(f"README missing expected section: '{req}'")
        return errors

    # Check for operational playbooks
    for pattern in GENERAL_REQUIRED_SECTIONS:
        if not any(re.search(pattern, title) for title in h2_titles):
            errors.append(f"Missing mandatory section matching pattern: '{pattern}'")

    return errors


def validate_mermaid_blocks(content: str, rel_path: str) -> Tuple[int, List[str]]:
    """Extract and validate all Mermaid diagram syntax blocks."""
    errors = []
    # Pattern to extract mermaid code blocks
    pattern = re.compile(r"```mermaid\s*\n(.*?)\n```", re.DOTALL)
    matches = pattern.findall(content)

    for idx, block in enumerate(matches, start=1):
        lines = [line.strip() for line in block.splitlines() if line.strip() and not line.strip().startswith("%%")]
        if not lines:
            errors.append(f"Mermaid block #{idx} is empty")
            continue

        first_line = lines[0].lower()
        first_token = first_line.split()[0] if first_line.split() else ""
        if first_token not in VALID_MERMAID_TYPES:
            errors.append(f"Mermaid block #{idx} invalid diagram type declaration: '{first_token}'")

        # Balanced bracket checking across the block
        stack = []
        pairs = {')': '(', ']': '[', '}': '{'}
        opening = set(pairs.values())
        closing = set(pairs.keys())

        # Exclude text within quotes from bracket checking to avoid false positives
        cleaned_block = re.sub(r'"[^"\n]*"', '""', block)
        for char_pos, char in enumerate(cleaned_block):
            if char in opening:
                stack.append((char, char_pos))
            elif char in closing:
                if not stack or stack[-1][0] != pairs[char]:
                    errors.append(f"Mermaid block #{idx} has unmatched closing delimiter: '{char}'")
                    break
                stack.pop()

        if stack:
            unclosed = [item[0] for item in stack]
            errors.append(f"Mermaid block #{idx} has unclosed delimiters: {unclosed}")

    return len(matches), errors


def validate_links(content: str, file_path: Path, repo_root: Path, file_slugs_cache: Dict[str, Set[str]]) -> Tuple[int, List[str]]:
    """Validate internal relative markdown links and anchor targets."""
    errors = []
    # Match [text](target) excluding images ![text](target) and code blocks
    link_pattern = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)")
    
    # Strip inline code and fenced code blocks before checking links
    stripped_content = re.sub(r"```.*?```", "", content, flags=re.DOTALL)
    stripped_content = re.sub(r"`[^`\n]+`", "", stripped_content)

    links_found = 0
    for match in link_pattern.finditer(stripped_content):
        label, target = match.group(1).strip(), match.group(2).strip()

        # Skip external web URLs, mailto, and badges
        if re.match(r"^(https?://|mailto:|ftp:|#top$)", target, re.IGNORECASE):
            continue

        links_found += 1
        # Parse target path and anchor
        target_parts = target.split("#", 1)
        target_file_str = target_parts[0]
        anchor = target_parts[1] if len(target_parts) > 1 else None

        if target_file_str:
            target_path = (file_path.parent / target_file_str).resolve()
            if not target_path.exists():
                errors.append(f"Broken internal link '{target}': file '{target_path.relative_to(repo_root) if target_path.is_relative_to(repo_root) else target_path}' does not exist")
                continue
            dest_file = target_path
        else:
            # Self-reference anchor
            dest_file = file_path

        # If anchor specified, verify it exists in destination file
        if anchor and dest_file.suffix == ".md":
            dest_key = str(dest_file.resolve())
            if dest_key not in file_slugs_cache:
                try:
                    dest_content = dest_file.read_text(encoding="utf-8")
                    _, slugs = extract_headings(dest_content)
                    file_slugs_cache[dest_key] = slugs
                except Exception as e:
                    errors.append(f"Unable to read destination file '{dest_file}': {e}")
                    continue

            valid_slugs = file_slugs_cache[dest_key]
            # Normalise anchor
            norm_anchor = slugify_heading(anchor)
            if norm_anchor not in valid_slugs and anchor not in valid_slugs:
                errors.append(f"Broken anchor in link '{target}': anchor '#{norm_anchor}' not found in '{dest_file.relative_to(repo_root)}'")

    return links_found, errors


def run_validation(repo_root: Path) -> int:
    """Execute full repository validation suite."""
    print("=" * 76)
    print("          ITSM & SecOps Playbook Automated Validation Suite")
    print(f" Repository Root: {repo_root}")
    print("=" * 76)

    # Collect all markdown files
    md_files: List[Path] = []
    for root, dirs, files in os.walk(repo_root):
        # Ignore git, cache, and virtualenvs
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__" and d != "venv"]
        for file in files:
            if file.endswith(".md"):
                md_files.append(Path(root) / file)

    md_files.sort()

    if not md_files:
        print("[ERROR] No Markdown (.md) files found in repository!")
        return 1

    # Pre-populate slugs cache for all files
    file_slugs_cache: Dict[str, Set[str]] = {}
    file_contents: Dict[str, str] = {}
    file_headings: Dict[str, List[Tuple[int, str]]] = {}

    for file_path in md_files:
        content = file_path.read_text(encoding="utf-8")
        headings, slugs = extract_headings(content)
        file_key = str(file_path.resolve())
        file_slugs_cache[file_key] = slugs
        file_contents[file_key] = content
        file_headings[file_key] = headings

    total_files = len(md_files)
    total_mermaid_blocks = 0
    total_links_verified = 0
    total_errors = 0

    print(f"\nDiscovered {total_files} Markdown playbooks and documentation files.")
    print("-" * 76)

    for file_path in md_files:
        rel_path = str(file_path.relative_to(repo_root))
        file_key = str(file_path.resolve())
        content = file_contents[file_key]
        headings = file_headings[file_key]
        file_errors = []

        # 1. Metadata check (operational playbooks only)
        if rel_path != "README.md" and not rel_path.startswith("scripts/"):
            meta_errs = validate_metadata(content, rel_path)
            file_errors.extend(meta_errs)

        # 2. Required sections check
        sec_errs = validate_sections(headings, rel_path)
        file_errors.extend(sec_errs)

        # 3. Mermaid blocks validation
        mermaid_count, mermaid_errs = validate_mermaid_blocks(content, rel_path)
        total_mermaid_blocks += mermaid_count
        file_errors.extend(mermaid_errs)

        # 4. Internal links validation
        links_count, link_errs = validate_links(content, file_path, repo_root, file_slugs_cache)
        total_links_verified += links_count
        file_errors.extend(link_errs)

        # Status output
        if file_errors:
            print(f"[FAIL] {rel_path} ({len(file_errors)} issue{'s' if len(file_errors) > 1 else ''})")
            for err in file_errors:
                print(f"       - {err}")
            total_errors += len(file_errors)
        else:
            mermaid_info = f", {mermaid_count} Mermaid diagram{'s' if mermaid_count != 1 else ''}" if mermaid_count else ""
            link_info = f", {links_count} link{'s' if links_count != 1 else ''}" if links_count else ""
            print(f"[PASS] {rel_path} ({len(headings)} sections{mermaid_info}{link_info})")

    print("-" * 76)
    print("Validation Summary:")
    print(f"  Total Files Audited:       {total_files}")
    print(f"  Mermaid Diagrams Checked:  {total_mermaid_blocks}")
    print(f"  Internal Links Verified:   {total_links_verified}")
    print(f"  Total Errors Encountered:  {total_errors}")
    print("=" * 76)

    if total_errors > 0:
        print(f"\n[RESULT] FAILED with {total_errors} error(s).")
        return 1
    else:
        print("\n[RESULT] ALL CHECKS PASSED SUCCESSFULLY (Exit Code 0).")
        return 0


if __name__ == "__main__":
    current_dir = Path(__file__).resolve().parent
    repo_directory = current_dir.parent
    sys.exit(run_validation(repo_directory))

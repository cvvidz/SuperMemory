#!/usr/bin/env python3
"""
md_to_files.py

Usage:
  python md_to_files.py path/to/Saathi-supermemory-prototype.md output_folder

What it does:
- Scans the markdown for headings that look like file paths, e.g.:
    ## api/main.py
    ## dashboard/src/App.jsx
  and then finds the next fenced code block (``` ... ```) and writes its contents into that path
  under the output_folder.
- Creates directories as needed.
- By default it will NOT overwrite existing files unless you pass --overwrite.
"""

import sys
import os
import re
import argparse

HEADING_RE = re.compile(r'^\s*#{2,}\s*(?:`)?(.+?)(?:`)?\s*$')  # matches headings like "## api/main.py" or "## `api/main.py`"
CODE_FENCE_RE = re.compile(r'^```')  # lines that start a fenced code block

def extract_files_from_markdown(md_text):
    lines = md_text.splitlines()
    results = []  # list of tuples (path, code)
    i = 0
    n = len(lines)
    while i < n:
        m = HEADING_RE.match(lines[i])
        if m:
            path = m.group(1).strip()
            # advance to next non-empty line after heading
            i += 1
            # find next code fence
            while i < n and not CODE_FENCE_RE.match(lines[i]):
                i += 1
            if i >= n:
                # no code fence after heading; skip
                continue
            # we have an opening fence; detect fence line (could be ```lang)
            fence_line = lines[i]
            i += 1
            code_lines = []
            # gather until closing ```
            while i < n and not CODE_FENCE_RE.match(lines[i]):
                code_lines.append(lines[i])
                i += 1
            # skip the closing fence if present
            if i < n and CODE_FENCE_RE.match(lines[i]):
                i += 1
            code = "\n".join(code_lines).rstrip() + "\n"
            results.append((path, code))
        else:
            i += 1
    return results

def safe_write_file(base_dir, rel_path, content, overwrite=False):
    target_path = os.path.join(base_dir, rel_path)
    target_dir = os.path.dirname(target_path)
    if target_dir and not os.path.exists(target_dir):
        os.makedirs(target_dir, exist_ok=True)
    if os.path.exists(target_path) and not overwrite:
        return False, target_path
    with open(target_path, 'w', encoding='utf-8') as f:
        f.write(content)
    return True, target_path

def main():
    parser = argparse.ArgumentParser(description="Create files from exported Markdown (canvas) that contains code blocks under headings.")
    parser.add_argument("markdown", help="Path to the markdown file (exported from canvas)")
    parser.add_argument("outdir", help="Output directory where files will be created")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing files")
    args = parser.parse_args()

    if not os.path.isfile(args.markdown):
        print(f"ERROR: markdown file not found: {args.markdown}")
        sys.exit(2)

    with open(args.markdown, 'r', encoding='utf-8') as f:
        md = f.read()

    files = extract_files_from_markdown(md)
    if not files:
        print("No file headings + code fences found in the markdown. Make sure headings use the pattern '## path/to/file.ext' followed by a ``` code block.")
        sys.exit(0)

    print(f"Found {len(files)} file sections. Writing to: {args.outdir}\n")
    summary = []
    for path, code in files:
        ok, target = safe_write_file(args.outdir, path, code, overwrite=args.overwrite)
        summary.append((path, ok, target))

    created = [s for s in summary if s[1]]
    skipped = [s for s in summary if not s[1]]

    if created:
        print("Created files:")
        for p, ok, t in created:
            print(f"  + {p} -> {t}")
    if skipped:
        print("\nSkipped existing files (use --overwrite to replace):")
        for p, ok, t in skipped:
            print(f"  - {p} (exists at {t})")

    print("\nDone.")
    print("If files were skipped because they already exist, run again with --overwrite to replace files.")
    print("Next: cd into the output directory and follow the README instructions.")

if __name__ == "__main__":
    main()
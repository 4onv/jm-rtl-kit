import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys
from . import __version__, audit_css, audit_html

MAX_BYTES = 1024 * 1024
MAX_TOTAL_BYTES = 16 * 1024 * 1024
MAX_FILES = 250
MAX_ENTRIES = 20_000
MAX_FINDINGS = 10_000
SUFFIXES = {".html", ".htm", ".css"}
SKIP_DIRS = {"node_modules", "dist", "build", "vendor", "__pycache__", "venv"}


class _ScanLimit(ValueError):
    """A shared discovery budget has been exhausted."""


def _directory_files(root, budget):
    """Walk in deterministic order without following discovered symlinks."""
    pending = [root]
    while pending:
        directory = pending.pop()
        entries = []
        with os.scandir(directory) as scan:
            for entry in scan:
                budget[0] -= 1
                if budget[0] < 0:
                    raise _ScanLimit(f"Directory discovery exceeded {MAX_ENTRIES} entries.")
                entries.append(entry)
        children = []
        for entry in sorted(entries, key=lambda item: item.name):
            if entry.name.startswith(".") or entry.is_symlink():
                continue
            if entry.is_dir(follow_symlinks=False):
                if entry.name not in SKIP_DIRS:
                    children.append(Path(entry.path))
            elif entry.is_file(follow_symlinks=False) and Path(entry.name).suffix.lower() in SUFFIXES:
                yield Path(entry.path)
        pending.extend(reversed(children))


def _collect_paths(inputs, recursive):
    files, errors, seen = [], [], set()
    budget = [MAX_ENTRIES]
    for path in inputs:
        try:
            if path.is_symlink():
                raise ValueError("Symbolic links are not scanned. Pass a real file or directory.")
            is_directory = path.is_dir()
            if is_directory:
                if not recursive:
                    raise ValueError("Directory inputs require --recursive.")
                candidates = _directory_files(path, budget)
            else:
                if path.suffix.lower() not in SUFFIXES or not path.is_file():
                    raise ValueError("Expected a regular HTML or CSS file.")
                candidates = (path,)
            matched = False
            for candidate in candidates:
                matched = True
                key = candidate.resolve()
                if key in seen:
                    continue
                if len(files) == MAX_FILES:
                    raise _ScanLimit(f"Scan is limited to {MAX_FILES} distinct files.")
                seen.add(key)
                files.append(candidate)
            if not matched:
                raise ValueError("No supported HTML or CSS files found in the directory.")
        except _ScanLimit as exc:
            errors.append({"file": str(path), "error": str(exc)})
            break
        except (OSError, RuntimeError, ValueError) as exc:
            errors.append({"file": str(path), "error": str(exc)})
    return files, errors


def main(argv=None):
    parser = argparse.ArgumentParser(description="Review HTML and CSS for direction-sensitive layout signals.")
    parser.add_argument("files", nargs="+", type=Path, help="UTF-8 .html/.htm or .css files; directories with --recursive (not URLs)")
    parser.add_argument("--recursive", action="store_true", help="Scan supported source files in supplied directories")
    parser.add_argument("--json", action="store_true", help="Print a structured report")
    parser.add_argument("--fail-on-findings", action="store_true", help="Return 1 when review hints are found")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    files, errors = _collect_paths(args.files, args.recursive)
    reports = []
    remaining_bytes = MAX_TOTAL_BYTES
    remaining_findings = MAX_FINDINGS
    for path in files:
        try:
            # Recheck in case the file changed after discovery. This is a
            # local developer tool, not a sandbox for hostile directories.
            suffix = path.suffix.lower()
            if suffix not in SUFFIXES or path.is_symlink() or not path.is_file():
                raise ValueError("Expected a regular HTML or CSS file.")
            with path.open("rb") as handle:
                data = handle.read(min(MAX_BYTES, remaining_bytes) + 1)
            remaining_bytes -= len(data)
            if remaining_bytes < 0:
                errors.append({"file": str(path), "error": "Scan exceeded the 16 MiB combined read budget."})
                break
            if len(data) > MAX_BYTES:
                raise ValueError("File exceeds the 1 MiB limit.")
            source = data.decode("utf-8-sig")
            findings = (audit_css if suffix == ".css" else audit_html)(source)
            if len(findings) > remaining_findings:
                reports.append({"file": str(path), "findings": [asdict(f) for f in findings[:remaining_findings]]})
                errors.append({"file": str(path), "error": f"Scan exceeded {MAX_FINDINGS} findings; report is partial."})
                break
            reports.append({"file": str(path), "findings": [asdict(f) for f in findings]})
            remaining_findings -= len(findings)
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append({"file": str(path), "error": str(exc)})
    total = sum(len(r["findings"]) for r in reports)
    if args.json:
        print(json.dumps({"version": __version__, "findings_count": total,
                          "files": reports, "errors": errors}, ensure_ascii=True, indent=2))
    else:
        # Escape control characters from user-supplied paths and attributes.
        def safe(value):
            return ascii(value)[1:-1]
        for report in reports:
            for f in report["findings"]:
                print(f'{safe(report["file"])}:{f["line"]}: {f["rule"]}: {safe(f["message"])} {safe(f["suggestion"])}')
        for error in errors:
            print(f'{safe(error["file"])}: {safe(error["error"])}', file=sys.stderr)
        print(f"{total} review hint(s) across {len(reports)} file(s).")
    return 2 if errors else int(args.fail_on_findings and total > 0)


if __name__ == "__main__":
    raise SystemExit(main())

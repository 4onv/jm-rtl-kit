import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from . import __version__, audit_css, audit_html

MAX_BYTES = 1024 * 1024


def main(argv=None):
    parser = argparse.ArgumentParser(description="Review HTML and CSS for direction-sensitive layout signals.")
    parser.add_argument("files", nargs="+", type=Path, help="UTF-8 .html/.htm or .css files (not URLs or directories)")
    parser.add_argument("--json", action="store_true", help="Print a structured report")
    parser.add_argument("--fail-on-findings", action="store_true", help="Return 1 when review hints are found")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    reports, errors = [], []
    for path in args.files:
        try:
            suffix = path.suffix.lower()
            if suffix not in {".html", ".htm", ".css"} or not path.is_file():
                raise ValueError("Expected a regular HTML or CSS file.")
            with path.open("rb") as handle:
                data = handle.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ValueError("File exceeds the 1 MiB limit.")
            source = data.decode("utf-8-sig")
            findings = (audit_css if suffix == ".css" else audit_html)(source)
            reports.append({"file": str(path), "findings": [asdict(f) for f in findings]})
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

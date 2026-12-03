"""Check the Lab 19 release manifest; this command never rewrites checksums."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

LOCKED_PATHS = ('docs/guide/app.js', 'docs/guide/index.html', 'docs/guide/styles.css', 'lab/config/pytest.ini', 'lab/config/requirements.txt', 'lab/raw-data/logix_corpus_v1.json', 'lab/raw-data/logix_corpus_v2_update.json', 'lab/raw-data/logix_recalled_chunk.json', 'lab/src/lakehouse_engine.py', 'lab/tests/autograder/test_lab.py', 'lab/tests/conftest.py', 'lab/tests/test_content_scope.py', 'lab/tests/test_edge_cases.py', 'lab/tests/test_frozen.py', 'lab/tools/build_guide.py', 'lab/tools/check_frozen.py', 'lab/tools/test_lab.py')


def verify(root: Path | None = None) -> dict:
    root = (root or Path(__file__).resolve().parents[2]).resolve()
    manifest = root / "lab/config/FROZEN.sha256"
    issues = []
    entries = {}
    try:
        lines = manifest.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as error:
        return {"checked": 0, "issues": [{"status": "INVALID", "path": "lab/config/FROZEN.sha256", "reason": str(error)}]}
    for number, line in enumerate(lines, 1):
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match:
            issues.append({"status": "INVALID", "path": "lab/config/FROZEN.sha256", "reason": f"Malformed line {number}"})
            continue
        digest, relative = match.groups()
        path = PurePosixPath(relative)
        if path.is_absolute() or ".." in path.parts or ":" in relative or "\\" in relative or path.as_posix() != relative:
            issues.append({"status": "INVALID", "path": relative, "reason": "Expected a normalized repository-relative path"})
            continue
        if relative.casefold() in {item.casefold() for item in entries}:
            issues.append({"status": "INVALID", "path": relative, "reason": "Duplicate manifest entry"})
            continue
        entries[relative] = digest
    for missing in sorted(set(LOCKED_PATHS) - entries.keys()):
        issues.append({"status": "INVALID", "path": missing, "reason": "Missing manifest entry"})
    for unexpected in sorted(entries.keys() - set(LOCKED_PATHS)):
        issues.append({"status": "INVALID", "path": unexpected, "reason": "Unexpected manifest entry"})
    checked = 0
    for relative, expected in entries.items():
        if relative not in LOCKED_PATHS:
            continue
        path = root / relative
        if not path.resolve().is_relative_to(root):
            issues.append({"status": "INVALID", "path": relative, "reason": "File resolves outside repository"})
            continue
        try:
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
        except FileNotFoundError:
            issues.append({"status": "MISSING", "path": relative, "reason": "Protected file is missing"})
        except OSError as error:
            issues.append({"status": "UNREADABLE", "path": relative, "reason": str(error)})
        else:
            checked += 1
            if actual != expected:
                issues.append({"status": "CHANGED", "path": relative, "reason": "SHA-256 differs from release manifest"})
    return {"checked": checked, "issues": issues}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print a machine-readable report")
    args = parser.parse_args()
    report = verify()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif report["issues"]:
        print("FROZEN FAILED — restore protected files from the trusted assignment release:")
        for issue in report["issues"]:
            print(f"  {issue['status']}: {issue['path']} — {issue['reason']}")
    else:
        print(f"FROZEN OK: {report['checked']}/{len(LOCKED_PATHS)} protected files match.")
    return 1 if report["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

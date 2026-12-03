"""Lab 19 release integrity checks; learner code and evidence stay editable."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("integrity_checker", ROOT / "lab/tools/check_frozen.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


@pytest.fixture
def copied_release(tmp_path):
    destination = tmp_path / "release"
    shutil.copytree(ROOT, destination, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv"))
    return destination


def test_release_frozen_manifest_matches():
    result = checker.verify(ROOT)
    assert result == {"checked": len(checker.LOCKED_PATHS), "issues": []}


@pytest.mark.parametrize("relative", ["lab/tests/conftest.py", "lab/tests/autograder/test_lab.py", "lab/tools/check_frozen.py", "docs/guide/index.html"])
def test_changed_protected_file_is_detected(copied_release, relative):
    path = copied_release / relative
    path.write_bytes(path.read_bytes() + b"\n# changed\n")
    assert any(issue["status"] == "CHANGED" and issue["path"] == relative for issue in checker.verify(copied_release)["issues"])


def test_missing_protected_file_is_detected(copied_release):
    relative = next(path for path in checker.LOCKED_PATHS if path.startswith("lab/raw-data/"))
    (copied_release / relative).unlink()
    assert any(issue["status"] == "MISSING" and issue["path"] == relative for issue in checker.verify(copied_release)["issues"])


def test_learner_code_report_and_results_remain_editable(copied_release):
    for relative in ("lab/src/template.py", "report/individual/MSSV_HoTen.md", "lab/results/my-output.txt"):
        (copied_release / relative).write_text("learner work\n", encoding="utf-8")
    assert checker.verify(copied_release)["issues"] == []


@pytest.mark.parametrize("damage", ["missing", "malformed", "duplicate", "unsafe", "omitted"])
def test_invalid_manifest_is_rejected(copied_release, damage):
    manifest = copied_release / "lab/config/FROZEN.sha256"
    original = manifest.read_text(encoding="utf-8")
    if damage == "missing":
        manifest.unlink()
    else:
        changed = {"malformed": "invalid\n", "duplicate": original + original.splitlines()[0] + "\n", "unsafe": "0" * 64 + "  ../outside.py\n", "omitted": "\n".join(original.splitlines()[1:]) + "\n"}
        manifest.write_text(changed[damage], encoding="utf-8")
    assert any(issue["status"] == "INVALID" for issue in checker.verify(copied_release)["issues"])


def test_pytest_stops_before_collection_on_changed_engine(copied_release):
    engine = next(path for path in checker.LOCKED_PATHS if path.startswith("lab/src/") and path.endswith("_engine.py"))
    with (copied_release / engine).open("ab") as handle:
        handle.write(b"\n# changed\n")
    env = dict(os.environ, LAB_TARGET="starter", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    result = subprocess.run([sys.executable, "lab/tools/test_lab.py", "--collect-only", "-q", "-p", "no:cacheprovider"], cwd=copied_release, env=env, capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert result.returncode == 4, result.stdout + result.stderr
    assert "FROZEN" in result.stdout + result.stderr
    assert engine in result.stdout + result.stderr

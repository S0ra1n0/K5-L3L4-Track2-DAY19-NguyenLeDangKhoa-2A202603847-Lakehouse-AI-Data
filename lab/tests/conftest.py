"""Select the implementation for Lab 19; the default is its student template."""
import importlib
import importlib.util
import os
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lab/src"))
TARGET = os.environ.get("LAB_TARGET", "starter").strip().lower()
if TARGET not in {"starter", "solution"}:
    raise pytest.UsageError("LAB_TARGET must be starter or solution")
CODE = ROOT / ("lab/src/template.py" if TARGET == "starter" else "lab/supporter/solution.py")
if not CODE.is_file():
    raise pytest.UsageError("Reference solution is available only in the separate supporter pack")

@pytest.fixture(scope="session")
def lab():
    spec = importlib.util.spec_from_file_location("lab_implementation", CODE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

@pytest.fixture(scope="session")
def engine():
    return importlib.import_module("lakehouse_engine")


def pytest_configure(config):
    config.addinivalue_line("markers", "stretch: Lakehouse Iceberg v2-to-v3 bonus tests")
    checker_path = ROOT / "lab/tools/check_frozen.py"
    try:
        spec = importlib.util.spec_from_file_location("release_integrity", checker_path)
        checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checker)
        report = checker.verify(ROOT)
    except Exception as error:
        raise pytest.UsageError(f"FROZEN checker unavailable: {error}") from error
    if report["issues"]:
        names = ", ".join(issue["path"] for issue in report["issues"])
        raise pytest.UsageError("FROZEN failed: " + names + ". Run python lab/tools/check_frozen.py and restore the trusted release.")

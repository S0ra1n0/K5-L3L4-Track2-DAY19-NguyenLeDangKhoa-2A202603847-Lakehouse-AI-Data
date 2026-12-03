"""Run the local Lab 19 test suite with its own configuration and repository root."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]

def main() -> int:
    command = [sys.executable, "-m", "pytest", "-c", str(ROOT / "lab/config/pytest.ini"), "--rootdir", str(ROOT), *sys.argv[1:]]
    return subprocess.run(command, cwd=ROOT).returncode

if __name__ == "__main__":
    raise SystemExit(main())

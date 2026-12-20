"""Run the ESP32 host tests and project lint rules from any directory."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    """Run both checks and return a failure status if either fails."""
    tests = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "esp32/tests/host/",
            "--cov=esp32",
            "--cov-branch",
            "--cov-report=term-missing",
        ],
        cwd=ROOT,
    )
    lint = subprocess.run([sys.executable, "-m", "ruff", "check", "esp32"], cwd=ROOT)
    return tests.returncode or lint.returncode


if __name__ == "__main__":
    sys.exit(main())

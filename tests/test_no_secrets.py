"""Fails if a credential is written in the source code again."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSIGNED_SECRET = re.compile(r"\b\w*(?:api_?key|password|token|secret)\w*\s*=\s*f?['\"][^'\"{]{8,}['\"]", re.I)


def test_no_hard_coded_credentials():
    found = []
    for path in ROOT.rglob("*.py"):
        if path.name == "rec_rc.py" or "tests" in path.parts or ".venv" in path.parts:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if ASSIGNED_SECRET.search(line):
                found.append(f"{path.relative_to(ROOT)}:{number}")
    assert not found, f"Move these values to .env: {found}"

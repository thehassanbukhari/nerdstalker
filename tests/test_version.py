import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_about_version_matches_pyproject():
    project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    version = re.search(r'^version = "(.+)"', project, re.M).group(1)
    page = (ROOT / "src/nerdstalker/templates/app.html").read_text(encoding="utf-8")
    assert f"v{version} &middot;" in page

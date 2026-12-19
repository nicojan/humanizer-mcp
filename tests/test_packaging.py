"""The repo installs as the `humanizer-mcp` distribution: uvx builds a wheel
from a git SHA and runs its console script, so the wheel must carry the data
and the dependencies must be pinned to the versions the image is tested on."""

import os
import re
import shutil
import subprocess
import tomllib
import zipfile
from pathlib import Path

import pytest

from humanizer_mcp.storage.json_store import VALID_FILES
from tests.support.stdio_client import call_tool_over_stdio

REPO = Path(__file__).resolve().parents[1]
PYPROJECT = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))


def _lock_versions() -> dict[str, str]:
    pins = {}
    for line in (REPO / "requirements.lock").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([A-Za-z0-9_.-]+)==([^\s;]+)", line)
        if m:
            pins[m.group(1).lower()] = m.group(2)
    return pins


PIN = re.compile(r"([A-Za-z0-9_.-]+)==([0-9][0-9A-Za-z.]*)(?:\s*;\s*(.+))?")


def _pins() -> dict[str, str]:
    pins = {}
    for dep in PYPROJECT["project"]["dependencies"]:
        m = PIN.fullmatch(dep)
        assert m, f"not an exact pin: {dep}"
        pins[m.group(1).lower()] = m.group(2)
    return pins


def test_dependencies_pinned_exactly():
    pins = _pins()
    lock = _lock_versions()
    for name, version in pins.items():
        if name in lock:
            assert lock[name] == version, f"{name}=={version} differs from requirements.lock ({lock[name]})"
    assert {"mcp", "pydantic", "pydantic-core", "uvicorn", "starlette", "anyio", "httpx"} <= set(pins)


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv not installed")
def test_declared_pins_cover_the_whole_closure():
    """Resolving the package with no constraints must pick exactly the pinned
    versions: a transitive package left unpinned would float to its newest
    release on every cold install of an unchanged commit."""
    out = subprocess.run(
        ["uv", "pip", "compile", str(REPO / "pyproject.toml"), "--universal",
         "--python-version", "3.12", "--no-header", "--no-annotate", "-q"],
        check=True, capture_output=True, text=True, timeout=300,
    ).stdout
    pins = _pins()
    resolved = {}
    for line in out.splitlines():
        m = PIN.fullmatch(line.strip())
        if m:
            resolved[m.group(1).lower()] = m.group(2)
    assert resolved, "uv pip compile resolved nothing"
    unpinned = {n: v for n, v in resolved.items() if pins.get(n) != v}
    assert not unpinned, f"resolved but not pinned to that version: {unpinned}"


def test_console_script():
    assert PYPROJECT["project"]["name"] == "humanizer-mcp"
    assert PYPROJECT["project"]["scripts"]["humanizer-mcp"] == "humanizer_mcp.server:main"


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv not installed")
def test_wheel_contents(tmp_path):
    subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(tmp_path), str(REPO)],
        check=True, capture_output=True, timeout=300,
    )
    (wheel,) = tmp_path.glob("humanizer_mcp-*.whl")
    names = zipfile.ZipFile(wheel).namelist()
    for stem in VALID_FILES:
        assert f"humanizer_mcp/data/{stem}.json" in names
    assert "humanizer_mcp/server.py" in names
    (entry_points,) = [n for n in names if n.endswith(".dist-info/entry_points.txt")]
    text = zipfile.ZipFile(wheel).read(entry_points).decode()
    assert "humanizer-mcp = humanizer_mcp.server:main" in text
    assert not [n for n in names if n.split("/")[0] in {"tests", "eval", "docs", "data"}]

    # The installed wheel must find its own data: run it through uvx from an
    # empty cwd with no data override, so neither the repo's data/ nor
    # HUMANIZER_DATA_DIR can stand in for the package data.
    env = {k: v for k, v in os.environ.items() if k not in {"HUMANIZER_DATA_DIR", "PYTHONPATH", "VIRTUAL_ENV"}}
    report = call_tool_over_stdio(
        ["uvx", "--python", "3.12", "--from", str(wheel), "humanizer-mcp"],
        "humanizer_check_text",
        {"params": {"text": "A plain sentence."}},
        timeout=240,
        env=env,
        cwd=tmp_path,
    )
    assert "prohibitions_clear" in report

"""The data ships inside the public package, so it carries no URL at all: no
hosted endpoint, no domain of a private brand."""

import re
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[2] / "data"
URL = re.compile(r"https?://")
FILES = sorted(DATA.glob("*.json"))


def test_data_files_found():
    assert len(FILES) == 11


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_no_url_in_data(path):
    assert not URL.search(path.read_text(encoding="utf-8"))


def test_url_pattern_discriminates():
    assert URL.search('"url": "https://example.org/mcp"')
    assert not URL.search('"server": "mcp-writer"')

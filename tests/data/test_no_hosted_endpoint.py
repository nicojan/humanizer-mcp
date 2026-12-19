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


def test_ecosystem_workflow_names_no_server():
    """The shipped data describes its place in a writing pipeline generically:
    an installer has none of the maintainer's other servers."""
    import json

    block = json.dumps(json.loads((DATA / "foundation.json").read_text(encoding="utf-8"))["ecosystem_workflow"])
    assert not re.search(r"\bmcp-[a-z]", block)


def test_server_name_pattern_discriminates():
    assert re.search(r"\bmcp-[a-z]", "Call mcp-example last")
    assert not re.search(r"\bmcp-[a-z]", "Call this server last")

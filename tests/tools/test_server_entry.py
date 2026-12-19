"""The server builds on demand and runs over stdio (the uvx install path)."""

import asyncio
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

from humanizer_mcp.storage import json_store
from tests.support.stdio_client import call_tool_over_stdio

REPO = Path(__file__).resolve().parents[2]


def _env() -> dict:
    env = {k: v for k, v in os.environ.items() if k != "HUMANIZER_DATA_DIR"}
    env["PYTHONPATH"] = str(REPO)
    return env


def test_import_has_no_side_effects():
    # A fresh interpreter, so every module the server imports runs its
    # module-level code here, not only server.py. Real data, so an
    # import-time init_storage() or load_json() would fill the cache.
    code = (
        "import humanizer_mcp.server\n"
        "from humanizer_mcp.storage import json_store\n"
        "assert json_store._CACHE == {}, sorted(json_store._CACHE)\n"
    )
    env = _env()
    env["HUMANIZER_DATA_DIR"] = str(REPO / "data")
    proc = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr


def test_create_server_registers_13_humanizer_tools():
    from humanizer_mcp.server import create_server

    tools = asyncio.run(create_server().list_tools())
    names = [t.name for t in tools]
    assert len(names) == 13
    assert all(n.startswith("humanizer_") for n in names)
    assert "humanizer_check_text" in names


def test_stdio_round_trip(tmp_path):
    report = call_tool_over_stdio(
        [sys.executable, "-m", "humanizer_mcp.server"],
        "humanizer_check_text",
        {"params": {"text": "A plain sentence."}},
        env=_env(),
        cwd=tmp_path,
    )
    assert "prohibitions_clear" in report


def _rpc(id_, method, params=None):
    msg = {"jsonrpc": "2.0", "method": method}
    if id_ is not None:
        msg["id"] = id_
    if params is not None:
        msg["params"] = params
    return json.dumps(msg) + "\n"


def test_stdio_stdout_is_protocol_only(tmp_path):
    """Every stdout line through a full session (initialize, tools/list and a
    tools/call that runs the checker) must be a JSON-RPC message."""
    proc = subprocess.Popen(
        [sys.executable, "-m", "humanizer_mcp.server"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, env=_env(), cwd=tmp_path,
    )
    try:
        proc.stdin.write(_rpc(1, "initialize", {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"},
        }))
        proc.stdin.flush()
        first = json.loads(proc.stdout.readline())
        assert first["result"]["serverInfo"]["name"] == "humanizer_mcp"
        proc.stdin.write(_rpc(None, "notifications/initialized"))
        proc.stdin.write(_rpc(2, "tools/list"))
        proc.stdin.write(_rpc(3, "tools/call", {
            "name": "humanizer_check_text",
            "arguments": {"params": {"text": "It's not a tool. It's a partner \u2014 truly."}},
        }))
        proc.stdin.flush()
        lines = []
        while True:
            line = proc.stdout.readline()
            assert line, "server closed stdout before answering tools/call"
            lines.append(line)
            if json.loads(line).get("id") == 3:
                break
    finally:
        proc.kill()
        proc.wait()
    parsed = [json.loads(ln) for ln in lines]  # raises on any non-JSON line
    call = next(m for m in parsed if m.get("id") == 3)
    assert "prohibitions_clear" in call["result"]["content"][0]["text"]

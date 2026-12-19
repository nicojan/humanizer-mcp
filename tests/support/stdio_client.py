"""Drive a stdio MCP server the way a client does: initialize, then one
tools/call. Used by the server entry tests and the packaging checks."""

import asyncio
import json
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


async def _call(cmd: list[str], tool: str, arguments: dict, env: dict | None, cwd: Path | None, timeout: float) -> dict:
    params = StdioServerParameters(command=cmd[0], args=cmd[1:], env=env, cwd=cwd)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=timeout)) as session:
            await session.initialize()
            result = await session.call_tool(tool, arguments)
    if result.isError:
        raise RuntimeError(f"{tool} returned an error: {result.content}")
    return json.loads(result.content[0].text)


def call_tool_over_stdio(
    cmd: list[str],
    tool: str,
    arguments: dict,
    timeout: float = 60,
    env: dict | None = None,
    cwd: Path | None = None,
) -> dict:
    """Start `cmd` as a stdio MCP server, call `tool` once, return its JSON result."""
    return asyncio.run(asyncio.wait_for(_call(cmd, tool, arguments, env, cwd, timeout), timeout))

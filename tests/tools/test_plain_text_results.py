"""Every tool answers with plain JSON text and no structured copy.

FastMCP turns a str return into structuredContent {"result": "<str>"} unless
the tool sets structured_output=False, and Claude Code shows the model that
copy: the report arrives as JSON escaped inside a string."""

import asyncio

from humanizer_mcp.server import create_server


def test_no_tool_declares_an_output_schema():
    tools = asyncio.run(create_server().list_tools())
    assert len(tools) == 13
    assert [t.name for t in tools if t.outputSchema is not None] == []


def test_check_text_returns_unstructured_json_text():
    server = create_server()
    result = asyncio.run(
        server.call_tool("humanizer_check_text", {"params": {"text": "A plain sentence."}})
    )
    # call_tool returns the content blocks alone when the tool is unstructured,
    # and a (content, structured) pair when it is not.
    assert not isinstance(result, tuple)
    assert result[0].text.startswith('{"prohibitions_clear"')

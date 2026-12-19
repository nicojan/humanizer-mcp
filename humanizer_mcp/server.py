"""mcp-humanizer server entry point.

`humanizer-mcp` (the console script) runs over stdio, which is how a local
install through uvx is launched. The Docker image runs
`python -m humanizer_mcp.server --transport http` (Streamable HTTP via uvicorn).
Importing this module builds nothing: `create_server()` does the work."""

import argparse
import logging
import os
import sys

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from humanizer_mcp.checker.loader import check_self_review_at_startup
from humanizer_mcp.middleware import CFConnectingIPLogMiddleware
from humanizer_mcp.storage.json_store import init_storage
from humanizer_mcp.tools.check import register_check_tools
from humanizer_mcp.tools.read import register_read_tools

PORT = int(os.environ.get("PORT", "8016"))
HOST = os.environ.get("HOST", "0.0.0.0")

# Public hostname this server is served under, used for DNS-rebinding
# protection in HTTP mode. Set PUBLIC_HOST to your own domain when deploying
# behind a reverse proxy or tunnel; the localhost entries cover local
# development. Stdio mode (the default) does not use it.
PUBLIC_HOST = os.environ.get("PUBLIC_HOST", "mcp-humanizer.example.com")
ALLOWED_HOSTS = [PUBLIC_HOST, f"localhost:{PORT}", f"127.0.0.1:{PORT}"]

logging.basicConfig(
    level=logging.INFO,
    format="[%(levelname)s] %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)

SERVER_INSTRUCTIONS = (
    "Rules and a deterministic checker for making prose read as if a person "
    "wrote it. Use this whenever you are drafting or revising prose for a "
    "human reader (articles, emails, marketing, cover letters, docs, narrative) "
    "and it matters that the result does not sound AI-generated.\n"
    "The loop below is required. (1) Call humanizer_get_summary for a quick "
    "edit, or humanizer_get_guide for a major writing task (about 40k tokens in "
    "full; if your client caps tool output, page it with part='core', then "
    "'lexical', 'anti_patterns' and 'caveats'). (2) Write or revise the draft. "
    "(3) Call humanizer_check_text on your draft. Resolve every hard_violation so "
    "prohibitions_clear is true, and for each must_clear item rewrite only the "
    "flagged span or justify the item. (4) Re-run humanizer_check_text; stop "
    "after two fix rounds and justify any must_clear item left. A "
    "hard_violation is never justified, so keep fixing until prohibitions_clear "
    "is true. Then make one last "
    "humanizer_check_text call on the assembled document with rubric=\"full\" "
    "and do the self-review against your draft, changing only the spans an item "
    "points to. If the self-review changed anything, run humanizer_check_text "
    "once more and confirm prohibitions_clear is true before returning. "
    "Reading the rules alone leaves violations in place. The check-fix "
    "loop catches them."
)


def create_server() -> FastMCP:
    """Build the server: load the data, validate the rubric, register tools."""
    mcp = FastMCP(
        "humanizer_mcp",
        instructions=SERVER_INSTRUCTIONS,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=ALLOWED_HOSTS,
        ),
    )

    logger.info("Initializing storage layer")
    init_storage()

    check_self_review_at_startup()

    logger.info("Registering read tools")
    register_read_tools(mcp)

    logger.info("Registering check tools")
    register_check_tools(mcp)
    return mcp


def _run_http(mcp: FastMCP) -> None:
    import uvicorn

    logger.info(f"Starting mcp-humanizer on {HOST}:{PORT}")
    # CRITICAL: Use uvicorn.run() with the ASGI app directly.
    # Do NOT use mcp.run() for HTTP, which ignores HOST/PORT env vars and
    # defaults to 127.0.0.1:8000, unreachable from outside the container.
    app = CFConnectingIPLogMiddleware(mcp.streamable_http_app())
    # Trust X-Forwarded-Proto from a TLS-terminating reverse proxy bound to
    # localhost, so the /mcp/ -> /mcp redirect keeps https instead of sending
    # clients to http://. Safe only when the proxy is the sole path to this
    # port; do not set this if the port is reachable directly.
    uvicorn.run(app, host=HOST, port=PORT, proxy_headers=True, forwarded_allow_ips="*")


def main(argv: list[str] | None = None) -> None:
    """Console script entry point. Defaults to stdio; `--transport http` serves
    Streamable HTTP on HOST:PORT."""
    parser = argparse.ArgumentParser(prog="humanizer-mcp", description=__doc__.splitlines()[0])
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    args = parser.parse_args(argv)
    mcp = create_server()
    if args.transport == "http":
        _run_http(mcp)
    else:
        # stdout carries the MCP frames; logging goes to stderr (basicConfig above).
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

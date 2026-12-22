"""`atlas mcp`: run the MCP server on stdio."""
from __future__ import annotations

import sys


def register(sub, common) -> None:
    s = sub.add_parser("mcp", help="run the MCP server on stdio")

    def run(args):
        from atlas_cli import mcp_server
        mcp_server.serve()
        sys.exit(0)

    s.set_defaults(run=run)

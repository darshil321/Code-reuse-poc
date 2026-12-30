#!/usr/bin/env python3
"""MCP server (stdio) in front of server.py: find_existing, bring_here, show_existing, who_uses, check_file. Add to Claude Code with:
claude mcp add code-graph -- python3 /path/to/code/mcp_server.py"""

from tools.mcp.answer import serve

if __name__ == "__main__":
    serve()

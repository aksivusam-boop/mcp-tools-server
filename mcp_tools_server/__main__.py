"""Runnable MCP server exposing a few example tools.

Start it directly (``python -m mcp_tools_server``) or wire it into an MCP client
config. Example Claude Desktop / Claude CLI entry:

    {
      "mcpServers": {
        "tools": { "command": "python", "args": ["-m", "mcp_tools_server"] }
      }
    }
"""
from __future__ import annotations

import textwrap

from .server import MCPServer

server = MCPServer()


@server.tool(
    name="echo",
    description="Echo back the provided text.",
    input_schema={
        "type": "object",
        "properties": {"text": {"type": "string"}},
        "required": ["text"],
    },
)
def echo(args: dict) -> str:
    return str(args.get("text", ""))


@server.tool(
    name="add",
    description="Add two numbers and return the sum.",
    input_schema={
        "type": "object",
        "properties": {"a": {"type": "number"}, "b": {"type": "number"}},
        "required": ["a", "b"],
    },
)
def add(args: dict) -> str:
    return str(args["a"] + args["b"])


@server.tool(
    name="wrap_text",
    description="Hard-wrap text to a given column width.",
    input_schema={
        "type": "object",
        "properties": {
            "text": {"type": "string"},
            "width": {"type": "integer", "minimum": 1, "default": 72},
        },
        "required": ["text"],
    },
)
def wrap_text(args: dict) -> str:
    return textwrap.fill(str(args["text"]), width=int(args.get("width", 72)))


if __name__ == "__main__":
    server.serve_stdio()

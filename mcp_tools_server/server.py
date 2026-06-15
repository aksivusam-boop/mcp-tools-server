"""A small Model Context Protocol (MCP) server over JSON-RPC 2.0 / stdio.

This implements the slice of MCP that matters for exposing tools to an MCP
client (such as Claude Desktop or the Claude CLI): the ``initialize`` handshake
plus ``tools/list`` and ``tools/call``. It depends only on the standard library,
so the request dispatch is trivially unit-testable.

Wire format: one JSON object per line on stdin, one JSON response per line on
stdout (newline-delimited JSON, as used by MCP's stdio transport).
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from typing import Callable, Iterable

PROTOCOL_VERSION = "2024-11-05"

# JSON-RPC error codes.
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

ToolFunc = Callable[[dict], str]


@dataclass(frozen=True)
class ToolDef:
    name: str
    description: str
    input_schema: dict
    func: ToolFunc

    def listing(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }


class MCPServer:
    def __init__(self, name: str = "mcp-tools-server", version: str = "0.1.0") -> None:
        self.name = name
        self.version = version
        self._tools: dict[str, ToolDef] = {}

    def tool(
        self, name: str, description: str, input_schema: dict
    ) -> Callable[[ToolFunc], ToolFunc]:
        """Decorator to register a tool function."""

        def register(func: ToolFunc) -> ToolFunc:
            self._tools[name] = ToolDef(name, description, input_schema, func)
            return func

        return register

    # --- JSON-RPC dispatch ----------------------------------------------
    def handle(self, request: dict) -> dict | None:
        """Process one JSON-RPC request. Returns None for notifications."""
        if request.get("jsonrpc") != "2.0" or "method" not in request:
            return _error(request.get("id"), INVALID_REQUEST, "invalid JSON-RPC request")

        method = request["method"]
        req_id = request.get("id")
        params = request.get("params") or {}
        is_notification = "id" not in request

        try:
            if method == "initialize":
                result = self._initialize()
            elif method in ("notifications/initialized", "initialized"):
                return None  # client ack; nothing to return
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": [t.listing() for t in self._tools.values()]}
            elif method == "tools/call":
                result = self._call_tool(params)
            else:
                return _error(req_id, METHOD_NOT_FOUND, f"unknown method: {method}")
        except _RpcError as exc:
            return _error(req_id, exc.code, exc.message)

        if is_notification:
            return None
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _initialize(self) -> dict:
        return {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": self.name, "version": self.version},
        }

    def _call_tool(self, params: dict) -> dict:
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not name:
            raise _RpcError(INVALID_PARAMS, "missing tool name")
        tool = self._tools.get(name)
        if tool is None:
            raise _RpcError(INVALID_PARAMS, f"no such tool: {name}")
        try:
            text = tool.func(arguments)
            return {"content": [{"type": "text", "text": str(text)}], "isError": False}
        except Exception as exc:  # report tool failures in-band, per MCP
            return {
                "content": [{"type": "text", "text": f"tool error: {exc}"}],
                "isError": True,
            }

    # --- stdio loop ------------------------------------------------------
    def serve_stdio(self, stdin: Iterable[str] | None = None, stdout=None) -> None:
        stdin = stdin if stdin is not None else sys.stdin
        stdout = stdout if stdout is not None else sys.stdout
        for line in stdin:
            line = line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
            except json.JSONDecodeError:
                _write(stdout, _error(None, PARSE_ERROR, "parse error"))
                continue
            response = self.handle(request)
            if response is not None:
                _write(stdout, response)


class _RpcError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _error(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _write(stdout, obj: dict) -> None:
    stdout.write(json.dumps(obj) + "\n")
    stdout.flush()

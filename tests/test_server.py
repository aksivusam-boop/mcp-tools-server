import io
import json
import unittest

from mcp_tools_server.server import MCPServer, METHOD_NOT_FOUND, INVALID_PARAMS


def make_server() -> MCPServer:
    server = MCPServer(name="test", version="9.9")

    @server.tool("echo", "echo text", {"type": "object", "properties": {"text": {"type": "string"}}})
    def _echo(args):
        return args["text"]

    @server.tool("boom", "always fails", {"type": "object", "properties": {}})
    def _boom(args):
        raise RuntimeError("kaboom")

    return server


class TestDispatch(unittest.TestCase):
    def setUp(self):
        self.server = make_server()

    def test_initialize(self):
        resp = self.server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(resp["result"]["serverInfo"], {"name": "test", "version": "9.9"})
        self.assertIn("tools", resp["result"]["capabilities"])

    def test_tools_list(self):
        resp = self.server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {t["name"] for t in resp["result"]["tools"]}
        self.assertEqual(names, {"echo", "boom"})

    def test_tools_call_success(self):
        resp = self.server.handle(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "echo", "arguments": {"text": "hi"}},
            }
        )
        self.assertFalse(resp["result"]["isError"])
        self.assertEqual(resp["result"]["content"][0]["text"], "hi")

    def test_tool_error_is_in_band(self):
        resp = self.server.handle(
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "boom"}}
        )
        # MCP reports tool failures via isError, not a JSON-RPC error
        self.assertNotIn("error", resp)
        self.assertTrue(resp["result"]["isError"])
        self.assertIn("kaboom", resp["result"]["content"][0]["text"])

    def test_unknown_tool(self):
        resp = self.server.handle(
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "nope"}}
        )
        self.assertEqual(resp["error"]["code"], INVALID_PARAMS)

    def test_unknown_method(self):
        resp = self.server.handle({"jsonrpc": "2.0", "id": 6, "method": "frobnicate"})
        self.assertEqual(resp["error"]["code"], METHOD_NOT_FOUND)

    def test_notification_returns_none(self):
        self.assertIsNone(self.server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))


class TestStdioLoop(unittest.TestCase):
    def test_round_trip_over_streams(self):
        server = make_server()
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "echo", "arguments": {"text": "pong"}}},
        ]
        stdin = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
        stdout = io.StringIO()
        server.serve_stdio(stdin=stdin, stdout=stdout)
        lines = [json.loads(l) for l in stdout.getvalue().splitlines()]
        self.assertEqual(lines[0]["id"], 1)
        self.assertEqual(lines[1]["result"]["content"][0]["text"], "pong")


if __name__ == "__main__":
    unittest.main()

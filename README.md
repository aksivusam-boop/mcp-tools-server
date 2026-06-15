# mcp-tools-server

A small, **dependency-free Model Context Protocol (MCP) server** that exposes
tools to MCP clients such as Claude Desktop or the Claude CLI. It implements the
JSON-RPC 2.0 handshake (`initialize`) plus `tools/list` and `tools/call` over
the newline-delimited **stdio transport**.

Because it is pure standard library, the request dispatch is a plain function
from a request dict to a response dict — easy to read and exhaustively tested.

## Define a tool

```python
from mcp_tools_server import MCPServer

server = MCPServer(name="my-tools")

@server.tool(
    name="add",
    description="Add two numbers.",
    input_schema={
        "type": "object",
        "properties": {"a": {"type": "number"}, "b": {"type": "number"}},
        "required": ["a", "b"],
    },
)
def add(args: dict) -> str:
    return str(args["a"] + args["b"])

if __name__ == "__main__":
    server.serve_stdio()
```

## Try it from the shell

The server speaks one JSON object per line. Pipe a couple of requests in:

```bash
printf '%s\n%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"add","arguments":{"a":2,"b":3}}}' \
  | python -m mcp_tools_server
```

## Register with an MCP client

```json
{
  "mcpServers": {
    "tools": { "command": "python", "args": ["-m", "mcp_tools_server"] }
  }
}
```

## Design notes

- **Tool failures are reported in-band** via `isError: true` in the result,
  matching the MCP spec — a buggy tool never takes down the JSON-RPC channel.
- **Notifications** (requests without an `id`, e.g. `notifications/initialized`)
  produce no response.
- Unknown methods return `-32601`; unknown tools return `-32602`.

## Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).

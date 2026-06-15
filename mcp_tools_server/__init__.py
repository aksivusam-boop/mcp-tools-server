"""mcp-tools-server: a dependency-free Model Context Protocol server (stdio)."""
from .server import MCPServer, ToolDef, PROTOCOL_VERSION

__all__ = ["MCPServer", "ToolDef", "PROTOCOL_VERSION"]
__version__ = "0.1.0"

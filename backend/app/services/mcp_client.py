import json
from pathlib import Path
import sys
from typing import Any, Protocol

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

BACKEND_DIR = Path(__file__).resolve().parents[2]


class MCPToolCaller(Protocol):
    """Interface for calling Market Brief MCP tools (enables stubbing in tests)."""

    async def list_tools(self) -> list[str]:
        ...

    async def call_tool(
        self, name: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        ...


class MarketBriefMCPClient:
    """FastAPI-side MCP client talking to app.mcp_server over stdio."""

    def _server_params(self) -> StdioServerParameters:
        return StdioServerParameters(
            command=sys.executable,
            args=["-m", "app.mcp_server"],
            cwd=str(BACKEND_DIR),
        )

    async def list_tools(self) -> list[str]:
        async with stdio_client(self._server_params()) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.list_tools()
                return [tool.name for tool in result.tools]

    async def call_tool(
        self, name: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        async with stdio_client(self._server_params()) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(name, arguments=arguments)
                if result.structured_content is not None:
                    return dict(result.structured_content)
                for block in result.content:
                    text = getattr(block, "text", None)
                    if text:
                        return dict(json.loads(text))
                return {}

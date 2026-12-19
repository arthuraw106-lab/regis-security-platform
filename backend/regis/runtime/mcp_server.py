"""MCP Server for Regis.

Exposes Regis skills and capabilities as MCP (Model Context Protocol) tools.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

from mcp.server import Server
from mcp.server.sse import SseServerTransport
from mcp.server.stdio import stdio_server
from mcp.types import (
    CallToolRequestParams,
    CallToolResult,
    ListToolsResult,
    PaginatedRequestParams,
    TextContent,
    Tool,
)

from regis.runtime.skills import skill_registry, register_first_party_skills, SkillExecutor
from regis.runtime.types import SkillManifest

logger = logging.getLogger(__name__)


@dataclass
class MCPSkillTool:
    """Wrapper for a skill as an MCP tool."""

    skill: SkillExecutor

    def to_mcp_tool(self) -> Tool:
        """Convert skill manifest to MCP tool."""
        manifest = self.skill.manifest
        return Tool(
            name=manifest.name,
            description=manifest.description,
            input_schema=manifest.parameters,
        )

    async def execute(self, arguments: dict[str, Any]) -> CallToolResult:
        """Execute the skill."""
        try:
            # Validate parameters
            valid, error = await self.skill.validate_params(arguments)
            if not valid:
                return CallToolResult(
                    content=[TextContent(type="text", text=f"Invalid parameters: {error}")],
                    is_error=True,
                )

            # Execute skill
            result = await self.skill.execute(arguments, {})

            # Check for error in result
            if isinstance(result, dict) and "error" in result:
                return CallToolResult(
                    content=[TextContent(type="text", text=result["error"])],
                    is_error=True,
                )

            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps(result, indent=2))],
                is_error=False,
            )
        except Exception as e:
            logger.exception("Skill execution failed")
            return CallToolResult(
                content=[TextContent(type="text", text=f"Execution error: {str(e)}")],
                is_error=True,
            )


class RegisMCPServer:
    """MCP Server for Regis skills."""

    def __init__(self, name: str = "regis", project_id: str | None = None):
        self.server = Server(name)
        self.project_id = project_id or os.environ.get("REGIS_PROJECT_ID", "default")
        self._skill_tools: dict[str, MCPSkillTool] = {}
        self._setup_handlers()

    def _setup_handlers(self) -> None:
        """Set up MCP request handlers."""

        async def handle_list_tools(params: PaginatedRequestParams) -> ListToolsResult:
            """List available tools (skills)."""
            register_first_party_skills()
            tools = []
            for skill_name in skill_registry.list():
                executor = skill_registry.get(skill_name)
                if executor:
                    mcp_tool = MCPSkillTool(executor)
                    self._skill_tools[skill_name] = mcp_tool
                    tools.append(mcp_tool.to_mcp_tool())
            return ListToolsResult(tools=tools)

        async def handle_call_tool(params: CallToolRequestParams) -> CallToolResult:
            """Call a tool (execute a skill)."""
            name = params.name
            arguments = params.arguments or {}

            mcp_tool = self._skill_tools.get(name)
            if not mcp_tool:
                # Try to get from registry
                executor = skill_registry.get(name)
                if executor:
                    mcp_tool = MCPSkillTool(executor)
                    self._skill_tools[name] = mcp_tool
                else:
                    return CallToolResult(
                        content=[TextContent(type="text", text=f"Tool not found: {name}")],
                        is_error=True,
                    )
            return await mcp_tool.execute(arguments)

        self.server.add_request_handler("tools/list", PaginatedRequestParams, handle_list_tools)
        self.server.add_request_handler("tools/call", CallToolRequestParams, handle_call_tool)

    async def run_stdio(self) -> None:
        """Run the MCP server over stdio."""
        async with stdio_server() as (read_stream, write_stream):
            await self.server.run(
                read_stream,
                write_stream,
                self.server.create_initialization_options(),
            )

    async def run_sse(self, host: str = "0.0.0.0", port: int = 8000) -> None:
        """Run the MCP server over SSE (for remote access)."""
        import uvicorn
        from starlette.applications import Starlette
        from starlette.routing import Route
        from starlette.requests import Request
        from starlette.responses import Response

        transport = SseServerTransport("/messages/")

        async def handle_sse(request: Request) -> Response:
            async with transport.connect_sse(
                request.scope, request.receive, request._send
            ) as (read_stream, write_stream):
                await self.server.run(
                    read_stream,
                    write_stream,
                    self.server.create_initialization_options(),
                )
            return Response()

        async def handle_post(request: Request) -> Response:
            return await transport.handle_post_message(request.scope, request.receive, request._send)

        app = Starlette(
            routes=[
                Route("/sse", handle_sse, methods=["GET"]),
                Route("/messages/", handle_post, methods=["POST"]),
            ]
        )
        config = uvicorn.Config(app, host=host, port=port, log_level="info")
        server = uvicorn.Server(config)
        await server.serve()


async def main() -> None:
    """Main entry point for MCP server."""
    import sys

    project_id = os.environ.get("REGIS_PROJECT_ID")
    server = RegisMCPServer(project_id=project_id)

    # Check for transport argument
    transport = "stdio"
    if len(sys.argv) > 1:
        transport = sys.argv[1]

    if transport == "stdio":
        await server.run_stdio()
    elif transport == "sse":
        port = int(os.environ.get("REGIS_MCP_PORT", "8000"))
        host = os.environ.get("REGIS_MCP_HOST", "0.0.0.0")
        await server.run_sse(host=host, port=port)
    else:
        print(f"Unknown transport: {transport}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
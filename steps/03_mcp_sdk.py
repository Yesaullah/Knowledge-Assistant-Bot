"""Step 3: discover and call the retrieval tools with the MCP SDK."""

import asyncio
import json
import os
import re
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent

from server.config import CONFIG

QUESTION = "My laptop battery is nearly dead. Where should I sit?"
SOURCE_HEADER = re.compile(r"^\[\d+\] source: (.+) \(distance: [^\n]+\)$", re.MULTILINE)

# The SDK spawns the same stdio server as Step 2.
SERVER = StdioServerParameters(
    command=sys.executable,
    args=["-m", "server.main"],
    env=dict(os.environ),
)


async def call_text(session: ClientSession, name: str, arguments: dict) -> str:
    """Call a tool that returns one text block and surface any tool error."""
    print(f"    {name}({json.dumps(arguments)})")
    result = await session.call_tool(name, arguments)
    if result.is_error or len(result.content) != 1 or not isinstance(result.content[0], TextContent):
        raise RuntimeError(f"{name} returned an unexpected tool result: {result.content}")
    return result.content[0].text


async def main() -> None:
    print("Step 3: Retrieval through the MCP SDK")

    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            # initialize() also sends the initialized notification.
            print("\n[1] session.initialize()")
            info = await session.initialize()
            print(f"    server: {info.server_info.name}, protocol: {info.protocol_version}")

            print("\n[2] session.list_tools()")
            tools = (await session.list_tools()).tools
            for tool in tools:
                print(f"    {tool.name}: {json.dumps(tool.input_schema)}")

            print("\n[3] session.call_tool()")
            text = await call_text(session, "search", {"query": QUESTION})
            headers = list(SOURCE_HEADER.finditer(text))
            for header in headers:
                print(f"    {header[0]}")

            # Pick the source of the answer-bearing excerpt from the response.
            faq = next(header for header in headers if header[1] == "faq.txt")
            excerpt = next(part for part in text[faq.end():].split("\n\n") if "six sockets" in part)
            print(f"    {faq[1]} excerpt: {excerpt}")

            explicit = await call_text(session, "search", {"query": QUESTION, "top_k": 1})
            print(f"    explicit top_k=1: {explicit.splitlines()[0]}")

            filenames = (await call_text(session, "list_documents", {})).splitlines()
            print(f"    {len(set(filenames))} unique filenames: {', '.join(filenames)}")

            document = await call_text(session, "get_document", {"name": faq[1]})
            original = (CONFIG["documents_path"] / faq[1]).read_bytes()
            if document.encode("utf-8") != original:
                raise RuntimeError(f"MCP returned different text than the source file {faq[1]}")
            print(f"    {faq[1]} matches the original ({len(document)} characters, {len(original)} bytes)")

    print("\nMCP session closed.")


if __name__ == "__main__":
    asyncio.run(main())

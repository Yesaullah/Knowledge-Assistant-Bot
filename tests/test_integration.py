"""
Integration tests

They test the whole flow:
  1. Connect to the MCP server (started as a separate process)
  2. Get the list of tools
  3. Stand in for the LLM and decide to call a tool
  4. Run the search on the MCP server
  5. Get the result back
"""

import os
import re
import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from client.main import mcp_tools_to_ollama_format
from server.config import CONFIG


class TestIntegration:
    """Integration test: MCP client -> MCP server -> ChromaDB"""

    @pytest.fixture
    def server_params(self):
        """Startup parameters for the MCP server"""
        return StdioServerParameters(
            command=sys.executable,
            args=["-m", "server.main"],
            env=dict(os.environ),
        )

    async def test_full_flow_with_tool_call(self, server_params):
        """
        Whole flow: a question about the cafe -> a tool call -> search results

        Steps:
          1. Connect to the MCP server
          2. Get the list of tools
          3. Stand in for the LLM (it returns a tool call)
          4. Search on the MCP server
          5. Check the result
        """
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                tools_result = await session.list_tools()
                mcp_tools = tools_result.tools
                assert "search" in [t.name for t in mcp_tools]

                # The definitions reach the LLM in this shape
                ollama_tools = mcp_tools_to_ollama_format(mcp_tools)
                assert ollama_tools[0]["function"]["name"] == "search"

                search_schema = next(tool.input_schema for tool in mcp_tools if tool.name == "search")
                assert search_schema["properties"]["query"]["type"] == "string"
                assert search_schema["properties"]["top_k"]["type"] == "integer"
                assert search_schema["properties"]["top_k"]["default"] == 3
                assert search_schema["required"] == ["query"]

                # Use the laptop question from the saved Module 1 baseline.
                arguments = {"query": "My laptop battery is nearly dead. Where should I sit?"}
                result = await session.call_tool("search", arguments)
                assert not result.is_error
                text = result.content[0].text
                source_header = re.compile(r"^\[\d+\] source: (\S+) \(distance:", re.MULTILINE)
                sources = source_header.findall(text)
                assert sources == ["hours_access.txt", "faq.txt", "staff_handbook.txt"]
                assert "six sockets along the window bench" in text

                explicit = await session.call_tool("search", {**arguments, "top_k": 1})
                assert not explicit.is_error
                assert source_header.findall(explicit.content[0].text) == sources[:1]

                listing = await session.call_tool("list_documents", {})
                assert not listing.is_error
                filenames = listing.content[0].text.splitlines()
                originals = sorted(path.name for path in CONFIG["documents_path"].glob("*.txt"))
                assert len(filenames) == len(set(filenames)) == 7
                assert filenames == originals

                filename = sources[1]
                document = await session.call_tool("get_document", {"name": filename})
                assert not document.is_error
                assert document.content[0].text.encode("utf-8") == (
                    CONFIG["documents_path"] / filename
                ).read_bytes()

    async def test_search_returns_relevant_results(self, server_params):
        """The search results are relevant to the question"""
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                result = await session.call_tool(
                    "search", {"query": "Do you have oat milk?", "top_k": 3}
                )

                text = result.content[0].text
                # The allergens and dietary restrictions document should be found
                assert "allergens.txt" in text

"""
Tests for the MCP client

Cover tool schema conversion, passage selection, and the no-tool fallback.
"""

import json
from unittest.mock import Mock

import pytest
from numpy import array
from ollama import ChatResponse

from client import main as client


class TestToolConversion:
    """Tests for converting MCP tools into the Ollama format"""

    def test_mcp_to_ollama_format(self):
        """An MCP tool is converted into the Ollama format"""
        # Simulate an MCP Tool object (like a named tuple)
        class MockMCPTool:
            name = "search"
            description = "Search ChromaDB"
            # In SDK v2 this was renamed from inputSchema to input_schema
            input_schema = {"type": "object", "properties": {"query": {"type": "string"}}}

        mcp_tools = [MockMCPTool()]
        ollama_tools = client.mcp_tools_to_ollama_format(mcp_tools)

        assert len(ollama_tools) == 1
        assert ollama_tools[0]["type"] == "function"
        assert ollama_tools[0]["function"]["name"] == "search"
        assert ollama_tools[0]["function"]["description"] == "Search ChromaDB"


@pytest.mark.parametrize("prefix", ["", "Section: 3 [orders.txt] "])
def test_selected_passage_keeps_its_source_and_qualification(monkeypatch, prefix):
    """Display the full original section with its MCP filename."""
    section = "ORDERS\n\nOrders are accepted before noon.\n\nLarger orders require notice."
    context = (
        "[1] source: overview.txt (distance: 0.12)\nOrdering is available.\n\n"
        f"[2] source: orders.txt (distance: 0.20)\nOverview\n\n{section}\n"
    )
    chat = Mock(return_value=ChatResponse(message={
        "role": "assistant",
        "content": json.dumps({"passage": "3", "quote": prefix + "Larger orders require notice."}),
    }))
    monkeypatch.setattr(client, "chat", chat)

    assert client.generate_answer(context, "Can I place a large order?") == f"From orders.txt:\n{section}"
    chat.assert_called_once()


def test_no_supporting_passage_yields_uncertainty(monkeypatch):
    chat = Mock(return_value=ChatResponse(message={"role": "assistant", "content": '{"passage": "none"}'}))
    monkeypatch.setattr(client, "chat", chat)

    assert (
        client.generate_answer("Orders are accepted before noon.", "Can I reserve a table?", "orders.txt")
        == "The available café documents don't say."
    )


def test_lookup_query_expands_device_power_without_confusing_charges():
    assert "power outlets and sockets" in client.lookup_query(
        "Can I recharge my phone here?", "seating options"
    )
    assert client.lookup_query("Do you charge for oat milk?", "oat milk surcharge") == (
        "oat milk surcharge"
    )


def test_search_results_are_ranked_using_the_tool_query(monkeypatch):
    context = (
        "[1] source: other.txt (distance: 0.10)\nOTHER\n\nNo reservations are accepted.\n\n"
        "[2] source: orders.txt (distance: 0.13)\nORDERS\n\nOrders close at noon.\n"
    )

    def embed(texts):
        assert texts[0] == "query: order cutoff"
        return array([[1.0, 0.0], [0.0, 1.0], [1.0, 0.0]])

    monkeypatch.setattr(client, "embedding_function", lambda: embed)
    chat = Mock(return_value=ChatResponse(message={
        "role": "assistant", "content": '{"passage":"1", "quote":"Orders close at noon."}',
    }))
    monkeypatch.setattr(client, "chat", chat)

    assert client.generate_answer(context, "When can I still order?", search_query="order cutoff") == (
        "From orders.txt:\nORDERS\n\nOrders close at noon."
    )
    assert "Section: 1 [orders.txt]" in chat.call_args.kwargs["messages"][-1]["content"]


@pytest.mark.parametrize("quote", ["Orders close at noon.", "# RESERVATIONS"])
def test_quote_must_come_from_the_selected_section_body(monkeypatch, quote):
    context = (
        "ORDERS\n\nOrders close at noon.\n\n"
        "RESERVATIONS\n\nTables can be reserved."
    )
    monkeypatch.setattr(client, "chat", Mock(return_value=ChatResponse(message={
        "role": "assistant", "content": json.dumps({"passage": "2", "quote": quote}),
    })))

    assert client.generate_answer(context, "When do orders close?", "faq.txt") == (
        "The available café documents don't say."
    )


async def test_direct_model_answer_is_not_presented_as_verified(monkeypatch, capsys):
    """A model reply with no tool request bypasses synthesis and shows the fallback."""
    unsupported = "The café accepts foreign currency."
    chat = Mock(return_value=ChatResponse(message={"role": "assistant", "content": unsupported}))
    questions = iter(["What forms of payment are accepted?", "quit"])
    monkeypatch.setattr(client, "chat", chat)
    monkeypatch.setattr(client, "DEBUG", False)
    monkeypatch.setattr("builtins.input", lambda _: next(questions))

    await client.run_client()

    output = capsys.readouterr().out
    assert "I couldn't verify an answer from the café documents." in output
    assert unsupported not in output
    assert [call.kwargs["think"] for call in chat.call_args_list] == [False, True]

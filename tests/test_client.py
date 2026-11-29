"""
Tests for the MCP client

Cover tool schema conversion, passage selection, and the no-tool fallback.
"""

from unittest.mock import Mock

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


def test_selected_passage_keeps_its_source_and_qualification(monkeypatch):
    """Display the full original section with its MCP filename."""
    section = "ORDERS\n\nOrders are accepted before noon.\n\nLarger orders require notice."
    context = (
        "[1] source: overview.txt (distance: 0.12)\nOrdering is available.\n\n"
        f"[2] source: orders.txt (distance: 0.20)\nOverview\n\n{section}\n"
    )
    chat = Mock(return_value=ChatResponse(message={
        "role": "assistant", "content": '{"passage": "orders.txt / ORDERS (3)"}',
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


def test_valid_model_selection_takes_precedence_over_lexical_match(monkeypatch):
    question = "What is the weekend booking limit?"
    selected = "RESERVATIONS\n\nOn Saturdays and Sundays we seat up to six guests per party."
    lexical = "BOOKINGS\n\nAsk at the counter about the weekend booking limit."
    selected_label = "reservations.txt / RESERVATIONS (1)"
    lexical_label = "bookings.txt / BOOKINGS (2)"
    context = (
        f"[1] source: reservations.txt (distance: 0.10)\n{selected}\n\n"
        f"[2] source: bookings.txt (distance: 0.13)\n{lexical}\n"
    )
    choices = {selected_label: ("reservations.txt", selected), lexical_label: ("bookings.txt", lexical)}
    assert client.matching_excerpt(question, choices) == lexical_label

    matcher = Mock(wraps=client.matching_excerpt)
    monkeypatch.setattr(client, "matching_excerpt", matcher)
    monkeypatch.setattr(client, "chat", Mock(return_value=ChatResponse(message={
        "role": "assistant", "content": '{"passage": "reservations.txt / RESERVATIONS (1)"}',
    })))

    assert client.generate_answer(context, question) == f"From reservations.txt:\n{selected}"
    matcher.assert_not_called()


def test_unique_matching_excerpt_is_used_when_model_abstains(monkeypatch):
    section = "BOOKINGS\n\nThe weekend booking limit is six guests."
    context = f"[1] source: bookings.txt (distance: 0.13)\nOverview\n\n{section}\n"
    chat = Mock(return_value=ChatResponse(message={"role": "assistant", "content": '{"passage": "none"}'}))
    monkeypatch.setattr(client, "chat", chat)

    assert (
        client.generate_answer(context, "What is the weekend booking limit?")
        == f"From bookings.txt:\n{section}"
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
    chat.assert_called_once()

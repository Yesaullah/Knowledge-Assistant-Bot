"""
The MCP client

Connects to the MCP server, asks Ollama which tool to call, runs it, and has
Ollama select the evidence for the answer.

Usage:
  uv run python -m client.main
"""

import asyncio
import json
import os
import re
import subprocess
import sys
from math import sqrt

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent
from ollama import ChatResponse, chat

from server.config import CONFIG
from server.retrieval import E5_DOCUMENT_PREFIX, E5_QUERY_PREFIX, embedding_function

# Debug mode. Prints the application-level trace and shows server stderr.
DEBUG = os.environ.get("RAG_DEBUG", "").lower() in ("1", "true", "yes")
TOOL_INSTRUCTIONS = (
    "Use a tool to look up the facts needed to answer every question about The Wandering Kettle. "
    "For search, write a concise, standalone query that names the specific fact or amenity needed. "
    "Resolve practical implications into the evidence needed. For example, for "
    "'I have a stroller. How do I get in?' search for 'step-free entrance and stroller access'. "
    "Keep the original item, qualifiers, and constraints. Omit top_k unless the user requests it."
)
ANSWER_INSTRUCTIONS = (
    "Select the section that directly answers the original question. Prefer a stated fact that "
    "makes the requested recommendation possible over a policy that merely mentions the same topic. "
    "Return its exact passage ID and copy the answer-bearing sentence or line into quote. "
    "A heading, a shared term, or an indirect association is insufficient. For yes-or-no questions, "
    "require explicit evidence about the specific item or policy. If none of the sections answers "
    "the question, return passage 'none' and an empty quote."
)
SECTION_LIMIT = 8
SEARCH_HEADER = re.compile(r"^\[\d+\] source: (.+) \(distance: [^\n]+\)\n", re.MULTILINE)
# Keep prose under the same uppercase heading together, as in the indexer.
SECTION_BOUNDARY = re.compile(r"\n\n(?=[A-Z][A-Z0-9 &'?/,-]*\n\n)")
WORD = re.compile(r"[^\W_]+")
QUESTION_WORDS = frozenset(
    "a am an and are as at be can could did do does for from had has have how i in is it me "
    "much my of on or our shall should so that the their there these they this to was we were "
    "what when where which who why will with would you your".split()
)


def trace(event: str, data: object) -> None:
    """Print the actual input or result at a client boundary."""
    if DEBUG:
        print(f"[Trace] {event}")
        print(json.dumps(data, ensure_ascii=False))


# =============================================================================
# The LLM
# =============================================================================

def lookup_query(question: str, model_query: str) -> str:
    """Add venue vocabulary for implied device-charging needs."""
    text = f"{question} {model_query}".casefold()
    device = re.search(r"\b(laptop|notebook|phone|tablet|device)s?\b", text)
    power = re.search(r"\b(batter(?:y|ies)|charg(?:e|es|ing)|recharg(?:e|es|ing)|plug)\b", text)
    if device and power:
        return f"{model_query} power outlets and sockets for charging devices"
    return model_query


def call_llm(message: str, tools: list[dict]) -> ChatResponse:
    """Ask Ollama which tool to call, if any."""
    messages = [
        {"role": "system", "content": TOOL_INSTRUCTIONS},
        {"role": "user", "content": message},
    ]
    options = {"temperature": 0, "seed": 42}
    response = chat(
        model=CONFIG["ollama_model"], messages=messages, tools=tools, think=False, options=options,
    )
    if response.message.tool_calls:
        return response

    trace("No tool chosen on first decision", {"retry_with_thinking": True})
    return chat(
        model=CONFIG["ollama_model"], messages=messages, tools=tools, think=True, options=options,
    )


def source_passages(context: str, source: str | None) -> list[tuple[str, str]]:
    """Keep each original passage paired with its MCP source label."""
    if source is not None:
        documents = [(source, context)]
    else:
        headers = list(SEARCH_HEADER.finditer(context))
        ends = [header.start() for header in headers[1:]] + [len(context)]
        documents = [(header[1], context[header.end():end]) for header, end in zip(headers, ends)]
    return [
        (filename, section.strip())
        for filename, text in documents
        for section in SECTION_BOUNDARY.split(text)
        if section.strip()
    ]


def rank_sections(query: str, passages: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Rank sections from the existing MCP response by cosine similarity."""
    query_vector, *section_vectors = embedding_function()([
        E5_QUERY_PREFIX + query,
        *(E5_DOCUMENT_PREFIX + text for _, text in passages),
    ])
    scores = [
        float(query_vector @ vector) / (sqrt(float(vector @ vector)) or 1.0)
        for vector in section_vectors
    ]
    ranked = sorted(zip(scores, passages, strict=True), key=lambda item: item[0], reverse=True)
    return [passage for _, passage in ranked[:SECTION_LIMIT]]


def generate_answer(
    context: str, question: str, source: str | None = None, *, search_query: str | None = None
) -> str:
    """Select and display an original section with its supporting quote checked."""
    passages = source_passages(context, source)
    unavailable = "The available café documents don't say."
    if not passages:
        return unavailable
    if search_query:
        search_query = lookup_query(question, search_query)
        passages = rank_sections(search_query, passages)

    choices = {str(index): passage for index, passage in enumerate(passages, start=1)}
    trace("Candidate sections", {
        label: [filename, text.splitlines()[0]] for label, (filename, text) in choices.items()
    })
    reference = "\n\n".join(
        f"Section: {label} [{filename}]\n{text}" for label, (filename, text) in choices.items()
    )
    lookup = f"\n\n[Evidence sought by the search]\n{search_query}" if search_query else ""
    response = chat(
        model=CONFIG["ollama_model"],
        messages=[
            {"role": "system", "content": ANSWER_INSTRUCTIONS},
            {"role": "user", "content": f"[Reference]\n{reference}\n\n[Question]\n{question}{lookup}"},
        ],
        format={
            "type": "object",
            "properties": {
                "passage": {"type": "string", "enum": ["none", *choices]},
                "quote": {"type": "string"},
            },
            "required": ["passage", "quote"],
        },
        options={"temperature": 0, "seed": 42},
        think=False,
    )
    content = response.message.content or ""
    trace("Ollama passage selection", content)
    try:
        selection = json.loads(content)
    except json.JSONDecodeError:
        return unavailable
    if not isinstance(selection, dict):
        return unavailable
    label, quote = selection.get("passage"), selection.get("quote")
    if not isinstance(label, str) or label not in choices or not isinstance(quote, str):
        return unavailable

    filename, text = choices[label]
    normalized_quote = " ".join(quote.split()).strip('"“”').strip()
    # Some model replies copy the displayed ID and filename along with the quote.
    normalized_quote = normalized_quote.removeprefix(f"Section: {label} [{filename}]").lstrip()
    heading = text.splitlines()[0]
    if (
        not normalized_quote
        or normalized_quote.lstrip("#").strip() == heading
        or normalized_quote not in " ".join(text.split())
    ):
        return unavailable
    return f"From {filename}:\n{text}"


# =============================================================================
# Converting MCP tool definitions into Ollama's format
# =============================================================================

def mcp_tools_to_ollama_format(mcp_tools: list) -> list[dict]:
    """
    Convert the tools reported by the MCP server into Ollama's format.

    From MCP:
        Tool(name="search", description="...", input_schema={...})

    To Ollama:
        {"type": "function", "function": {"name": "search", "description": "...", "parameters": {...}}}

    Note that SDK v2 renamed the Python attribute to input_schema, while the
    JSON on the wire still says inputSchema, as the specification requires.
    """
    ollama_tools = []
    for tool in mcp_tools:
        ollama_tools.append({
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.input_schema,
            }
        })
    return ollama_tools


# =============================================================================
# Main
# =============================================================================

async def run_client():
    """Connect, list the tools, then loop on questions."""

    # Use the same environment and SDK as the client.
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "server.main"],
        env=dict(os.environ),
    )

    print("=== MCP RAG client ===")
    print(f"LLM: {CONFIG['ollama_model']}")
    print("Type 'quit' to leave.")
    print()

    server_logs = sys.stderr if DEBUG else subprocess.DEVNULL
    async with stdio_client(server_params, errlog=server_logs) as (read, write):
        async with ClientSession(read, write) as session:
            init_result = await session.initialize()
            trace("MCP session initialized", {
                "server": init_result.server_info.name,
                "protocol": init_result.protocol_version,
            })
            print("[1] Connected to the MCP server")

            # Ask what tools it has (tools/list)
            tools_result = await session.list_tools()
            mcp_tools = tools_result.tools
            print(f"[2] Tools reported by the server: {[t.name for t in mcp_tools]}")

            # Convert them into the shape the LLM expects
            ollama_tools = mcp_tools_to_ollama_format(mcp_tools)
            trace("Discovered tool schemas passed to the Ollama SDK", ollama_tools)
            print("[3] Converted the tool definitions for the LLM")
            print()
            print("From here on, every question is sent to the LLM along with the tools.")
            print()

            # The conversation loop
            while True:
                # Read a question
                try:
                    user_input = input("Question: ").strip()
                except EOFError:
                    break

                if not user_input:
                    continue
                if user_input.lower() == "quit":
                    print("Bye.")
                    break

                # Send the question and the tools to the LLM
                trace("User question", user_input)
                print("  -> sending the question and the tools to the LLM...")
                message = call_llm(user_input, tools=ollama_tools).message

                # The LLM decides: call a tool, or answer directly
                tool_calls = message.tool_calls or []
                trace("Ollama decision", {
                    "content": message.content,
                    "tool_calls": [call.model_dump(exclude_none=True) for call in tool_calls],
                })

                if tool_calls:
                    # It asked for the tool, so search through the server
                    tool_call = tool_calls[0]
                    func_name = tool_call.function.name
                    func_args = tool_call.function.arguments

                    print(f"  -> tool call: {func_name}({func_args})")

                    # Call the tool on the MCP server
                    trace("Application invokes MCP tools/call", {"name": func_name, "arguments": func_args})
                    result = await session.call_tool(func_name, func_args)

                    trace("MCP tools/call result", {
                        "is_error": result.is_error,
                        "content": [block.model_dump(exclude_none=True) for block in result.content],
                    })
                    if (
                        result.is_error
                        or len(result.content) != 1
                        or not isinstance(result.content[0], TextContent)
                    ):
                        print("  -> the MCP tool did not return a usable text result\n")
                        continue

                    # The second Ollama call receives the returned text and the original question.
                    print("  -> asking the LLM to select a supporting section...")
                    source = {"get_document": func_args.get("name"), "list_documents": "list_documents"}
                    answer = generate_answer(
                        result.content[0].text, user_input, source.get(func_name),
                        search_query=func_args.get("query") if func_name == "search" else None,
                    )
                else:
                    print("  -> the LLM did not request a tool")
                    answer = "I couldn't verify an answer from the café documents."

                print("\n[Answer]")
                print(answer)
                print()


def main() -> None:
    """Entry point for the rag-client command."""
    asyncio.run(run_client())


if __name__ == "__main__":
    main()

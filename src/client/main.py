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

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent
from ollama import ChatResponse, chat

from server.config import CONFIG

# Debug mode. Prints the application-level trace and shows server stderr.
DEBUG = os.environ.get("RAG_DEBUG", "").lower() in ("1", "true", "yes")
TOOL_INSTRUCTIONS = (
    "The user is asking about The Wandering Kettle café. Use an available tool to look up "
    "the relevant evidence before answering. For search, use the full user question as the "
    "query and omit top_k unless the user requests a specific number of results."
)
ANSWER_INSTRUCTIONS = (
    "First check whether a passage answers the exact question. For a yes-or-no question, "
    "the passage must establish yes or no about the specific thing asked. A related topic "
    "or a list that omits the thing asked about is insufficient. An explicit limit or refusal "
    "does answer a question about that limit. Return 'none' if the answer is missing. "
    "Otherwise select the exact label of the passage that supports the answer with its qualifications."
)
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

def call_llm(message: str, tools: list[dict]) -> ChatResponse:
    """Ask Ollama which tool to call, if any."""
    # Thinking is left on here. qwen3:1.7b picks the tool far more reliably
    # when it is allowed to reason first.
    return chat(
        model=CONFIG["ollama_model"],
        messages=[
            {"role": "system", "content": TOOL_INSTRUCTIONS},
            {"role": "user", "content": message},
        ],
        tools=tools,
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


def matching_excerpt(question: str, choices: dict[str, tuple[str, str]]) -> str | None:
    """Find an unambiguous excerpt with a shared phrase and enough shared terms."""
    words = WORD.findall(question.casefold())
    terms = set(words) - QUESTION_WORDS
    phrases = {(a, b) for a, b in zip(words, words[1:]) if a in terms and b in terms}
    if not phrases:
        return None

    matches = []
    for label, (_, text) in choices.items():
        passage_words = WORD.findall(text.casefold())
        if len(terms.intersection(passage_words)) < min(3, len(terms)):
            continue
        if phrases.intersection(zip(passage_words, passage_words[1:])):
            matches.append(label)
    return matches[0] if len(matches) == 1 else None


def generate_answer(context: str, question: str, source: str | None = None) -> str:
    """Select grounded evidence in one chat, then display it as retrieved."""
    passages = source_passages(context, source)
    unavailable = "The available café documents don't say."
    if not passages:
        return unavailable

    choices = {
        f"{filename} / {text.splitlines()[0]} ({index})": (filename, text)
        for index, (filename, text) in enumerate(passages, start=1)
    }
    reference = "\n\n".join(f"Section: {label}\n{text}" for label, (_, text) in choices.items())
    response = chat(
        model=CONFIG["ollama_model"],
        messages=[
            {"role": "system", "content": ANSWER_INSTRUCTIONS},
            {"role": "user", "content": f"[Reference]\n{reference}\n\n[Question]\n{question}"},
        ],
        format={
            "type": "object",
            "properties": {"passage": {"type": "string", "enum": ["none", *choices]}},
            "required": ["passage"],
        },
        think=True,
    )
    content = response.message.content or ""
    trace("Ollama passage selection", content)
    try:
        selection = json.loads(content)
    except json.JSONDecodeError:
        selection = None
    label = selection.get("passage") if isinstance(selection, dict) else None
    if not isinstance(label, str) or label not in choices:
        label = matching_excerpt(question, choices)
        if label is None:
            return unavailable
        trace("Source excerpt fallback", label)

    filename, text = choices[label]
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
                    answer = generate_answer(result.content[0].text, user_input, source.get(func_name))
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

"""
The MCP server

Offers three tools over ChromaDB, spoken over stdio as JSON-RPC 2.0.

Debug mode:
  Start with RAG_DEBUG=1 to print what the server is doing to stderr.
"""

import os
import sys
from functools import cache

# Silence the sentence-transformers progress bars.
os.environ["TQDM_DISABLE"] = "1"

# From MCP SDK v2. FastMCP of v1 is gone, replaced by MCPServer.
from mcp.server.mcpserver import MCPServer

from server.config import CONFIG, SEARCH_COLLECTION, TOP_K, WHOLE_FILE_COLLECTION
from server.retrieval import E5_DOCUMENT_PREFIX, E5_QUERY_PREFIX, open_collection, ranked_passages

DEBUG = os.environ.get("RAG_DEBUG", "").lower() in ("1", "true", "yes")


def debug_log(message: str) -> None:
    """Log to stderr. stdout belongs to the JSON-RPC traffic and must stay clean."""
    if DEBUG:
        print(f"[DEBUG] {message}", file=sys.stderr)


mcp = MCPServer("rag-search-server")


@cache
def get_collection(name: str):
    """Open each persisted collection on first use."""
    collection = open_collection(name)
    debug_log(f"opened collection {collection.name!r} at {CONFIG['chroma_path']}")
    return collection


@mcp.tool()
def search(query: str, top_k: int = TOP_K) -> str:
    """
    Search the documents of a cafe called The Wandering Kettle.

    Use this to answer questions about the menu, prices, opening hours,
    location, wifi and power sockets, allergies and dietary options, the
    staff handbook, and the history of the shop.

    Args:
        query: What to search for, e.g. "opening hours" or "can I bring a dog"
        top_k: Maximum number of matches to return. Omit to use the schema default.

    Returns:
        The matching passages, with the source file name and distance score.
    """
    # This docstring becomes the tool definition that travels over MCP, so it
    # is written for the model that will read it.
    debug_log(f"search() called with query={query!r}, top_k={top_k}")

    collection = get_collection(SEARCH_COLLECTION)
    debug_log(
        f"ChromaDB query: collection={collection.name!r}, "
        f"query_texts={[E5_QUERY_PREFIX + query]!r}, n_results={top_k}"
    )
    hits = ranked_passages(collection, query, top_k)
    debug_log(f"ranked sources: {[(hit['source'], round(hit['distance'], 4)) for hit in hits]}")

    if not hits:
        return "No matching passages were found."

    # Retain the ranked source labels and return the original text.
    return "\n".join(
        f"[{hit['rank']}] source: {hit['source']} (distance: {hit['distance']:.2f})\n"
        f"{hit['text']}\n"
        for hit in hits
    )


@mcp.tool()
def list_documents() -> str:
    """
    List the names of the document files that can be searched.

    Use this when the question is about what information is available,
    not about the contents of the cafe documents.

    Returns:
        The file names, one per line.
    """
    debug_log("list_documents() called")

    collection = get_collection(WHOLE_FILE_COLLECTION)
    return "\n".join(sorted(collection.get(include=[])["ids"]))


@mcp.tool()
def get_document(name: str) -> str:
    """
    Return one document file in full, by its exact file name.

    Use this when the file name is already known, for example from
    search or list_documents. To find something by meaning, use search instead.

    Args:
        name: The file name, e.g. "faq.txt"

    Returns:
        The whole text of that file.
    """
    debug_log(f"get_document() called with name='{name}'")

    collection = get_collection(WHOLE_FILE_COLLECTION)
    result = collection.get(ids=[name], include=["documents"])

    # The model picks the name, so a wrong one is an ordinary case here.
    if not result["documents"]:
        return f"There is no document named {name}."

    # Strip the prefix the indexer added for the embedding model.
    return result["documents"][0].removeprefix(E5_DOCUMENT_PREFIX)


if __name__ == "__main__":
    debug_log("MCP server starting")
    debug_log(f"ChromaDB path: {CONFIG['chroma_path']}")

    # Start speaking JSON-RPC over stdio.
    mcp.run()

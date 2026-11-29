# Module 2 MCP evidence

The `work` branch was fast-forwarded to the pushed Module 1 commit `7f6b3da`. The local index was missing, so the README build recreated `documents` (7 records) and `document_sections` (35 records) with the checksum-verified FP16 weights derived from multilingual E5 revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`. A fresh process reopened `documents`, enumerated all seven original filenames, and confirmed cosine distance in the stored configuration. [Handoff and persistence output](handoff.txt)

## Step 2 protocol exchange

The raw client in `steps/02_mcp_raw.py` launched `python -m server.main` and exited successfully. Each line in the capture is one JSON-RPC message in wire order. The final two lines are the sanitized search pair from that run. The response retains the rank-2 source and its outlet paragraph verbatim. The other hits, the rest of the FAQ text, and the duplicate structured result were omitted. [Actual wire messages](raw-jsonrpc.jsonl) · [Server stderr from the same exchange](raw-server.txt)

1. `initialize` (ID 1) identifies the client, proposes protocol version `2025-06-18`, and advertises its capabilities. The reply identifies `rag-search-server`, selects `2025-06-18`, and advertises a tools capability with `listChanged: false`. The client learns it can discover tools and that the server does not advertise tool-list change notifications.
2. `notifications/initialized` signals that the client is ready. It carries no ID and gets no response.
3. `tools/list` (ID 2) returns the tool names, descriptions, and `inputSchema` entries. For `search`, `query` is a required string and `top_k` is an optional integer with a default of 3. `list_documents` takes an empty argument object and `get_document` requires the string `name`.
4. `tools/call` (ID 3) sends the name `search` and the question in `params.arguments`. The client matches the response to the original request by ID 3 and reads the returned text block from `result.content`.

## Step 3 and the laptop round trip

The SDK client in `steps/03_mcp_sdk.py` spawns `src/server/main.py` over stdio and handles serialization, request IDs, response matching, and the initialized notification. In this run it negotiated protocol `2025-11-25`. The two clients proposed different protocol versions and both discovered the same tools and schemas. [SDK output and server stderr](sdk.txt)

1. The client sent `{"query": "My laptop battery is nearly dead. Where should I sit?"}`. The server dispatched the call to `search` and applied `top_k=3` from the shared configuration.
2. The handler opened the existing `documents` collection and passed the question into `ranked_passages` in `src/server/retrieval.py`. That helper called Chroma with `query_texts=["query: My laptop battery is nearly dead. Where should I sit?"]` and `n_results=3`. Chroma invoked the multilingual E5 embedding function to turn the prefixed question into a vector and ranked it against the stored passage vectors by cosine distance.
3. The server formatted the hits with their source filenames and distances and sent them to the client. The ranks matched Module 1. `hours_access.txt` was first (0.1881), `faq.txt` second (0.1993), and `staff_handbook.txt` third (0.2023). The FAQ text says there are six sockets along the window bench and two more by the shelf of secondhand books. [Module 1 baseline](../module-1/evaluation.txt)
4. An explicit `top_k=1` returned only the first hit. `list_documents` returned seven distinct filenames. The client copied `faq.txt` from the search response into `get_document` and compared the returned 1,642 bytes to the original café file. They matched exactly. [SDK output](sdk.txt)

MCP gives both clients a standard way to discover tool contracts, send arguments, and receive results. The server's retrieval code applies the E5 input format. The embedding model produces vectors and ChromaDB calculates the ranking.

## Tests

The 10 MCP server and integration tests passed. The full suite produced 15 passes and three failures in the starter's default-Chroma tests. Those tests hit a read-only MiniLM cache in the standard run. With a writable temporary cache, each retry hit the same HTTP 403 download problem recorded in Module 1. The MCP tests and both examples used the working E5 model. [Test output](tests.txt) · [Module 1 test output](../module-1/tests.txt)

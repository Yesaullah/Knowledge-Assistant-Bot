# Completion plan for The Wandering Kettle knowledge assistant

Deliver an individually implemented, runnable Python assistant, a four-page PDF report, and a narrated screen recording. Use the starter walkthrough in order. Build and capture evidence in the same runs so the code, report, and video describe the same behavior. The suggested schedule is one week. [Assignment brief](assignment-03.pdf) · [Starter repository](https://github.com/t-ishii66/mcp-rag-from-scratch) · [Walkthrough](https://t-ishii66.github.io/mcp-rag-from-scratch/)

## Day 1 — Establish a reproducible baseline

- Record the upstream commit, attribution, any published license terms, and model tags. Bring the relevant examples, seven original café documents, and required runtime files into this project. Keep the corpus fixed throughout the comparison. Document which code came from the starter and which changes implement the assignment.
- Use the starter's Docker Compose, Python, uv lockfile, ChromaDB, multilingual E5 embedding model, official MCP SDK, and local Ollama service. Use a terminal interface so each operation is visible during the demonstration. Keep model weights, caches, and generated indexes outside version control.
- Follow setup through the starter tests, run Step 1, and build the persistent index before starting MCP. Pull the walkthrough's tool-capable Ollama model early and smoke-test inference. If the machine cannot run it reliably, select a smaller tool-capable Ollama model, record its exact tag, and rerun all LLM evaluations on that model.
- Start the README with the tested prerequisites and commands for installation, indexing, running each part, and running tests. Record actual output throughout the week in small text logs labeled by part, configuration, and question.

## Day 2 — Part A, retrieval and its evaluation (items 1–5, 20 marks)

Run the starter vector database example. Trace one text file from loading through passage embedding to its stored ChromaDB record. Trace a question through query embedding and similarity ranking. Explain how the model represents meaning, how Chroma stores and searches those vectors, and how top K limits the number of ranked results returned.

Compare the starter's whole-file indexing with indexing each headed section as a passage. Preserve source filename and heading with each passage and give it a stable ID. Build separate collections so either run can be reproduced. Keep the embedding model, corpus, ranking settings, queries, and K identical. Use K = 3 for the comparison. The aim is to find the answer with less irrelevant text while retaining qualifications such as shared-kitchen warnings.

Use the following five questions in both Parts A and C. First verify the expected passages against the originals. These are evaluation targets, not observed results.

| Question | Expected source and evidence |
|---|---|
| My laptop battery is nearly dead. Where should I sit? | FAQ, power outlets along the window bench and beside the bookshelf |
| How much is a flat white? | Drinks menu, $4.00 |
| When does the café close on Sunday? | Hours and directions, 17:00 |
| How long does a made-to-order sandwich take? | Food menu, about eight minutes |
| I have a severe nut allergy. Can the café guarantee the pastries are safe? | Allergen notes, shared pastry surface and possible traces |

For every question, save the ranked sources and returned text for both indexes. Annotate whether the results contain enough evidence to answer. Summarize how often the answer appears in the first result and in the first three, along with the amount of text returned. Show one side-by-side example and explain any regressions. For the laptop question, compare semantic retrieval with an actual literal search for “battery” and show both outputs. Use the comparison to select and document the retrieval configuration for Parts B–D.

Step 1 builds an in-memory collection. Use the persistent indexer in `src/server/indexer.py` for the two comparison collections, preserving E5’s passage and query prefixes. Wire the chosen collection into MCP search and verify its source labels against a known query. The starter uses filenames as record IDs for both listing and full-document lookup. Keep the whole-file collection for those two tools when search uses section IDs. Verify that listing returns seven unique filenames and that a filename taken from a search result retrieves the complete original document.

## Day 3 — Part B, expose retrieval through MCP (items 6–11, 20 marks)

Run Step 2 and follow the raw JSON-RPC exchange over standard input/output. Capture the initialize request and response, the initialized notification, tool discovery with `tools/list`, and invocation with `tools/call`. Explain what the client learns from the server's capabilities and tool schemas.

Run Step 3 using the SDK client and the starter MCP server. Identify both entry points and demonstrate discovery of `search`, `list_documents`, and `get_document`. Trace a real search from the client's arguments through the server handler and ChromaDB to the text returned to the client. Save a short sanitized request/response pair with matching ID, tool name, arguments, source, and result excerpt. Keep protocol traffic on stdout and diagnostic logs on stderr. Explain which work the SDK handles and where the search itself executes.

## Day 4 — Part C, grounded LLM answers (items 12–15, 15 marks)

Run the Step 4 LLM-enabled RAG example once with its built-in question. Use the starter’s interactive one-shot client in `src/client/main.py` for the five topic questions and the missing-information test so the recording can show each input without editing the script. For one question capture the user input, available tools, model's selected call and arguments, application invocation through MCP, returned passage, and final answer. For all five record the actual answer, supporting source, and whether the answer preserves the relevant facts and qualifications.

Add a sixth question, “Does the café sell gift cards?” Verify its absence across the corpus before testing. Record the exact response and judge whether it acknowledges the missing information. If it invents a policy, retain that run, instruct the model to answer only from supplied passages and explicitly identify unsupported details, then repeat the test and report the outcome. A nearby search result alone cannot establish a café policy.

## Days 5–6 — Part D, iterative ReAct agent (items 16–20, 35 marks)

Extend the existing Python client with an explicit loop and reuse its SDK session, tool schemas, and LLM integration. Keep the one-shot entry point available for the comparison. Use one tool action per iteration so the trace shows how each observation informs the next decision.

1. Initialize history with grounding instructions and the user's question. Ask the model to choose an available tool and arguments or issue its final answer.
2. Validate the selected name against discovered tools and arguments against the advertised schema. The application executes valid calls via MCP. Append the model's call and the resulting observation to history, including recoverable errors, before asking the model again.
3. Allow up to eight iterations as an initial implementation choice. Count invalid actions and failed calls toward the limit. On exhaustion, return a clear incomplete status. On an ordinary final decision, report supported facts with source names and explicitly identify unresolved details.
4. Test malformed arguments, unknown tools, server-reported errors, repeated calls reaching the cap, and successful early stopping. Use controlled test inputs for error paths and a live model for the graded challenge. Record a limitation observed during testing and a specific mitigation, such as detecting repeated identical calls when they add no evidence.

Use the challenge verbatim:

> I’m planning to visit the café with my cat. Can I sit outside, what food options are available, and are there any allergy considerations I should know about?

Evaluate the answer against the FAQ, food menu, and allergen notes. The FAQ confirms a terrace and discusses dogs and assistance animals. An ordinary pet cat's admission is unconfirmed. Check that food examples appear on the menu and that the answer conveys the shared preparation area and trace risk.

Capture **at least three actual agent iterations** for this request. For each tool action show the iteration, selected tool, arguments, returned evidence, and next decision. Aim to capture three evidence-gathering calls followed by the final decision so the count is unambiguous. For example, a search result can identify a filename for a subsequent full-document lookup. Use the actual model-selected sequence in both deliverables, and explain which evidence each later call adds. Show the eventual stop and final answer. If the model answers prematurely, inspect the trace, refine the general instruction to check each subquestion for evidence, and repeat. Keep tool selection model-driven. Also demonstrate a simple price question where the agent can retrieve a single fact and stop. Use the two runs to explain decision (model chooses), action (application calls), and observation (tool result enters history), and how the starter's one-shot workflow differs.

## Day 7 — Package and verify the submission (explanation and evidence, 10 marks)

| Report page | Material to include | Screen recording |
|---|---|---|
| 1 | Architecture, ingestion and retrieval concepts, five-question baseline/improved comparison, semantic example, terminal excerpt | Run retrieval, show all five results and relevance judgments, demonstrate the improvement |
| 2 | Raw handshake, SDK client/server, exposed tools, sanitized round trip and explanation | Show the exchanges, discovery, invocation, and retrieved response |
| 3 | LLM sequence, five topic tests, missing-answer test and observations, any corrective run | Ask the five questions and the missing-information question, show the tool decision and final answers |
| 4 | Agent loop, safeguards, three-iteration challenge trace, final evidence and gaps, limitation and mitigation | Walk through the Python loop, run the challenge, explain observations, and show the simple stopping case |

- From a clean checkout follow only the README, rebuild the index, run starter Steps 1–4 in order, then run the separate Part D agent, and run the tests. Fix undocumented dependencies or steps and repeat the affected run. Record the model and index settings used for the submitted evidence.
- Export the report as a readable 2–4 page PDF, targeting four pages. Include legible terminal output or screenshots for retrieval, the MCP call, and the iterative trace. Include test outcomes even when an experiment underperforms.
- Record the narrated demo against the verified version. Play it back to check legibility and audio. During final review, map items 1–20 and the four unnumbered Part D demonstration bullets to report pages and video timestamps. Verify especially that the narration explains semantic versus keyword search, MCP’s role, one-shot versus iterative decisions, and one observed limitation and mitigation. Verify the repository, report, and video open from the submitted locations and that the README points to the evidence.
- The optional bonus is a separate student decision after completion. Eligibility requires being first to email the instructor when ready to demonstrate in class.

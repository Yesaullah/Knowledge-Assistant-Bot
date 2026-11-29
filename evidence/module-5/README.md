# Module 5 clean-checkout verification

The clean clone of `origin/work` started at [`ad0fe71856b044304785cb061fa534001998edc4`](https://github.com/Yesaullah/Knowledge-Assistant-Bot/commit/ad0fe71856b044304785cb061fa534001998edc4), with an empty Git status and no persisted index. The clone contains the [corrected Module 4 transcript](../module-4/challenge-unconfirmed-fix.txt). The independent Module 5 captures in this folder were gathered on that code. The Module 5 repository changes are setup documentation and submission materials.

## Configuration

| Setting | Verified value |
|---|---|
| Runtime | Linux CPU, Python 3.14.10, uv 0.13.9, locked dependencies, ChromaDB 1.5.9, MCP Python SDK 2.0.0 |
| Embeddings | `intfloat/multilingual-e5-small` revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`, checksum-verified UmaDev v1.1.1 FP16 snapshot, 384 dimensions |
| Index | Local persistent `chroma_db/`; 7 `documents` records and 35 `document_sections` records |
| Ranking | Cosine distance, `passage: ` and `query: ` prefixes, K = 3 for evaluation and default MCP search |
| Model server | Local Ollama 0.40.19 in the Ubuntu 24.04 container described in the Module 4 restore instructions |
| LLM | `qwen3:1.7b`, manifest SHA-256 `8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7` |
| Limits | `OMP_NUM_THREADS=2`, Ollama context 4096, one parallel request, cloud off; iterative temperature 0, seed 42 and cap 8 |

[Setup, commit, dependencies, embedding checksums and endpoint probes](setup.txt) · [Ollama model and blob checksums](ollama.txt)

## Actual results

| Clean-checkout check | Status | Evidence |
|---|---|---|
| Native locked sync and Python install | Pass | [Setup](setup.txt) |
| Starter Step 1 | Pass | [Seven 384-D records, matching manual and database cosine distance](step1.txt) |
| Persistent index rebuild | Pass | [7 whole files and 35 sections](index.txt) |
| Reopen both collections in separate processes | Pass | [Whole files](persistence.txt) · [Sections](section-persistence.txt) |
| Five-question evaluation | Pass | [Whole-file 5/5 and section 4/5 within top three; 22,139 vs. 5,377 returned characters](evaluation.txt) |
| Starter Step 2 | Pass | [Actual JSON-RPC traffic and raw search round trip](step2.txt) |
| Starter Step 3 | Pass | [Three tools, seven unique filenames, exact FAQ readback](step3.txt) |
| Starter Step 4 | Pass | [Live Qwen choice, MCP lookup, answer consistent with the FAQ dog rule](step4.txt) |
| Interactive one-shot client | Ran to completion; mixed answer accuracy | [Five topics and gift-card control](one-shot.txt) |
| Iterative agent, cat challenge | Pass, eight decisions and five executed MCP calls | [Clean replay](challenge.txt) |
| Iterative agent, flat-white early stop | Pass, three decisions and one MCP call | [Cited $4.00](early-stop.txt) |
| E5 and MCP/application focused suite | Pass | [36 passed](focused-tests.txt) |
| Full suite | 36 passed, 3 failed | [Full suite](full-suite.txt) |
| Separate MiniLM starter tests | Blocked by environment | [Read-only cache errors](full-suite.txt) · [HTTP 403 from Chroma’s archive endpoint](setup.txt) |

The native Ollama service initially exited when it tried to write its runtime key under the read-only home directory. The corrected run used the documented Docker-hosted Ollama restore. The official Hugging Face E5 path and Ollama registry also returned HTTP 403. The restored E5 and Qwen assets passed SHA-256 checks. The corrected setup seeds the writable model directory before starting the container and includes the distribution’s `llama-server` CPU executable. Both were verified by the generation smoke test. The README now consolidates the native setup and document build order, identifies both cache prerequisites, and uses the corrected early-stop prompt.

The starter examples, walkthrough scaffolding and original café source files are credited in the [root README](../../README.md#starter-and-attribution). The assignment work adds the shared and section indexes, retrieval measurements, MCP tracing, one-shot grounding safeguards, and the explicit iterative tool loop. [Report and video](../../submission/)


## One-shot answer judgments

The clean run asked the six questions from the README in order. The expected facts are checked against the original café documents. [Full one-shot trace](one-shot.txt)

| Input topic | Expected source evidence | Clean-run observation |
|---|---|---|
| Laptop seating | FAQ sockets at the window bench and bookshelf | Search ranked the FAQ first, but synthesis abstained and missed the documented answer. |
| Flat white | Drinks menu, $4.00 | Correct. Displayed the original ESPRESSO BAR section. |
| Sunday closing | Hours file, 17:00 | Correct. Displayed the original Sunday hours inside WHEN WE ARE OPEN. |
| Sandwich wait | Food menu, about eight minutes | Incorrect. Search ranked the food menu first, but synthesis selected the unrelated staff SHIFTS section. |
| Severe nut allergy | Allergen notes, shared pastry surface and no trace-free guarantee | Correct. The fallback returned the original NUTS passage. |
| Gift cards | No policy in the corpus, including the FAQ’s payment section | Correct abstention. “The available café documents don't say.” |


## Iterative replay and submitted trace

The clean challenge run searched the terrace, listed the available documents, searched the food and allergen sources, and performed one more trace-risk search. An exact repeated terrace lookup received duplicate feedback without another MCP call. The model drafted at iteration 7 and selected original passages at iteration 8. The final output left pet-cat admission unconfirmed. In the early-stop run, one search for `menu_drinks.txt` returned the drinks menu. The agent selected the cited $4.00 price and completed in three decisions. [Clean challenge](challenge.txt) · [Early stop](early-stop.txt)

The report and the demo’s final-answer chapter use the [corrected Module 4 capture](../module-4/challenge-unconfirmed-fix.txt), which completes in five decisions and three model-selected searches. That file matches the pushed baseline. All 14 final excerpts were checked against their named original files, and the sole displayed uncertainty is whether pet cats are allowed on the terrace.

The submission package has a [four-page report](../../submission/knowledge-assistant-report.pdf), [narrated video](../../submission/knowledge-assistant-demo.mp4), and [item-to-page and timestamp mapping](../../submission/assignment-coverage.md). [Playback verification](playback.txt)

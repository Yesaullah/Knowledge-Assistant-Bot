# One-shot client verification

The baseline on GitHub was `ca4c60a`, which merged the Module 5 submission. Its [clean-checkout replay](../module-5/one-shot.txt) retrieved the relevant files for the laptop and sandwich questions, but synthesis abstained for the laptop and selected staff shifts for the sandwich.

The revised client still makes one MCP call per answered question. It retries model tool selection once when the first response omits a tool. It ranks sections inside the returned documents with the same multilingual E5 model as the server. For device-charging questions, it adds outlet and socket vocabulary to the section-ranking query. The LLM chooses a section and cites exact words from it. The client validates those words against that section, ignoring a matching section label if the model copied one. It displays the original section with its filename or acknowledges insufficient evidence.

## Fresh exchanges

| Question | Observed result | Executed MCP calls |
| --- | --- | --- |
| Laptop seating | FAQ power outlets. Six sockets along the window bench and two beside the bookshelf. [Trace](quick-laptop.txt) | 1 |
| Sandwich wait | Food menu. Made to order, about eight minutes. [Trace](quick-sandwich.txt) | 1 |
| Gift cards | “The available café documents don't say.” [Trace](quick-gift.txt) | 1 |

## Full six-question replay

All six original questions passed in the [live transcript](live.txt). The laptop, sandwich, and gift-card outcomes matched their fresh exchanges above. The drinks menu gave $4.00, the hours file gave Sunday closing at 17:00, and the allergen notes preserved the shared pastry surface and lack of a trace-free guarantee. Each of the nine exchanges executed one MCP call. During the full run, the initial model response omitted its tool call for the flat white, Sunday hours, and severe nut allergy. The retry obtained a call in all three cases.

## Runtime and tests

The runs used the pinned E5 FP16 snapshot and rebuilt whole-file and section indexes. Ollama 0.40.19 served the checksum-verified `qwen3:1.7b` model on `127.0.0.1:11435`. The port differs from the default only for this verification environment. [Runtime](ollama-version.txt)

The full suite recorded 39 passes and three failures in the starter ChromaDB tests. Those three use a separate MiniLM dependency and could not create its cache on this managed machine. Its download endpoint returned HTTP 403. [Test output](pytest-final.txt)

To repeat the checks, follow [Module 3 setup](../../README.md#run-and-verify-module-3), then run the interactive client with `RAG_DEBUG=1`. Use the six questions in the README, and repeat the laptop, sandwich, and gift-card questions in fresh client sessions.

## Submission refresh

The [report](../../submission/knowledge-assistant-report.pdf) has four pages. Page 3 describes the revised flow and observed results. Pages 1, 2 and 4 rendered identically to the baseline. The [demo](../../submission/knowledge-assistant-demo.mp4) decoded end to end and retains the same 14 chapters and timestamps. The updated Part C chapters start at 02:32.7, 03:03.8 and 03:35.8. The revised chapters use synthesized narration and excerpts from the recorded runs. Trailing spaces added by terminal logging were removed from the saved transcripts.

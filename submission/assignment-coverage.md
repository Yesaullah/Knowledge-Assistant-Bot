# Assignment coverage

The references below use pages in the [four-page report](knowledge-assistant-report.pdf) and actual chapter intervals in the [narrated MP4](knowledge-assistant-demo.mp4). The MP4 contains terminal walkthroughs of the evidence and time-compressed screen captures of the two clean-checkout agent runs. It uses synthesized narration. The final challenge answer is from the corrected Module 4 trace. Part C presents the [revised live one-shot results](../evidence/one-shot-verification/README.md).

| Item | Evidence shown | Report page | Video interval |
|---|---|---:|---|
| 1 | Run the starter vector database example | 1 | 00:00.0–00:35.0 |
| 2 | Follow file loading, embeddings, ChromaDB storage and query | 1 | 00:00.0–00:35.0 |
| 3 | Show five questions with retrieved sources, text or key excerpts, and relevance judgments | 1 | 00:35.0–01:06.2, 01:06.2–01:33.2 |
| 4 | Explain embeddings, ChromaDB, similarity, top K and semantic versus literal search | 1 | 00:00.0–00:35.0, 01:06.2–01:33.2 |
| 5 | Implement and compare section indexing with the whole-file baseline | 1 | 01:06.2–01:33.2 |
| 6 | Inspect the raw JSON-RPC client | 2 | 01:33.2–02:01.6, 02:01.6–02:32.7 |
| 7 | Show initialization, notification, tool discovery and tool invocation | 2 | 01:33.2–02:01.6, 02:01.6–02:32.7 |
| 8 | Run the SDK example | 2 | 02:01.6–02:32.7 |
| 9 | Name client, server and at least two tools | 2 | 01:33.2–02:01.6, 02:01.6–02:32.7 |
| 10 | Trace a matching-ID tool request and response | 2 | 02:01.6–02:32.7 |
| 11 | Explain MCP’s role and the retrieval handler’s work | 2 | 02:01.6–02:32.7 |
| 12 | Run LLM-enabled Step 4 | 3 | 02:32.7–03:03.8 |
| 13 | Ask five distinct café topic questions | 3 | 03:03.8–03:35.8 |
| 14 | Follow question, model decision, MCP call, context and final selection | 3 | 02:32.7–03:03.8 |
| 15 | Test missing information and show the gift-card safeguard | 3 | 03:35.8–04:09.3 |
| 16 | Show the explicit Python ReAct loop | 4 | 04:09.3–04:40.0 |
| 17 | Show model choice and Python validation and execution | 4 | 04:09.3–04:40.0, 05:05.3–05:37.4 |
| 18 | Show observations feeding later model decisions | 4 | 04:09.3–04:40.0, 04:40.0–05:05.3, 05:05.3–05:37.4 |
| 19 | Show history, budget, invalid calls and error handling | 4 | 04:09.3–04:40.0, 06:24.0–06:50.5 |
| 20 | Show observed sources, final answer and unconfirmed cat policy | 4 | 05:37.4–06:04.6 |
| D.1 | Trace at least three challenge iterations, including tools, arguments, results and next decisions | 4 | 04:40.0–05:05.3, 05:05.3–05:37.4 |
| D.2 | Demonstrate a multi-call run and a one-call early stop | 4 | 04:40.0–05:05.3, 05:05.3–05:37.4, 06:04.6–06:24.0 |
| D.3 | Explain decision, action and observation, and compare one-shot with iteration | 4 | 02:32.7–03:03.8, 04:09.3–04:40.0, 06:04.6–06:24.0 |
| D.4 | Show a limitation observed during testing and its mitigation | 4 | 06:24.0–06:50.5 |

## Submission checklist and rubric

| Deliverable or component | Verification |
|---|---|
| Runnable repository and setup | [README](../README.md#module-5-submission-and-native-verification) and [clean-checkout results](../evidence/module-5/README.md) |
| Report length and legibility | Four A4 pages. All pages rendered and visually reviewed. Text was also extracted to confirm the page boundaries and evidence. |
| Demo playback | 1280×720 MP4 with H.264 picture, AAC narration and embedded chapters. The full media decoded. Terminal frames and narration levels were checked. |
| RAG pipeline, 20 marks | Items 1–5 |
| MCP fundamentals, 20 marks | Items 6–11 |
| LLM and RAG integration, 15 marks | Items 12–15 |
| Iterative ReAct agent, 35 marks | Items 16–20 and D.1–D.4 |
| Explanation and evidence, 10 marks | All four report pages, narrated demo, clean-checkout logs, test results and this map |

[Assignment brief](../assignment-03.pdf) · [Recording script](recording-script.md)

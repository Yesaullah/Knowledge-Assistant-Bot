# Modular plan for The Wandering Kettle assignment

Execute the five modules in order. Each pass starts from the previous module’s handoff and ends with a verifiable result. Save the exact commands, configuration, and relevant terminal output as each module runs. The final pass uses that evidence to assemble the submission. [Reviewed plan](Complete-Plan.md) · [Assignment brief](assignment-03.pdf)

## 1. Build and evaluate retrieval

**Scope** — Setup and Part A, items 1–5 (20 marks). Start from the assignment repository and the linked starter walkthrough.

1. Record the upstream revision, attribution, and available license terms. Set up the starter’s Docker Compose environment, locked Python dependencies, seven café documents, ChromaDB, and multilingual E5 model. Run the starter tests. Pull the walkthrough’s tool-capable Ollama model and smoke-test it early. If hardware requires a smaller tool-capable model, record its tag and use it consistently for the LLM evaluations.
2. Run Step 1. Trace one document from loading through embedding and storage, then trace one query through similarity ranking and top K. Build separate persistent collections for whole files and headed sections with the starter indexer. Preserve E5 prefixes, source filenames, headings where applicable, and stable IDs.
3. Run the five questions from the Part A table in the reviewed plan against both collections with K = 3. Keep the corpus, model, ranking settings, and questions fixed. For each run save ranked sources, returned text, and a relevance judgment. Compare answer-bearing results at ranks 1 and 1–3 and the amount of text returned. For the laptop question, also show what a literal search for “battery” retrieves.
4. Choose the collection for downstream search from the observed results and explain one improvement or regression. Preserve the whole-file collection for filename lookup.

**Handoff** — A README with tested setup and index-building commands, two reproducible collections, and a five-question comparison with a documented search configuration. A fresh process can query the selected persistent collection.

## 2. Expose retrieval through MCP

**Scope** — Part B, items 6–11 (20 marks). Start with Module 1’s selected search collection and whole-file collection.

1. Run the raw JSON-RPC example (Step 2). Capture initialization, the initialized notification, tool discovery via `tools/list`, and invocation via `tools/call`.
2. Run the SDK client and server (Step 3). Connect `search` to the selected collection. Keep `list_documents` and `get_document` backed by whole files. Verify that listing yields seven unique filenames and that a filename returned by search retrieves its complete source.
3. Trace one real request through the client, server handler, ChromaDB query, and response. Save a sanitized request/response pair with matching ID, arguments, and a result excerpt. Explain how MCP handles discovery and invocation and how ChromaDB ranks documents.

**Handoff** — A working MCP client/server, tested launch commands, discovered tool schemas, and a trace suitable for the report and demo.

## 3. Test one-shot LLM answers

**Scope** — Part C, items 12–15 (15 marks). Start with Module 2’s tools and the model selected in Module 1.

1. Run Step 4 with its built-in question. Use the interactive one-shot client for the same five café questions used in Module 1. Record each answer, supporting passage, and judgment of accuracy.
2. Capture a complete example showing the user question, the LLM’s tool choice and arguments, the application’s MCP call, retrieved context, and final answer.
3. Verify that the documents lack a gift-card policy, then ask “Does the café sell gift cards?” Save the response. If it invents a policy, retain that evidence, strengthen the grounding instruction, and rerun the question.

**Handoff** — A runnable one-shot client, five topic results, one missing-information result, and a complete trace. Preserve this entry point for the Part D comparison.

## 4. Implement and demonstrate the iterative agent

**Scope** — Part D, items 16–20 and its four demonstration requirements (35 marks). Start with Module 3’s LLM integration and Module 2’s MCP session.

1. Write an explicit Python loop. At each iteration the LLM chooses one tool and its arguments or returns a final answer. Validate the choice against discovered names and schemas. Have the application execute the call through MCP and append the call and observation to history before the next decision.
2. Count failed and invalid actions toward an eight-iteration limit. Return an incomplete status if the limit is reached. Test unknown tools, malformed arguments, tool errors, repeated calls reaching the cap, and successful early stopping.
3. Run the live challenge verbatim: “I’m planning to visit the café with my cat. Can I sit outside, what food options are available, and are there any allergy considerations I should know about?” Capture at least three iterations, aiming for three evidence-gathering calls followed by a final decision. Record the model-selected tool, arguments, observed result, and next decision. If it stops prematurely, inspect the trace, refine the general instruction to check each subquestion, and rerun.
4. Check the answer against the retrieved FAQ, food menu, and allergen evidence. Distinguish the documented terrace and dog policy from the unresolved pet-cat policy. Verify food examples and cross-contact qualifications. Demonstrate a simple price question that terminates after sufficient evidence. Explain where decision, action, and observation occur, how the loop differs from Module 3, and one observed limitation with a mitigation.

**Handoff** — A runnable agent, safeguard test results, a live multi-call challenge trace, and a short stopping example. Each factual claim in the challenge answer can be checked against retrieved evidence.

## 5. Verify and package the submission

**Scope** — Report, narrated demo, reproducibility, and evidence (10 marks). Start with the runnable repository and actual outputs from Modules 1–4.

1. Follow the README from a clean checkout. Rebuild the index, run starter Steps 1–4 and the separate agent, and run the tests. Correct any missing instructions and repeat affected checks. Document dependencies, model tag, index settings, and which changes are original.
2. Produce a 2–4 page PDF, targeting one page per assignment part. Include the architecture, concepts, questions, observations, retrieval comparison, sanitized MCP exchange, and iterative trace. Use legible terminal excerpts or screenshots from the verified runs.
3. Record a narrated screen demo covering all four parts. Show the five retrieval judgments, semantic example, improvement comparison, MCP exchange, five LLM topic tests, missing-information result, multi-call challenge, and stopping case. Explain the mechanisms, agent limitation, and mitigation while their evidence is visible.
4. Map items 1–20 and the four Part D demonstration bullets to report pages and video timestamps. Play back the recording and verify the submitted repository, PDF, and video open from their intended locations.

**Done when** the repository can reproduce the demonstrated behavior, the report fits the page limit, and the recording covers every required demonstration. The optional first-finisher bonus is a separate student decision once ready for an in-class demo.

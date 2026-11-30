# Narrated demo script

This sequence uses the verified setup and keeps demo logs separate from the recorded evidence. Record your terminal at 1280×720 or higher, increase the terminal font to around 16 pt, and use microphone input if making a personal-voice version. The included MP4 uses synthesized narration. The assignment brief does not specify a narration voice.

## Before recording

From the repository root, complete [README setup](../README.md#module-5-submission-and-native-verification). Keep the same verified E5 path and Ollama service. Use these commands in Bash.

```bash
export UV_CACHE_DIR="$PWD/.local/uv-cache" UV_PYTHON_INSTALL_DIR="$PWD/.local/python"
export UV_SYSTEM_CERTS=true OMP_NUM_THREADS=2
export RAG_EMBEDDING_MODEL_PATH="$PWD/.local/multilingual-e5-small-fp16"
export OLLAMA_HOST=http://127.0.0.1:11434 OLLAMA_MODEL=qwen3:1.7b
set -o pipefail
demo_logs=$(mktemp -d /tmp/kettle-demo.XXXXXX)
git rev-parse --short HEAD
curl -fsS "$OLLAMA_HOST/api/version"
```

## A. Retrieval and relevance

```bash
uv run --locked python -u steps/01_chromadb.py
uv run --locked python -u -m server.indexer
uv run --locked python -u tools/evaluate_retrieval.py evaluate | tee "$demo_logs/retrieval.txt"
rg -n '^Question:|Sufficient evidence|Answer-bearing ranks|^documents:|^document_sections:' "$demo_logs/retrieval.txt"
rg -in battery data/documents/*.txt || test "$?" -eq 1
rg -n -A4 '^POWER OUTLETS' data/documents/faq.txt
```

Open `src/server/indexer.py` alongside the Step 1 output. Explain loading the seven UTF-8 text files, the `passage:` and `query:` prefixes, E5’s 384-dimensional embeddings, source metadata, cosine distance, and the K=3 result limit. Open the retrieval log and show each question, relevant ranked hit, and returned text. For the laptop, show the FAQ outlets at whole-file rank 2 and zero literal `battery` matches. For flat white, show $4.00 at rank 1 in both collections. For Sunday, show 17:00 at whole-file rank 3 and section rank 1. For the sandwich, show about eight minutes at rank 1 in both. For allergy, show the shared pastry surface and trace warning at rank 1 in both. Show that sections returned 5,377 characters versus 22,139 for whole files and that the laptop miss brought their top-three coverage to 4/5. Explain why MCP uses whole files.

## B. Raw JSON-RPC and the SDK

```bash
RAG_DEBUG=1 uv run --locked python -u steps/02_mcp_raw.py --full \
  > "$demo_logs/raw.txt" 2> "$demo_logs/raw-server.txt"
less -S "$demo_logs/raw.txt"
RAG_DEBUG=1 uv run --locked python -u steps/03_mcp_sdk.py 2>&1 | tee "$demo_logs/sdk.txt"
```

Show the raw initialization request and response with matching ID 1, the agreed protocol, and the initialized notification. Show `tools/list` and identify `search`, `list_documents`, and `get_document`. Follow request ID 3 with its full laptop question to the returned FAQ text. In the server log, show the search handler’s E5-prefixed query and ChromaDB ranking. With the SDK client, show discovery and seven original filenames, then the readback of `faq.txt`. Point to `src/server/main.py` and explain that MCP defines how discovery and invocation work. E5 and ChromaDB perform the search.

## C. One-shot LLM

```bash
uv run --locked python -u steps/04_rag.py
RAG_DEBUG=1 uv run --locked python -u -m client.main 2>&1 <<'QUESTIONS' | tee "$demo_logs/one-shot.txt"
My laptop battery is nearly dead. Where should I sit?
How much is a flat white?
When does the café close on Sunday?
How long does a made-to-order sandwich take?
I have a severe nut allergy. Can the café guarantee the pastries are safe?
Does the café sell gift cards?
quit
QUESTIONS
```

Show the fixed dog question in Step 4 and the FAQ rule. In `src/client/main.py`, point to tool discovery, the first tool decision, `session.call_tool`, and the second model call that selects a supporting section without tools. For each of the six inputs show the actual answer and judge it against the relevant source in the report. Use the [verified revised transcript](../evidence/one-shot-verification/live.txt) for the observed outcomes. If a replay differs, name the difference. Show the earlier unsupported gift-card denial and the corrected uncertainty response in [Module 3 evidence](../evidence/module-3/README.md#missing-information-and-safeguard). Explain that the client requires direct evidence, ranks the sections of returned documents and checks the selected quotation against the cited section. For device-charging questions, section ranking uses outlet and socket terms. If the first model response requests no tool, the client retries the decision before making its single MCP call. The catalogue has no gift-card policy, so payment options alone are insufficient.

## D. Iterative tool use

```bash
RAG_DEBUG=1 uv run --locked python -u -m client.agent \
  'I’m planning to visit the café with my cat. Can I sit outside, what food options are available, and are there any allergy considerations I should know about?' \
  2>&1 | tee "$demo_logs/challenge.txt"
less evidence/module-4/challenge-unconfirmed-fix.txt
RAG_DEBUG=1 uv run --locked python -u -m client.agent \
  'Read menu_drinks.txt and tell me the price of a flat white.' \
  2>&1 | tee "$demo_logs/early-stop.txt"
```

Show `run_agent` in `src/client/agent.py` while explaining model decision, application validation and action, and observation in history. Show the eight-decision budget and how invalid arguments, repeated actions, and tool errors consume iterations. On the live challenge, show arguments and observations as they appear. Then use the corrected transcript to present the submitted trace and final answer. Its three searches ask about sitting outside, food options, and allergy considerations with `top_k=1` each. Show the FAQ, food menu, and allergen result and the next decision after each. Point out the review at iteration 4 and the passage selection at iteration 5. Jump to `[Complete after 5 iterations]` for the final answer. Show the terrace and dog rules, food examples, both cross-contact warnings, and the only unresolved detail, “Whether pet cats are allowed on the terrace.”

On the flat-white replay, show the single MCP call, draft, review, and exact price in the drinks menu. Contrast this stop with the multi-call challenge and Part C’s single opportunity to call a tool. For the limitation, open `evidence/module-4/challenge-repeated-attempt.txt` and show the earlier cap. Explain duplicate feedback and the hard limit. Mention how original passage rendering preserves the barley caveat and trace warnings.

## Finish

For a personal-voice version, start your screen recorder with the microphone enabled, follow A–D above, stop recording, and save the new MP4 in this folder. Play it through, check audio and terminal legibility, and regenerate the coverage timestamps from that file. The timestamps in the submitted coverage map refer to the included MP4.

# The Wandering Kettle knowledge assistant

Module 1 builds and evaluates retrieval over seven original café documents. Module 2 exposes the selected **`documents`** collection through MCP with multilingual E5, ChromaDB cosine distance, and K = 3. The `document_sections` collection is the evaluated alternative. [Module 1 measurements](evidence/module-1/README.md) · [Module 2 evidence](evidence/module-2/README.md)

## Starter and attribution

The [MCP RAG from scratch walkthrough](https://t-ishii66.github.io/mcp-rag-from-scratch/) and [starter repository](https://github.com/t-ishii66/mcp-rag-from-scratch) are by Tsuyoshi Ishii (`t-ishii66`). The imported revision is [`8d5093bef59ebc7049aef1338f01428a0ecd546e`](https://github.com/t-ishii66/mcp-rag-from-scratch/tree/8d5093bef59ebc7049aef1338f01428a0ecd546e). The revision has no LICENSE, COPYING, or NOTICE file and the README describes the material as free, open source, and educational without specifying license terms. The seven tracked café text files are byte-for-byte copies from that revision. The starter supplies Compose, the Python lockfile, the walkthrough scripts, client and server, tests, and the base indexer. This module adds the section index, shared embedding configuration, evaluation, and persistence check. The E5 model is published under the MIT license. [E5 model card](https://huggingface.co/intfloat/multilingual-e5-small)

## Setup and run Module 1

Run from the repository root. The Docker path needs Docker with Compose v2. The native path needs `uv`, which installs the pinned Python 3.14 interpreter. Both paths use the committed `uv.lock`. The first E5 run downloads roughly 470 MB. Chroma's starter tests also retrieve its default MiniLM test model on the first run. Provide a writable model cache or pre-load the official model files in a restricted environment.

### Native setup and evidence commands

```bash
uv sync --locked
uv run --locked pytest
uv run --locked python steps/01_chromadb.py
uv run --locked python -m server.indexer
uv run --locked python tools/evaluate_retrieval.py evaluate
uv run --locked python tools/evaluate_retrieval.py verify
uv run --locked python tools/query_chromadb.py
```

To save terminal evidence, redirect each command's stdout and stderr to a file or use `2>&1 | tee file.txt` with Bash's `set -o pipefail`. The evaluator prints each full returned text, its source, heading when present, distance, whether it supports the answer, and character count. `verify` is a separate process that opens the configured collection, runs the allergy question, reads back the stored embedding and metadata, and checks the original file by its returned filename. `verify --collection document_sections` checks the same path for sections.

`RAG_CHROMA_PATH` overrides the native persistence directory, `./chroma_db`. `RAG_EMBEDDING_MODEL_PATH` can point to a local SentenceTransformer snapshot. Use the same model revision and path for build and query. The default is `intfloat/multilingual-e5-small@614241f622f53c4eeff9890bdc4f31cfecc418b3` on CPU. If you switch model files, rebuild both collections before querying. The tests use a separate temporary database.

### Reproduce the recorded run with the local FP16 model

The recorded comparison used the [UmaDev v1.1.1 release](https://github.com/umacloud/umadev/releases/tag/v1.1.1), which packages FP16 weights derived from the pinned E5 revision. The source config and tokenizer and the converted model were checksum-verified. The [environment evidence](evidence/module-1/environment.txt) records the blocked official download.

```bash
kettle_model_dir="$PWD/.local/multilingual-e5-small-fp16"
mkdir -p "$kettle_model_dir"
(
  cd "$kettle_model_dir"
  for file in config.json tokenizer.json model.safetensors; do
    for asset in "$file" "$file.sha256"; do
      curl -fsSL "https://github.com/umacloud/umadev/releases/download/v1.1.1/$asset" -o "$asset" || exit
    done
    sha256sum -c "$file.sha256" || exit
  done
)
export RAG_EMBEDDING_MODEL_PATH="$kettle_model_dir"
```

Then run the native commands above. For Compose, add `-e RAG_EMBEDDING_MODEL_PATH=/workspace/.local/multilingual-e5-small-fp16` to each `docker compose exec -T app ...` retrieval or test command. The container shares the repository bind mount.

### Docker Compose

```bash
docker compose up -d --build
docker compose exec -T -e OLLAMA_HOST=http://127.0.0.1:11434 ollama ollama pull qwen3:1.7b
docker compose exec -T app uv run --locked pytest
docker compose exec -T app uv run --locked python steps/01_chromadb.py
docker compose exec -T app uv run --locked python -m server.indexer
docker compose exec -T app uv run --locked python tools/evaluate_retrieval.py evaluate
docker compose exec -T app uv run --locked python tools/evaluate_retrieval.py verify
```

Compose stores the indexes in its named volume at `/opt/chroma_db` and the Ollama models in a separate volume. The Ollama pull and smoke test are independent of the retrieval commands.

The direct pull received HTTP 403 in the managed environment. The running Compose volume was seeded from a cached copy whose manifest matched the published `qwen3:1.7b` ID `8f68893c685c`. Generation and structured tool calling passed on Ollama `0.40.19`. The model is published under Apache 2.0. [Ollama smoke evidence](evidence/module-1/ollama.txt) · [Published model tag](https://ollama.com/library/qwen3:1.7b)

```bash
docker compose exec -T app curl -fsS --noproxy ollama http://ollama:11434/api/generate \
  -d '{"model":"qwen3:1.7b","prompt":"Say hi in three words.","stream":false,"think":false}'
docker compose exec -T app curl -fsS --noproxy ollama http://ollama:11434/api/chat \
  -d '{"model":"qwen3:1.7b","messages":[{"role":"user","content":"Call get_opening_hours with day Sunday. Use the tool."}],"tools":[{"type":"function","function":{"name":"get_opening_hours","description":"Look up the café opening hours on a specified day.","parameters":{"type":"object","properties":{"day":{"type":"string","enum":["Sunday"]}},"required":["day"]}}}],"options":{"temperature":0},"stream":false}'
```

The managed Cloud build used the local CA bundle as a BuildKit secret. If that environment rejects the Docker build with `UnknownIssuer`, build the app image and start it with these commands. The committed Dockerfile uses the standard container trust store.

```bash
python - <<'PY'
from pathlib import Path

source = Path("Dockerfile").read_text()
source = source.replace(
    "RUN uv sync",
    "RUN --mount=type=secret,id=proxy_ca,required=true SSL_CERT_FILE=/run/secrets/proxy_ca uv sync --locked",
)
Path("/tmp/kettle.Dockerfile").write_text(source)
PY
docker build --progress plain --secret id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt \
  -f /tmp/kettle.Dockerfile -t knowledge-assistant-bot-app .
docker compose -p knowledge-assistant-bot up --no-build -d app
```

If `uv run` needs to rebuild the editable package inside that container, pass the CA bundle from the ignored `.local` directory.

```bash
mkdir -p .local
cp /etc/ssl/certs/ca-certificates.crt .local/cloud-ca.pem
docker compose exec -T -e SSL_CERT_FILE=/workspace/.local/cloud-ca.pem app uv sync --locked
```

## Retrieval pipeline

1. The [indexer](src/server/indexer.py) loads sorted UTF-8 `.txt` files. `documents` stores one record per file, with the exact filename as its ID. `document_sections` splits on uppercase headings separated by blank lines, keeps the document title with the first section, and records the source and heading. Section IDs combine filename, heading, and occurrence number.
2. Chroma passes each `passage: `-prefixed text through E5 on insertion and stores the vector, text, and metadata. The query path passes the `query: `-prefixed question through the same model. Chroma ranks stored vectors by cosine distance, where smaller distances are closer, and returns up to K hits.
3. The [evaluation script](tools/evaluate_retrieval.py) uses the five verbatim [Part A questions](Complete-Plan.md), the same corpus and ranking settings, and K = 3 for both collections. A hit counts when its returned text includes the verified evidence for that question. The allergy judgment requires both the shared pastry surface and the lack of a guarantee against traces.

## Run and verify Module 2

Run from the repository root. Use the same E5 model for indexing and querying. To reproduce the recorded rankings on a fresh checkout, first download and export the checksum-verified FP16 model using the Module 1 instructions above. These commands run over stdio using local ChromaDB.

```bash
uv sync --locked
# If the configured index is missing, build both collections.
uv run --locked python -m server.indexer
# In a new process, reopen the selected collection and verify the seven source IDs.
uv run --locked python tools/evaluate_retrieval.py verify

# Step 2 prints the complete JSON-RPC messages with --full.
RAG_DEBUG=1 uv run --locked python steps/02_mcp_raw.py --full \
  > /tmp/kettle-mcp-raw.txt 2> /tmp/kettle-mcp-raw.stderr
cat /tmp/kettle-mcp-raw.txt

# Step 3 shows the discovered schemas, results, and full-file readback.
RAG_DEBUG=1 uv run --locked python -u steps/03_mcp_sdk.py
uv run --locked pytest -q tests/test_mcp_server.py tests/test_integration.py
uv run --locked pytest -ra
```

The Step 2 client is [steps/02_mcp_raw.py](steps/02_mcp_raw.py). The Step 3 client is [steps/03_mcp_sdk.py](steps/03_mcp_sdk.py). Both launch the server with `python -m server.main` using their Python interpreter. Its entry point is [src/server/main.py](src/server/main.py). Set `RAG_DEBUG=1` to see the handler and Chroma query on stderr. The server uses stdout for protocol traffic.

| MCP tool | Arguments | Behavior |
|---|---|---|
| `search` | Required string `query`, optional integer `top_k` (default 3) | Returns ranked whole-file text, source filenames, and cosine distances. |
| `list_documents` | None | Returns the seven original filenames in alphabetical order. |
| `get_document` | Required string `name` | Looks up the exact filename and returns its complete original text. |

The laptop-battery query should return `hours_access.txt`, `faq.txt`, and `staff_handbook.txt` in that order with the recorded model. The outlet locations are in `faq.txt` at rank 2. Step 3 also sends the same query with `top_k=1`, lists the seven files, and uses the FAQ filename from the search response to verify a byte-for-byte readback. The three ChromaDB starter tests in `tests/test_chromadb.py` use the default MiniLM ONNX model and need a writable cache with access to its separate download. [Protocol trace and test results](evidence/module-2/README.md)

## Run and verify Module 3

Run from the repository root with the same E5 configuration as the persistent index. To reproduce the recorded run, follow the FP16 download and `RAG_EMBEDDING_MODEL_PATH` export above. Build the index if the database is missing, then reopen `documents` in a separate process.

```bash
export UV_CACHE_DIR="$PWD/.local/uv-cache" UV_PYTHON_INSTALL_DIR="$PWD/.local/python"
uv --system-certs sync --locked
export OMP_NUM_THREADS=2
if [ ! -f "${RAG_CHROMA_PATH:-./chroma_db}/chroma.sqlite3" ]; then
  uv run --locked python -m server.indexer
fi
uv run --locked python tools/evaluate_retrieval.py verify
```

If Ollama is not already listening locally, start it in a separate terminal with the settings used for the recorded run.

```bash
OLLAMA_HOST=127.0.0.1:11434 OLLAMA_CONTEXT_LENGTH=4096 OLLAMA_NUM_PARALLEL=1 OLLAMA_NO_CLOUD=1 ollama serve
```

Then run these commands from the repository root.

```bash
export OLLAMA_HOST=http://127.0.0.1:11434 OLLAMA_MODEL=qwen3:1.7b
ollama show "$OLLAMA_MODEL" >/dev/null 2>&1 || ollama pull "$OLLAMA_MODEL"
ollama list
uv run --locked python -u steps/04_rag.py
RAG_DEBUG=1 uv run --locked python -u -m client.main
```

At the interactive prompt, enter the five questions below and the missing-information question, then enter `quit`. To replay the same inputs and save a trace, run the following in Bash with the same environment.

```bash
set -o pipefail
RAG_DEBUG=1 uv run --locked python -u -m client.main 2>&1 <<'QUESTIONS' | tee /tmp/kettle-module-3.txt
My laptop battery is nearly dead. Where should I sit?
How much is a flat white?
When does the café close on Sunday?
How long does a made-to-order sandwich take?
I have a severe nut allergy. Can the café guarantee the pastries are safe?
Does the café sell gift cards?
quit
QUESTIONS
uv run --locked pytest -ra tests/test_client.py tests/test_indexer.py tests/test_mcp_server.py tests/test_integration.py
```

The client starts the Module 2 server over stdio and presents the discovered tools to Ollama. If Ollama returns no tool, the client retries tool selection once before invoking MCP. It executes at most one MCP call per question. For search, E5 ranks the headed sections inside the returned files using the tool query. Device-charging vocabulary helps match questions about batteries to passages about sockets. A tool-free Ollama call selects a section and quotes the supporting words. The client checks the quote against the section and displays the original section with its filename or reports uncertainty. Each question starts a fresh exchange. Set `RAG_DEBUG=1` to see the tool choice, MCP result, candidate sections and selected quote. [Revised live results](evidence/one-shot-verification/README.md) · [Original Module 3 evidence](evidence/module-3/README.md)

## Run and verify Module 4

From the repository root, use the [Module 3 setup](#run-and-verify-module-3) to sync the locked dependencies, select the same E5 snapshot, and start Ollama with `qwen3:1.7b`. If the model registry is blocked, use the [verified model restore](evidence/module-4/README.md#ollama-setup-in-the-managed-workspace). The following check builds the `documents` collection only when it is missing, then verifies it in a fresh process.

```bash
uv run --locked python - <<'PY'
import chromadb

from server.config import CONFIG, WHOLE_FILE_COLLECTION
from server.indexer import index_documents

path = CONFIG["chroma_path"]
collections = ()
if (path / "chroma.sqlite3").is_file():
    collections = chromadb.PersistentClient(path=str(path)).list_collections()
if WHOLE_FILE_COLLECTION not in {collection.name for collection in collections}:
    index_documents(CONFIG["documents_path"], path)
PY
uv run --locked python tools/evaluate_retrieval.py verify
```

Use the same environment for both live questions. The trace prints the discovered schemas, each numbered model decision, the tool observation, and the final decision. Keep the original captures in `evidence/module-4/` and write replays to a separate directory.

```bash
export OLLAMA_HOST=http://127.0.0.1:11434 OLLAMA_MODEL=qwen3:1.7b OMP_NUM_THREADS=2
set -o pipefail
mkdir -p /tmp/kettle-module-4

RAG_DEBUG=1 uv run --locked python -u -m client.agent \
  'I’m planning to visit the café with my cat. Can I sit outside, what food options are available, and are there any allergy considerations I should know about?' \
  2>&1 | tee /tmp/kettle-module-4/challenge.txt

RAG_DEBUG=1 uv run --locked python -u -m client.agent \
  'How much is a flat white?' 2>&1 | tee /tmp/kettle-module-4/flat-white.txt

uv run --locked pytest -v tests/test_agent.py tests/test_client.py tests/test_indexer.py \
  tests/test_mcp_server.py tests/test_integration.py 2>&1 | tee /tmp/kettle-module-4/tests.txt
```

`client.agent` gives Ollama the discovered tools and the accumulated history on each turn. Python validates each chosen action against its MCP input schema, invokes it over stdio, and adds the action and observation to history. When Ollama proposes an answer, the next decision reviews the observed passages. The model can seek more evidence or select exact passage IDs and name unresolved details. The client renders those passages verbatim with source filenames. Repeated successful requests get feedback pointing to the existing result. Reviews, repeats, invalid decisions, and tool errors use the same eight-iteration budget. An exhausted run prints `Incomplete` and exits with status 1. The Module 3 command, `uv run --locked python -m client.main`, uses one tool decision, at most one MCP call, and a separate source-passage selection without tools.

See the [Module 4 handoff](evidence/module-4/README.md) for the live traces, source check, runtime settings, test results, and an observed limitation.

## Module 5 submission and native verification

The submission includes the [four-page report](submission/knowledge-assistant-report.pdf), [narrated demo](submission/knowledge-assistant-demo.mp4), [assignment coverage map](submission/assignment-coverage.md), and [recording script](submission/recording-script.md). The [clean-checkout evidence](evidence/module-5/README.md) records the baseline commit, model IDs, actual results, and known MiniLM failures.

Use Bash from a fresh checkout, with Git, `uv`, `curl`, and Ollama installed. The sequence below uses native Python and a local Ollama service. It keeps the Python installation and package cache in the ignored project directory. On a managed machine that uses a proxy CA, `UV_SYSTEM_CERTS=true` lets uv use the system certificate store.

```bash
export UV_CACHE_DIR="$PWD/.local/uv-cache" UV_PYTHON_INSTALL_DIR="$PWD/.local/python"
export UV_SYSTEM_CERTS=true OMP_NUM_THREADS=2
uv sync --locked
```

To match the measured rankings, download and checksum the [FP16 E5 snapshot](#reproduce-the-recorded-run-with-the-local-fp16-model) and export `RAG_EMBEDDING_MODEL_PATH` in this terminal before building or running tests. Configure the model once and reuse the same setting and database path for every retrieval and MCP command. The Step 1 database is in memory. The indexer builds both persistent collections, so run it before Steps 2–4.

```bash
uv run --locked python -u steps/01_chromadb.py
uv run --locked python -u -m server.indexer
uv run --locked python -u tools/evaluate_retrieval.py verify
uv run --locked python -u tools/evaluate_retrieval.py verify --collection document_sections
uv run --locked python -u tools/evaluate_retrieval.py evaluate
RAG_DEBUG=1 uv run --locked python -u steps/02_mcp_raw.py --full
RAG_DEBUG=1 uv run --locked python -u steps/03_mcp_sdk.py
```

Start Ollama in a separate terminal, then pull and check `qwen3:1.7b` using the [Module 3 commands](#run-and-verify-module-3). If the registry or native Ollama runtime is blocked, the [checksum-verified Docker-hosted restore](evidence/module-4/README.md#ollama-setup-in-the-managed-workspace) supplies the same model. A native Ollama server needs a writable user directory for its runtime key, even if `OLLAMA_MODELS` points to a writable model store. For the Docker restore, extract the complete Ollama distribution, including `lib/ollama/llama-server`, and seed the model directory before starting the service.

```bash
export OLLAMA_HOST=http://127.0.0.1:11434 OLLAMA_MODEL=qwen3:1.7b
curl -fsS "$OLLAMA_HOST/api/version"
uv run --locked python -u steps/04_rag.py
RAG_DEBUG=1 uv run --locked python -u -m client.main
RAG_DEBUG=1 uv run --locked python -u -m client.agent \
  'I’m planning to visit the café with my cat. Can I sit outside, what food options are available, and are there any allergy considerations I should know about?'
RAG_DEBUG=1 uv run --locked python -u -m client.agent \
  'Read menu_drinks.txt and tell me the price of a flat white.'
```

Use [Module 3’s six inputs](#run-and-verify-module-3) for the interactive client and enter `quit` to continue. Replay results can vary between runs. For the submitted final challenge answer, use the [corrected Module 4 capture](evidence/module-4/challenge-unconfirmed-fix.txt). Its rendered answer begins at `[Complete after 5 iterations]`.

```bash
uv run --locked pytest -ra tests/test_agent.py tests/test_client.py \
  tests/test_indexer.py tests/test_mcp_server.py tests/test_integration.py
uv run --locked pytest -ra
```

The three starter cases in `tests/test_chromadb.py` load ChromaDB's separate default ONNX MiniLM model. Chroma expects it under `~/.cache/chroma/onnx_models/all-MiniLM-L6-v2/` and downloads it from its S3 endpoint if needed. With that endpoint blocked or the cache unwritable, report those cases separately and use the focused command above to verify the E5-backed index, MCP and application paths.

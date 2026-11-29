# The Wandering Kettle knowledge assistant

Module 1 builds and evaluates retrieval over seven original café documents. The comparison uses multilingual E5, ChromaDB cosine distance, and K = 3. The Module 2 handoff is **`documents` for semantic search and full-document lookup**, with `document_sections` available as the evaluated alternative. See the [Module 1 measurements](evidence/module-1/README.md).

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

The handoff stops before the MCP walkthrough. Module 2 can use the collection and K in [the retrieval configuration](src/server/config.py).

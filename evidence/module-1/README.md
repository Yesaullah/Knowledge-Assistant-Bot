# Module 1 retrieval evidence

Both collections used the same seven original café files, multilingual E5 weights, cosine ranking, E5 passage and query prefixes, and K = 3. The reported run used the checksum-verified FP16 weights derived from E5 revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`, loaded through the starter's SentenceTransformer embedding function. The environment denied downloads from Hugging Face. [FP16 release](https://github.com/umacloud/umadev/releases/tag/v1.1.1)

## Five-question comparison

The rank columns show the first hit with enough evidence to answer the exact question in the log. Character counts sum the full returned text across all three hits, excluding E5 prefixes and result labels. There were 7 whole-file records and 35 section records. [Full rankings and returned text](evaluation.txt)

| Question topic | Whole-file evidence rank | Section evidence rank | Whole-file chars | Section chars |
|---|---:|---:|---:|---:|
| Laptop power outlets | 2 | Outside top 3 | 4,612 | 831 |
| Flat white price | 1 | 1 | 4,238 | 1,269 |
| Sunday closing | 3 | 1 | 4,367 | 1,369 |
| Made-to-order sandwich time | 1 | 1 | 4,214 | 1,066 |
| Severe nut allergy | 1 | 1 | 4,708 | 842 |
| **Rank 1** | **3/5** | **4/5** | | |
| **Top 3** | **5/5** | **4/5** | | |
| **Total** | | | **22,139** | **5,377** |
| **Mean per question** | | | **4,427.8** | **1,075.4** |

Sections returned 75.7% fewer characters and moved the correct Sunday hours from rank 3 to rank 1. For the laptop question, the section search retrieved `CAN I STAY AND WORK?`, `LOST PROPERTY`, and staff `CLOSING`. Those passages lacked the outlet locations. Whole-file retrieval returned `faq.txt` at rank 2, with sockets along the window bench and beside the secondhand books. Literal case-insensitive search for `battery` matched zero lines across the seven source files. [Literal search and corpus hashes](setup.txt) · [Interactive semantic query](interactive.txt)

For the allergy question, the whole `allergens.txt` file at rank 1 contained the shared pastry surface and lack of a trace-free guarantee. The section result `NUTS` also ranked first and retained both details. That section alone was 257 characters compared with 1,618 for the whole allergy file. [Allergy rankings and passages](evaluation.txt)

**Module 2 configuration** uses `documents`, cosine distance, multilingual E5 and K = 3 because top-three coverage was higher. Filename-keyed whole documents also support list and lookup. The fresh-process check reopened the persisted collection, returned `allergens.txt` first, read back a 384-dimensional vector with its source metadata and passage prefix, and confirmed byte-equivalent text for the original file after removing that prefix. [Persistence and lookup](persistence.txt)

## Terminal captures

- [Environment and original starter attempts](environment.txt) records the blocked original E5 download and the successful Docker image build with the session CA.
- [Setup and source verification](setup.txt) records the upstream revision, dependency lock and corpus checksums, the FP16 model checksums, and the literal search.
- [ChromaDB Step 1](step1.txt) shows seven files becoming 384-dimensional vectors and compares a query's Chroma distance with a manual cosine calculation.
- [Persistent index build](index.txt) shows `allergens.txt` loaded, embedded with the passage prefix and stored. [Fresh-process retrieval](persistence.txt) follows that record from the prefixed allergy question to cosine ranking and full-file readback.
- [Tests](tests.txt) records 15 passed and three blocked by HTTP 403 from Chroma's separate MiniLM download. This includes the original starter tests run with the verified local E5 model and one added section rebuild regression test.
- [Ollama smoke test](ollama.txt) records the blocked registry pull, verified model cache, successful generation, and the model's structured `get_opening_hours` call with `day` set to `Sunday`.

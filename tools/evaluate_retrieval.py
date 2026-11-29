"""Run the fixed Part A comparison or verify persistence from a new process."""

import argparse
from pathlib import Path

import chromadb

from server.config import CONFIG, SEARCH_COLLECTION, SECTION_COLLECTION, TOP_K, WHOLE_FILE_COLLECTION
from server.retrieval import DISTANCE, E5_DOCUMENT_PREFIX, E5_QUERY_PREFIX, open_collection, ranked_passages


# Verbatim questions from Complete-Plan.md and evidence checked in the originals.
QUESTIONS = (
    ("My laptop battery is nearly dead. Where should I sit?", "faq.txt",
     ("six sockets along the window bench", "two more beside the shelf of secondhand books")),
    ("How much is a flat white?", "menu_drinks.txt", ("Flat White - $4.00",)),
    ("When does the café close on Sunday?", "hours_access.txt", ("Sunday: 9:00 to 17:00",)),
    ("How long does a made-to-order sandwich take?", "menu_food.txt",
     ("Sandwiches are made to order and take about eight minutes",)),
    ("I have a severe nut allergy. Can the café guarantee the pastries are safe?", "allergens.txt",
     ("are handled on the same surface as the other pastries", "is free of traces", "we cannot promise")),
)
COLLECTIONS = (WHOLE_FILE_COLLECTION, SECTION_COLLECTION)


def supports_answer(passage: dict, source: str, phrases: tuple[str, ...]) -> bool:
    """Require the expected source and all answer-bearing wording in its text."""
    normalized = " ".join(passage["text"].split()).casefold()
    return passage["source"] == source and all(phrase.casefold() in normalized for phrase in phrases)


def literal_battery_search(paths: list[Path]) -> None:
    """Show case-insensitive literal matches against the original file text."""
    matches = []
    for path in paths:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "battery" in line.casefold():
                matches.append(f"{path.name}:{number}: {line}")
    print(f'Literal search for "battery" in {len(paths)} source files: {len(matches)} matching lines')
    for match in matches:
        print(match)


def print_hit(hit: dict) -> None:
    heading = f" | {hit['heading']}" if hit["heading"] else ""
    print(f"  [{hit['rank']}] {hit['source']}{heading} | id={hit['id']!r} | "
          f"distance={hit['distance']:.8f} | {len(hit['text'])} chars")


def evaluate() -> None:
    """Print all ranked text, sufficiency judgments and aggregate measurements."""
    paths = sorted(CONFIG["documents_path"].glob("*.txt"))
    model = CONFIG["embedding_model_path"] or f"{CONFIG['embedding_model']}@{CONFIG['embedding_revision']}"
    print(f"Part A | ChromaDB {chromadb.__version__} | {model} | {DISTANCE} | K={TOP_K}")
    print(f"Prefixes: {E5_DOCUMENT_PREFIX!r}, {E5_QUERY_PREFIX!r}")
    literal_battery_search(paths)

    totals = {}
    for name in COLLECTIONS:
        collection = open_collection(name)
        print(f"\n=== {collection.name} ({collection.count()} records) ===")
        rank_one, top_k, total_chars = 0, 0, 0
        for question, source, phrases in QUESTIONS:
            original = (CONFIG["documents_path"] / source).read_text(encoding="utf-8")
            if not supports_answer({"source": source, "text": original}, source, phrases):
                raise ValueError(f"Expected evidence is missing from {source}: {phrases}")

            print(f"\nQuestion: {question}")
            hits = ranked_passages(collection, question)
            evidence_ranks = []
            for hit in hits:
                print_hit(hit)
                sufficient = supports_answer(hit, source, phrases)
                if sufficient:
                    evidence_ranks.append(hit["rank"])
                print(f"  Sufficient evidence: {'yes' if sufficient else 'no'}")
                print("  --- returned text ---")
                print(hit["text"], end="" if hit["text"].endswith("\n") else "\n")
                print("  --- end returned text ---")

            chars = sum(len(hit["text"]) for hit in hits)
            print(f"Answer-bearing ranks: {evidence_ranks}; returned text: {chars} chars")
            rank_one += 1 in evidence_ranks
            top_k += bool(evidence_ranks)
            total_chars += chars
        totals[name] = (rank_one, top_k, total_chars)

    print("\n=== Summary ===")
    count = len(QUESTIONS)
    for name, (rank_one, top_k, chars) in totals.items():
        print(f"{name}: rank 1 {rank_one}/{count}; top {TOP_K} {top_k}/{count}; "
              f"{chars} chars total, {chars / count:.1f} mean chars/question")


def verify(name: str) -> None:
    """Read an existing collection, trace an allergy query and check filename lookup."""
    whole = open_collection(WHOLE_FILE_COLLECTION)
    documents = whole.get(include=["metadatas"])
    originals = sorted(path.name for path in CONFIG["documents_path"].glob("*.txt"))
    if len(originals) != 7 or sorted(documents["ids"]) != originals:
        raise ValueError("Expected the seven original filenames as whole-file IDs")
    print(f"Whole-file IDs ({len(originals)}): {', '.join(originals)}")

    collection = open_collection(name)
    print(f"Opened {collection.name} ({collection.count()} records) from {CONFIG['chroma_path']}")
    question, source, phrases = QUESTIONS[-1]
    print(f"Embedding {E5_QUERY_PREFIX + question!r}; ranking by {DISTANCE}, K={TOP_K}")
    hits = ranked_passages(collection, question)
    for hit in hits:
        print_hit(hit)
    evidence = next((hit for hit in hits if supports_answer(hit, source, phrases)), None)
    if evidence is None:
        raise ValueError(f"Allergy evidence is missing from top {TOP_K} in {name}")
    stored = collection.get(ids=[evidence["id"]], include=["documents", "embeddings", "metadatas"])
    print(f"Read back {stored['ids'][0]!r}: {len(stored['embeddings'][0])} dimensions, "
          f"metadata={stored['metadatas'][0]}, prefix={stored['documents'][0][:len(E5_DOCUMENT_PREFIX)]!r}")
    print(evidence["text"])

    filename = evidence["source"]
    record = whole.get(ids=[filename], include=["documents"])["documents"][0]
    original = (CONFIG["documents_path"] / filename).read_text(encoding="utf-8")
    if record != E5_DOCUMENT_PREFIX + original:
        raise ValueError(f"Stored whole file differs from {filename}")
    print(f"Whole-file lookup by returned source {filename!r} matches the original ({len(original)} chars)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("evaluate", help="compare whole-file and section retrieval at K=3")
    verify_parser = commands.add_parser("verify", help="reopen and verify a persistent collection")
    verify_parser.add_argument("--collection", choices=COLLECTIONS, default=SEARCH_COLLECTION)
    args = parser.parse_args()
    if args.command == "evaluate":
        evaluate()
    else:
        verify(args.collection)


if __name__ == "__main__":
    main()

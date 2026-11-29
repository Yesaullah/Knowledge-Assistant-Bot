"""
The indexer

Reads the text files and stores whole files or headed sections in ChromaDB.
Uses the multilingual embedding model intfloat/multilingual-e5-small.
"""

import re
from collections import Counter
from pathlib import Path

import chromadb
from server.config import CONFIG, SECTION_COLLECTION, WHOLE_FILE_COLLECTION
from server.retrieval import DISTANCE, E5_DOCUMENT_PREFIX, embedding_function

# The café corpus marks headings with an uppercase line between blank lines.
HEADING = re.compile(r"(?:\A|(?<=\n\n))([A-Z][A-Z0-9 &'?/,-]*)\n(?=\n)")


def load_text_files(documents_path: Path) -> list[dict[str, str]]:
    """
    Read every .txt file in the given folder.

    Returns:
        [{"filename": "xxx.txt", "content": "..."}, ...]
    """
    files = []

    for txt_file in sorted(documents_path.glob("*.txt")):
        content = txt_file.read_text(encoding="utf-8")
        files.append({
            "filename": txt_file.name,
            "content": content,
        })
        print(f"  read: {txt_file.name} ({len(content)} chars)")

    return files


def document_passages(filename: str, content: str, sections: bool) -> list[tuple[str, str, dict[str, str]]]:
    """Return record IDs, text and metadata for one source file."""
    headings = list(HEADING.finditer(content)) if sections else []
    if not headings:
        return [(filename, content, {"source": filename})]

    # Keep the document title and any introductory text with the first section.
    boundaries = [0, *(match.start() for match in headings[1:]), len(content)]
    occurrences = Counter()
    passages = []
    for heading, start, end in zip(headings, boundaries, boundaries[1:]):
        title = heading[1]
        occurrences[title] += 1
        record_id = f"{filename}::{title}::{occurrences[title]}"
        passages.append((record_id, content[start:end].rstrip("\n"), {"source": filename, "heading": title}))
    return passages


def index_documents(
    documents_path: Path,
    chroma_path: Path,
    collection_name: str = WHOLE_FILE_COLLECTION,
    *,
    sections: bool = False,
) -> int:
    """
    Index text files into a persistent ChromaDB collection.

    Args:
        documents_path: folder holding the .txt files
        chroma_path: where ChromaDB stores its data
        collection_name: name of the collection
        sections: split files on café section headings

    Returns:
        How many documents were indexed.
    """
    print("=== Indexing ===")
    print(f"Documents: {documents_path}")
    print(f"ChromaDB:  {chroma_path}")

    # 1. Read the files
    print("\n[1] Reading the text files")
    files = load_text_files(documents_path)
    print(f"  -> {len(files)} files read")

    if not files:
        print("Warning: no text files found")
        return 0

    # 2. Open ChromaDB in persistent mode
    print("\n[2] Opening ChromaDB")
    client = chromadb.PersistentClient(path=str(chroma_path))
    embed = embedding_function()

    # Drop any existing collection and start over. Adding an id that already
    # exists does not overwrite it, so rebuilding in place would not work.
    existing = [c.name for c in client.list_collections()]
    if collection_name in existing:
        client.delete_collection(collection_name)
        print(f"  dropped the existing collection '{collection_name}'")

    collection = client.create_collection(
        name=collection_name,
        embedding_function=embed,
        configuration={"hnsw": {"space": DISTANCE}},
    )
    print(f"  created collection '{collection_name}'")
    print(f"  embedding model: {embed.model_name} | distance: {DISTANCE}")

    # 3. Chroma passes the E5-prefixed passages to the embedding function on add.
    print(f"\n[3] Embedding with prefix {E5_DOCUMENT_PREFIX!r} and storing")
    records = [
        record for file in files
        for record in document_passages(file["filename"], file["content"], sections)
    ]
    ids, texts, metadatas = zip(*records)

    collection.add(
        ids=list(ids),
        documents=[E5_DOCUMENT_PREFIX + content for content in texts],
        metadatas=list(metadatas),
    )
    for record_id, content in zip(ids, texts):
        print(f"  {record_id}: {len(content)} chars")
    stored = collection.get(ids=[ids[0]], include=["embeddings", "metadatas"])
    print(f"  read back {stored['ids'][0]}: {len(stored['embeddings'][0])} dimensions, "
          f"metadata={stored['metadatas'][0]}")

    print(f"\n=== Done: {collection.count()} records indexed ===")
    return len(records)


def main() -> None:
    """Entry point for the rag-index command."""
    index_documents(
        documents_path=CONFIG["documents_path"],
        chroma_path=CONFIG["chroma_path"],
    )
    index_documents(
        documents_path=CONFIG["documents_path"],
        chroma_path=CONFIG["chroma_path"],
        collection_name=SECTION_COLLECTION,
        sections=True,
    )


# When run directly
if __name__ == "__main__":
    main()

"""
Shared fixtures and setup for the tests

Before any test runs, build a dedicated ChromaDB index.
"""

import pytest

# uv sync installs the project in editable mode, so server / client can be
# imported directly without touching sys.path.
from server.indexer import index_documents
from server.config import CONFIG


@pytest.fixture(scope="session", autouse=True)
def setup_test_database(tmp_path_factory: pytest.TempPathFactory):
    """Initialize the ChromaDB used by the tests"""
    chroma_path = tmp_path_factory.mktemp("chroma_db")
    documents_path = CONFIG["documents_path"]

    with pytest.MonkeyPatch.context() as patch:
        # Direct calls read CONFIG while the subprocess imports it from the environment.
        patch.setitem(CONFIG, "chroma_path", chroma_path)
        patch.setenv("RAG_CHROMA_PATH", str(chroma_path))
        print(f"\nInitializing test DB: building the index from {documents_path}")
        index_documents(
            documents_path=documents_path,
            chroma_path=chroma_path,
        )
        yield

import json
from pathlib import Path

import chromadb
from pypdf import PdfReader
from mcp.server.fastmcp import FastMCP

BASE = Path(__file__).parent
DOCS_DIR = BASE / "docs"
DB_PATH = BASE / "db"
MANIFEST = BASE / "ingested.json"   # remembers which files are already indexed
SUPPORTED = (".txt", ".md", ".pdf")

DOCS_DIR.mkdir(exist_ok=True)

mcp = FastMCP(
    "rag-server",
    instructions=(
        "This server gives access to the user's private document library. "
        "For any question that could be answered by the user's documents, "
        "call search_documents FIRST, answer only from the results, and cite "
        "the source file and page. If nothing relevant is found, say so."
    ),
)
client = chromadb.PersistentClient(path=str(DB_PATH))
collection = client.get_or_create_collection("docs")


def chunk(text, size=500, overlap=50):
    return [text[i:i + size] for i in range(0, len(text), size - overlap)]


def read_file(path: Path):
    """Return a list of (label, text) pairs."""
    if path.suffix.lower() == ".pdf":
        reader = PdfReader(str(path))
        return [(f"page {i + 1}", page.extract_text() or "")
                for i, page in enumerate(reader.pages)]
    return [("", path.read_text(encoding="utf-8", errors="ignore"))]


def load_manifest():
    try:
        return json.loads(MANIFEST.read_text())
    except Exception:
        return {}


def sync_docs():
    """Index new/changed files and remove deleted ones."""
    manifest = load_manifest()
    current = {
        f.name: f.stat().st_mtime
        for f in DOCS_DIR.iterdir()
        if f.is_file() and f.suffix.lower() in SUPPORTED
    }

    # Remove chunks of deleted or modified files
    for name in list(manifest):
        if name not in current or manifest[name] != current[name]:
            collection.delete(where={"file": name})
            manifest.pop(name)

    # Add new or modified files
    for name, mtime in current.items():
        if name in manifest:
            continue
        for label, text in read_file(DOCS_DIR / name):
            text = text.strip()
            if not text:
                continue
            chunks = chunk(text)
            collection.upsert(
                documents=chunks,
                ids=[f"{name}-{label}-{i}" for i in range(len(chunks))],
                metadatas=[{"source": f"{name} {label}".strip(), "file": name}] * len(chunks),
            )
        manifest[name] = mtime

    MANIFEST.write_text(json.dumps(manifest))


@mcp.tool()
def list_documents() -> str:
    """List the documents currently in the user's document library."""
    try:
        sync_docs()
        files = sorted(load_manifest())
        return "Documents in library:\n" + "\n".join(f"- {f}" for f in files) if files else "The library is empty."
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


@mcp.tool()
def search_documents(query: str, top_k: int = 4) -> str:
    """Search the user's uploaded document library (any PDF, text or markdown
    files in the docs folder: policies, notes, lecture slides, reports, etc.).
    The library changes over time, so call this tool FIRST for any factual or
    domain question that might be covered by the user's documents, before
    using general knowledge. Answer from the returned text and cite the source
    (file and page). If nothing relevant is returned, say so."""
    try:
        sync_docs()
        if collection.count() == 0:
            return "The library is empty. Add files to the docs folder."
        r = collection.query(
            query_texts=[query],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )
        docs, metas, dists = r["documents"][0], r["metadatas"][0], r["distances"][0]
        if not docs:
            return "No matching documents found."
        return "\n\n".join(
            f"[{m['source']}] (distance {d:.2f}) {t}" for t, m, d in zip(docs, metas, dists)
        )
    except Exception as e:
        return f"Search error: {type(e).__name__}: {e}"


if __name__ == "__main__":
    mcp.run()
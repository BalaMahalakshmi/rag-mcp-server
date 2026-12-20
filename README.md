# RAG MCP Server: Chat with Your Documents in Claude

A **Retrieval-Augmented Generation (RAG)** system built as a **Model Context Protocol (MCP) server**. Drop PDF, text, or Markdown files into a folder, and Claude answers questions from them with **file and page citations**. There is no manual ingestion step: the server indexes new, edited, and deleted files automatically.

## Features

- **RAG exposed as MCP tools**: Claude acts as the MCP client and decides when to search
- **Auto-sync**: new, changed, and deleted files in `docs/` are re-indexed on every query, with no restart or ingest script
- **Multi-format support**: `.pdf`, `.txt`, `.md`
- **Source citations**: every chunk carries its file name and PDF page number
- **Local vector store**: ChromaDB with persistent storage, running on your own machine
- **Graceful errors**: tools return readable error messages, so the model can explain failures instead of guessing
- **Works with** Claude Desktop, Claude Code, and the MCP Inspector

## Architecture

```mermaid
flowchart LR
    U[User question] --> C[Claude<br/>MCP client]
    C -->|calls search_documents| S[MCP Server<br/>rag_server.py]
    S -->|sync new / changed / deleted files| D[(docs folder<br/>PDF, TXT, MD)]
    S -->|embed + query| V[(ChromaDB<br/>vector store)]
    V -->|top-k chunks + sources| S
    S -->|chunks with citations| C
    C --> A[Grounded answer<br/>with file + page]
```

**Flow**

1. **Sync**: the server checks `docs/` and chunks and embeds any new or modified files (a small manifest tracks file modification times).
2. **Embed and store**: chunks are embedded with ChromaDB's default embedding model (all-MiniLM-L6-v2) and stored with source metadata.
3. **Retrieve**: the question is embedded and the top-k most similar chunks are returned.
4. **Generate**: Claude reads the chunks and answers, citing `file + page`.

## MCP Tools

| Tool | Description |
|---|---|
| `search_documents(query, top_k=4)` | Semantic search over the document library. Returns chunks with source labels and distance scores. |
| `list_documents()` | Lists the files currently indexed in the library. |

## Tech Stack

- Python 3.10+
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) (`FastMCP`, v1.x)
- [ChromaDB](https://www.trychroma.com/) for the vector database and embeddings
- [pypdf](https://pypi.org/project/pypdf/) for PDF text extraction
- Claude Desktop as the MCP client

## Project Structure

```
rag-mcp/
├── rag_server.py        # MCP server: tools, auto-sync, chunking, retrieval
├── docs/                # Put your PDF / TXT / MD files here
├── requirements.txt
├── README.md
└── .gitignore
```

`db/` (the vector store) and `ingested.json` (the file manifest) are created automatically on first run.

## Setup

### 1. Clone and create a virtual environment

```bash
git clone https://github.com/<your-username>/<repo-name>.git
cd <repo-name>
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

> The MCP SDK is pinned to `<2` because version 2.x renamed `FastMCP`.

### 3. Add your documents

Copy PDF, TXT, or MD files into the `docs/` folder.

### 4. Test with MCP Inspector

```bash
npx @modelcontextprotocol/inspector python rag_server.py
```

On Windows, use the full path to the venv Python so the Inspector uses your environment:

```powershell
npx @modelcontextprotocol/inspector .\.venv\Scripts\python.exe rag_server.py
```

Open the URL it prints, click **Connect**, then **Tools**, then **search_documents**, and run a query.

### 5. Connect to Claude Desktop

Open **Settings → Developer → Edit Config** and add (use absolute paths):

```json
{
  "mcpServers": {
    "rag-server": {
      "command": "C:\\path\\to\\project\\.venv\\Scripts\\python.exe",
      "args": ["C:\\path\\to\\project\\rag_server.py"]
    }
  }
}
```

On macOS or Linux, use `/path/to/project/.venv/bin/python`.

Fully quit and reopen Claude Desktop. `rag-server` should show **Running** under Settings → Developer.

### 6. Connect to Claude Code (alternative)

```bash
claude mcp add rag-server -- /path/to/project/.venv/bin/python /path/to/project/rag_server.py
```

## Usage

Ask Claude questions about your documents:

- *"List my documents."*
- *"How many sick leave days do employees get?"*
- *"Using the search_documents tool, what is the difference between supervised and unsupervised learning? Cite the page."*

Then add a new file to `docs/` and ask about it right away. No restart is needed.

## Design Notes

- **Agentic retrieval**: Claude decides when to call the tool, so the tool description and server instructions are written generically ("the user's document library") and name no files. New documents are therefore picked up without code changes.
- **Single writer**: only the server writes to the database, which avoids lock problems from a separate ingest script.
- **Chunking**: fixed-size character chunks (500 chars, 50 overlap), applied per PDF page so page citations stay accurate.

## Troubleshooting

| Problem | Fix |
|---|---|
| `No module named 'mcp.server.fastmcp'` | Install the 1.x SDK: `pip install "mcp[cli]<2"` |
| `DLL load failed ... chromadb_rust_bindings` (Windows) | Install the Microsoft Visual C++ Redistributable (x64), then restart VS Code and the terminal |
| Inspector shows `uv run ...` and fails | Run the Inspector with your venv Python path (see step 4) |
| `PORT IS IN USE` | An old Inspector is still running. Stop it, or kill the process on port 6274 |
| Claude answers without searching | Ask explicitly: "Search my documents: ..." |
| Database errors after changing files | Quit Claude Desktop, delete `db/` and `ingested.json`, and restart. The index rebuilds automatically |

## Limitations

- Scanned PDFs (images of pages) are not supported, because no OCR is included
- Images and charts inside PDFs are ignored (text only)
- Fixed-size chunking can split sentences, and retrieval returns top-k results with no relevance cutoff

## Future Improvements

- Hybrid search (keyword and vector) with a reranker
- Semantic or section-aware chunking
- Production embeddings (for example, Voyage AI)
- Distance threshold to drop weak matches
- Remote deployment over streamable HTTP with OAuth or API-key authentication
- Prompt-injection hardening, treating retrieved text as untrusted
- OCR support for scanned documents

## License

MIT
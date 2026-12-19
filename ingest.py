import os
import chromadb
from pypdf import PdfReader

client = chromadb.PersistentClient(path="./db")
collection = client.get_or_create_collection("docs")

def chunk(text, size=500, overlap=50):
    return [text[i:i+size] for i in range(0, len(text), size - overlap)]

def read_file(path):
    """Return a list of (label, text) pairs."""
    if path.lower().endswith(".pdf"):
        reader = PdfReader(path)
        return [(f"page {i+1}", page.extract_text() or "")
                for i, page in enumerate(reader.pages)]
    return [("", open(path, encoding="utf-8").read())]

for file in os.listdir("docs"):
    if not file.lower().endswith((".txt", ".pdf")):
        continue
    for label, text in read_file(os.path.join("docs", file)):
        text = text.strip()
        if not text:
            continue
        chunks = chunk(text)
        collection.upsert(
            documents=chunks,
            ids=[f"{file}-{label}-{i}" for i in range(len(chunks))],
            metadatas=[{"source": f"{file} {label}".strip()}] * len(chunks),
        )
        print(f"Added {file} {label}")

print("Ingestion done")
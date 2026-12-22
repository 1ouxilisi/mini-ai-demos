# Nimbus Knowledge Platform — Architecture Notes

## 1. What Nimbus is

Nimbus is an internal knowledge platform that indexes company documents and exposes them through a
single question-answering interface. It runs entirely inside the customer's network. No document
content leaves the deployment boundary, including during embedding and generation.

## 2. Ingestion pipeline

Documents arrive through one of three connectors: a watched filesystem folder, a Confluence space
sync, or an upload endpoint. Every document is normalised into a canonical record with four fields:
source path, content hash, extracted text, and a metadata block (owner, workspace, last modified).

Text extraction is format specific. Native PDFs use the embedded text layer. Scanned PDFs go through
OCR, and the OCR output is stored alongside the page number so that citations can point at a page
rather than at a document.

## 3. Chunking

Chunking is paragraph aware with a hard ceiling of 700 characters and an overlap of one paragraph.
The ceiling exists because the reranker degrades noticeably above roughly 900 characters, and the
overlap exists because user questions frequently span the boundary between two sections.

Tables are never split. If a table exceeds the ceiling it becomes its own chunk and is flagged
`layout=table`, which the retriever treats as a separate retrieval path.

## 4. Indexing and the reindex job

The reindex job runs every six hours. It does not rebuild the whole index. It reads the manifest of
content hashes, compares it with the hashes stored in the index, and rebuilds only the documents
whose hash has changed or whose source path no longer exists.

A document is skipped when its hash matches and its embedding model version matches the version
recorded in the index. Changing the embedding model therefore invalidates the entire index by
design, and the next reindex run rebuilds everything.

The job is idempotent. Killing it mid-run leaves the index in the previous consistent state,
because new chunks are written to a staging namespace and promoted in a single transaction.

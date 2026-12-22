# Nimbus Knowledge Platform — Data Handling FAQ

## 9. What data is stored where

Three stores exist. The object store holds the original uploaded files, byte for byte. The metadata
database holds paths, hashes, owners and workspace identifiers. The vector store holds chunk text
plus embeddings.

Deleting a document removes it from all three. Deletion is a soft delete for seven days, during
which the document is excluded from retrieval but still recoverable by a workspace administrator.
After seven days the bytes are removed in the next compaction cycle.

## 10. Workspace retention

A workspace that is deleted by its owner enters a pending-deletion state. It stays recoverable for
thirty days. After thirty days the workspace, its documents, its embeddings and its query logs are
deleted permanently.

An inactive workspace — one with no queries and no ingestion for twelve months — is flagged to the
owner but never deleted automatically. Automatic deletion of inactive workspaces was removed in
version 2.3 after several customers lost archives they still needed for audit purposes.

## 11. Query logs

Query logs contain the question, the retrieved chunk identifiers, the final answer and the latency.
They do not contain document text. Logs are retained for ninety days and are excluded from any
external analytics pipeline.

## 12. Access control

Access control is enforced at retrieval time, not at generation time. A user's workspace and role
are converted into a filter that is applied to the vector search itself, so a passage the user may
not read is never placed in the prompt. This is deliberate: filtering after generation would leave
the model with information it should not have had in the first place.

## 13. Known limitations

The platform does not read images embedded in documents beyond OCR text extraction. Charts and
diagrams are effectively invisible. Handwritten documents are indexed but answer quality on them is
poor and the interface labels them accordingly.

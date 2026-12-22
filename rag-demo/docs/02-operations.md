# Nimbus Knowledge Platform — Operations and Failure Modes

## 5. Retrieval

Retrieval is hybrid. A BM25 index handles exact terms, identifiers and error codes; a dense vector
index handles paraphrases and questions phrased in natural language. The two result lists are fused
with reciprocal rank fusion, and the top forty candidates go to a cross-encoder reranker.

The reranker is the expensive stage. It accounts for roughly 70 percent of retrieval latency, which
is why the candidate list is capped at forty. Raising the cap above forty improves hit rate by less
than one point in our evaluation set and roughly doubles latency.

## 6. Behaviour when the vector store is unreachable

If the vector store does not answer within 800 milliseconds, the query degrades to BM25 only. The
response is still returned, marked with `degraded=true`, and the interface shows a small notice:
"keyword search only". The system never returns an empty result set merely because one retrieval
path is down.

If both paths fail, the query fails closed with an explicit error rather than falling back to the
generation model without context. Answering from model memory is treated as a correctness bug, not
as graceful degradation.

## 7. Scanned documents

OCR quality is the single largest driver of answer quality differences across corpora. On native
PDFs the answer accuracy in our internal evaluation is 0.81; on scanned documents it drops to 0.54.
The dominant failure is not missing text but corrupted text: a scanned table becomes a string of
digits, and the retriever faithfully retrieves a passage that no longer means anything.

The mitigation is a per-document quality flag. Documents whose OCR confidence is below 0.75 are
indexed but marked `ocr=low`, and the interface warns when an answer cites one of them.

## 8. Evaluation

Every deployment ships with a forty-question evaluation set written by the customer, not by us. Two
metrics are tracked: hit rate at k=5 on the retrieval layer, and answer accuracy as judged by the
customer on a three-point scale.

Retrieval and generation are measured separately on purpose. When accuracy drops, the first
question is always whether the right passage was retrieved at all; if it was, the problem is in the
prompt or the model, and if it was not, no prompt change will fix it.

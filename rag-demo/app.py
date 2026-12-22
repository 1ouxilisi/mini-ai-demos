# -*- coding: utf-8 -*-
"""RAG demo：带引用的检索问答。

零依赖（Python 3.8+ 标准库）。默认离线模式：BM25 检索 + 抽取式作答。
设置 LLM_BASE / LLM_API_KEY / LLM_MODEL 后自动切换到生成式作答。

运行： python app.py   然后打开 http://127.0.0.1:8101
"""
import json
import math
import os
import re
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE = Path(__file__).resolve().parent
DOCS = BASE / "docs"
PORT = int(os.environ.get("PORT", "8101"))
TOKEN = re.compile(r"[a-z0-9]+")


def tokens(text):
    out = []
    for t in TOKEN.findall(text.lower()):
        if len(t) > 4 and t.endswith("s"):
            t = t[:-1]
        out.append(t)
    return out


def build_chunks():
    chunks = []
    for path in sorted(DOCS.glob("*")):
        if not path.is_file():
            continue
        raw = path.read_text(encoding="utf-8", errors="ignore")
        raw = re.sub(r"(?m)^#{1,6}\s.*$", "", raw)  # 标题不进正文，避免污染答案
        paras = [p.strip() for p in re.split(r"\n\s*\n", raw) if p.strip()]
        buf = ""
        for para in paras:
            if buf and len(buf) + len(para) > 700:
                chunks.append({"doc": path.name, "text": buf.strip()})
                buf = ""
            buf += para + "\n\n"
        if buf.strip():
            chunks.append({"doc": path.name, "text": buf.strip()})
    for idx, c in enumerate(chunks):
        c["id"] = idx
        c["tokens"] = tokens(c["text"])
    return chunks


CHUNKS = build_chunks()
N = max(len(CHUNKS), 1)
DF = {}
for c in CHUNKS:
    for t in set(c["tokens"]):
        DF[t] = DF.get(t, 0) + 1
AVG_LEN = (sum(len(c["tokens"]) for c in CHUNKS) / N) if CHUNKS else 1.0


def bm25(query, k1=1.5, b=0.75):
    qt = tokens(query)
    scored = []
    for c in CHUNKS:
        tf = {}
        for t in c["tokens"]:
            tf[t] = tf.get(t, 0) + 1
        score = 0.0
        for t in qt:
            if t not in DF:
                continue
            f = tf.get(t, 0)
            if not f:
                continue
            idf = math.log(1 + (N - DF[t] + 0.5) / (DF[t] + 0.5))
            score += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(c["tokens"]) / AVG_LEN))
        if score > 0:
            scored.append((score, c))
    scored.sort(key=lambda x: -x[0])
    return scored


def split_sentences(text):
    # 把段落内的硬换行还原成空格，否则句子会被切断
    flat = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", flat) if len(s.strip()) > 30]


def overlap(query, sentence):
    qt = set(tokens(query))
    return sum(1 for t in tokens(sentence) if t in qt)


def offline_answer(query, hits):
    candidates = []
    for rank, (_score, c) in enumerate(hits[:3], start=1):
        for sent in split_sentences(c["text"]):
            ov = overlap(query, sent)
            if ov >= 2:
                candidates.append((ov, rank, sent))
    candidates.sort(key=lambda x: (-x[0], x[1]))
    if not candidates:
        return "The corpus does not cover this question. (no passage above the retrieval threshold)"
    best = candidates[0][0]
    top = [c for c in candidates if c[0] >= max(2, best - 1)][:2]
    return " ".join("%s [%d]" % (sent, rank) for _ov, rank, sent in top)


def llm_answer(query, hits):
    base = os.environ.get("LLM_BASE")
    key = os.environ.get("LLM_API_KEY")
    model = os.environ.get("LLM_MODEL", "gpt-4o-mini")
    if not (base and key):
        return None
    context = "\n\n".join(
        "[%d] %s\n%s" % (i, c["doc"], c["text"][:1200])
        for i, (_s, c) in enumerate(hits[:4], start=1)
    )
    payload = {
        "model": model,
        "temperature": 0.1,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Answer only from the numbered context. Cite every claim with [n]. "
                    "If the context is insufficient, say so in one sentence."
                ),
            },
            {"role": "user", "content": "Context:\n%s\n\nQuestion: %s" % (context, query)},
        ],
    }
    req = urllib.request.Request(
        base.rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=40) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, KeyError, ValueError, TimeoutError):
        return None


def trim(text, limit=420):
    text = re.sub(r"\s+", " ", text)
    if len(text) <= limit:
        return text
    cut = text[:limit]
    return cut[: cut.rfind(" ")] + "…"


def search(query):
    hits = bm25(query)
    answer = llm_answer(query, hits)
    mode = "llm" if answer else "offline"
    if not answer:
        answer = offline_answer(query, hits)
    sources = [
        {
            "doc": c["doc"],
            "rank": i,
            "score": round(score, 2),
            "snippet": trim(c["text"]),
        }
        for i, (score, c) in enumerate(hits[:4], start=1)
    ]
    return {"query": query, "answer": answer, "mode": mode, "sources": sources, "chunks": len(CHUNKS)}


class Handler(BaseHTTPRequestHandler):
    server_version = "RAGDemo/1.0"

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            self._send(200, (BASE / "index.html").read_bytes(), "text/html; charset=utf-8")
            return
        if parsed.path == "/api/search":
            q = (parse_qs(parsed.query).get("q") or [""])[0].strip()
            if not q:
                self._send(400, json.dumps({"error": "empty query"}))
                return
            try:
                self._send(200, json.dumps(search(q), ensure_ascii=False))
            except Exception as exc:  # noqa: BLE001
                self._send(500, json.dumps({"error": repr(exc)}, ensure_ascii=False))
            return
        if parsed.path == "/api/stats":
            docs = sorted({c["doc"] for c in CHUNKS})
            self._send(200, json.dumps({"chunks": len(CHUNKS), "docs": docs}, ensure_ascii=False))
            return
        self._send(404, json.dumps({"error": "not found"}))


if __name__ == "__main__":
    print("RAG demo on http://127.0.0.1:%d  (%d chunks from %d files)" % (PORT, len(CHUNKS), len(list(DOCS.glob('*')))))
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()

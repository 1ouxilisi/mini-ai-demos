# -*- coding: utf-8 -*-
"""Inbox demo：分类 → 起草 → 审批 → 导出日报。零依赖。

运行： python app.py   然后打开 http://127.0.0.1:8103
"""
import json
import os
import re
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

BASE = Path(__file__).resolve().parent
INBOX = BASE / "inbox" / "emails.json"
OUTBOX = BASE / "outbox"
OUTBOX.mkdir(exist_ok=True)
PORT = int(os.environ.get("PORT", "8103"))

RULES = [
    ("noise", r"unsubscribe|newsletter|webinar|no-reply|digest"),
    ("complaint", r"third time|no one has replied|escalate|cancel the contract|refund|broken|angry|lawyer"),
    ("billing", r"invoice|renew|purchase order|po number|reissue"),
    ("lead", r"pricing|quote|demo|pilot|budget|evaluating|proposal"),
    ("question", r"\?|how do|does your|can we|support"),
]


def classify(subject, body):
    text = ("%s %s" % (subject, body)).lower()
    for label, pattern in RULES:
        if re.search(pattern, text):
            return label
    return "other"


def first_name(sender):
    name = sender.split("<")[0].strip()
    return name.split()[0] if name else "there"


def priority(label, body):
    if label == "complaint":
        return "high"
    if label == "lead":
        return "high" if re.search(r"budget|pilot|40 seats|200-person", body.lower()) else "normal"
    if label == "noise":
        return "low"
    return "normal"


def draft_for(item, label):
    name = first_name(item["from"])
    subject = item["subject"].lower()
    if label == "complaint":
        return (
            "Hi %s,\n\nYou are right, and I am sorry — two unanswered emails is not acceptable.\n\n"
            "I have pulled the incident and I am looking at the connector now. I will send you a status "
            "update within two hours and a fix or a workaround today, not tomorrow.\n\n"
            "If it helps, I can also join a short call this afternoon so your team hears it directly.\n\n"
            "— Hongxin"
        ) % name
    if label == "lead":
        return (
            "Hi %s,\n\nThanks for reaching out — happy to help with the evaluation.\n\n"
            "Two things that usually matter at your stage: the deployment runs entirely inside your network, "
            "and permissions are enforced at retrieval time, so nobody can be shown a document they are not "
            "allowed to read.\n\n"
            "I can put together pricing for the seat count you mentioned plus a January pilot plan. "
            "Would a 30-minute call this week work?\n\n— Hongxin"
        ) % name
    if label == "billing":
        return (
            "Hi %s,\n\nThanks for flagging this. I am checking the seat count on the contract against the invoice "
            "and will reissue it with the purchase order number on the PDF.\n\n"
            "You should have the corrected invoice within one business day.\n\n— Hongxin"
        ) % name
    if label == "question":
        return (
            "Hi %s,\n\nGood question. Short answer: %s\n\n"
            "If you tell me a little more about your setup, I can be more specific — and I am happy to jump on a "
            "short call if that is faster.\n\n— Hongxin"
        ) % (name, "yes, with one caveat that depends on your identity provider")
    if label == "noise":
        return ""
    return "Hi %s,\n\nThanks for the note — let me look into this and come back to you today.\n\n— Hongxin" % name


def scan():
    raw = json.loads(INBOX.read_text(encoding="utf-8"))
    items = []
    for mail in raw:
        label = classify(mail["subject"], mail["body"])
        items.append({
            "id": mail["id"],
            "from": mail["from"],
            "subject": mail["subject"],
            "received": mail["received"],
            "body": mail["body"],
            "label": label,
            "priority": priority(label, mail["body"]),
            "draft": draft_for(mail, label),
        })
    order = {"high": 0, "normal": 1, "low": 2}
    items.sort(key=lambda x: (order.get(x["priority"], 3), x["received"]))
    return items


def export(items):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    drafts_path = OUTBOX / ("drafts-%s.md" % stamp)
    lines = ["# Draft replies — %s" % datetime.now().strftime("%Y-%m-%d %H:%M"), ""]
    for it in items:
        if not it["draft"]:
            continue
        lines += ["## %s" % it["subject"], "", "To: %s" % it["from"], "", it["draft"], "", "---", ""]
    drafts_path.write_text("\n".join(lines), encoding="utf-8")

    counts = {}
    for it in items:
        counts[it["label"]] = counts.get(it["label"], 0) + 1
    digest = OUTBOX / "digest.md"
    top = [it for it in items if it["priority"] == "high"]
    digest.write_text("\n".join(
        ["# Inbox digest — %s" % datetime.now().strftime("%Y-%m-%d %H:%M"), ""]
        + ["- %s: %d" % (k, v) for k, v in sorted(counts.items())]
        + ["", "## Needs a human today", ""]
        + ["- **%s** — %s" % (it["from"].split("<")[0].strip(), it["subject"]) for it in top]
    ), encoding="utf-8")
    return [drafts_path.name, "digest.md"]


class Handler(BaseHTTPRequestHandler):
    server_version = "InboxDemo/1.0"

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
        if parsed.path == "/api/scan":
            self._send(200, json.dumps(scan(), ensure_ascii=False))
            return
        self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/export":
            files = export(scan())
            self._send(200, json.dumps({"files": files}, ensure_ascii=False))
            return
        self._send(404, json.dumps({"error": "not found"}))


if __name__ == "__main__":
    print("Inbox demo on http://127.0.0.1:%d" % PORT)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()

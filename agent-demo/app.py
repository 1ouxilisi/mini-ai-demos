# -*- coding: utf-8 -*-
"""Agent demo：研究 → 摘要 → 起草 → 人工审批 → 排期归档。

零依赖（Python 3.8+ 标准库）。三个工具全部是本地实现，不需要任何 API Key。
关键设计：任何"对外动作"（发邮件、建日程）都必须经过一次人工审批，approve 之前不落任何外部副作用。

运行： python app.py   然后打开 http://127.0.0.1:8102
"""
import json
import os
import re
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE = Path(__file__).resolve().parent
NOTES = BASE / "notes"
OUTBOX = BASE / "outbox"
OUTBOX.mkdir(exist_ok=True)
PORT = int(os.environ.get("PORT", "8102"))
TOKEN = re.compile(r"[a-z0-9]+")

STATE = {"status": "idle", "topic": "", "steps": [], "draft": "", "subject": "", "artifacts": [], "findings": []}


def tokens(text):
    out = []
    for t in TOKEN.findall(text.lower()):
        if len(t) > 4 and t.endswith("s"):
            t = t[:-1]
        out.append(t)
    return out


def paragraphs():
    items = []
    for path in sorted(NOTES.glob("*.md")):
        raw = re.sub(r"(?m)^#{1,6}\s.*$", "", path.read_text(encoding="utf-8", errors="ignore"))
        for para in [p.strip() for p in re.split(r"\n\s*\n", raw) if p.strip()]:
            items.append({"file": path.name, "text": para})
    return items


def search(query, k=3):
    qt = set(tokens(query))
    scored = []
    for item in paragraphs():
        ov = sum(1 for t in tokens(item["text"]) if t in qt)
        if ov:
            scored.append((ov, item))
    scored.sort(key=lambda x: -x[0])
    return scored[:k]


def sentences(text):
    flat = re.sub(r"\s+", " ", text)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", flat) if len(s.strip()) > 40]


def findings_from(hits, query, limit=3):
    qt = set(tokens(query))
    per_file = {}
    for _score, item in hits:
        best = None
        for sent in sentences(item["text"]):
            if len(sent) < 60:
                continue
            ov = sum(1 for t in tokens(sent) if t in qt)
            key = (ov, len(sent))
            if best is None or key > best[0]:
                best = (key, sent)
        if best and best[0][0] >= 1:
            per_file[item["file"]] = best[1]
    for _score, item in hits:  # 某个来源一条都不达标时，用该文件最长的一句兜底，保证覆盖面
        if item["file"] in per_file:
            continue
        cand = [s for s in sentences(item["text"]) if len(s) >= 60]
        if cand:
            per_file[item["file"]] = max(cand, key=len)
    return [{"text": text, "source": src} for src, text in list(per_file.items())[:limit]]


def step(name, detail):
    STATE["steps"].append({"name": name, "detail": detail, "at": datetime.now().strftime("%H:%M:%S")})


def run(topic):
    STATE.update({"status": "running", "topic": topic, "steps": [], "draft": "", "subject": "", "artifacts": [], "findings": []})

    t0 = time.time()
    hits = search(topic)
    step("Retrieve notes", "%d passages from %d files · %.0f ms" % (len(hits), len(list(NOTES.glob('*.md'))), (time.time() - t0) * 1000))

    if not hits:
        STATE["status"] = "empty"
        return

    findings = findings_from(hits, topic)
    STATE["findings"] = findings
    step("Extract findings", "%d findings, each traced to a source file" % len(findings))

    bullets = "\n".join("%d. %s  (source: %s)" % (i, f["text"], f["source"]) for i, f in enumerate(findings, 1))
    topic_title = topic.strip().rstrip("?.")
    subject = "Weekly briefing — %s" % topic_title[:80]
    draft = (
        "Hi,\n\n"
        "Here is the short version of what the notes say about %s.\n\n"
        "%s\n\n"
        "What I would do next: pick the second finding and test it on the next five churned accounts "
        "before changing anything in onboarding.\n\n"
        "I have held a 30-minute review slot for tomorrow morning — it only goes on the calendar once you approve this.\n\n"
        "— drafted by the agent"
    ) % (topic_title, bullets if bullets else "(no findings above threshold)")
    STATE["subject"] = subject
    STATE["draft"] = draft
    step("Draft email", "%d characters, waiting for a human" % len(draft))
    STATE["status"] = "awaiting_approval"


def approve():
    if STATE["status"] != "awaiting_approval":
        return False
    now = datetime.now()
    stamp = now.strftime("%Y%m%d-%H%M%S")
    mail_path = OUTBOX / ("email-%s.md" % stamp)
    mail_path.write_text("Subject: %s\n\n%s\n" % (STATE["subject"], STATE["draft"]), encoding="utf-8")
    step("Send email", "written to outbox/%s" % mail_path.name)

    start = (now + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    end = start + timedelta(minutes=30)
    ics = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//demo//agent//EN", "BEGIN:VEVENT",
        "UID:%s@demo" % stamp,
        "DTSTAMP:%sZ" % now.strftime("%Y%m%dT%H%M%S"),
        "DTSTART:%s" % start.strftime("%Y%m%dT%H%M%S"),
        "DTEND:%s" % end.strftime("%Y%m%dT%H%M%S"),
        "SUMMARY:Review — %s" % STATE["topic"][:60],
        "DESCRIPTION:Drafted by the agent, approved by a human.",
        "END:VEVENT", "END:VCALENDAR", "",
    ])
    ics_path = OUTBOX / ("review-%s.ics" % stamp)
    ics_path.write_text(ics, encoding="utf-8")
    step("Create calendar event", "tomorrow 10:00–10:30 · outbox/%s" % ics_path.name)

    log_path = OUTBOX / "run-log.txt"
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write("%s  topic=%s  findings=%d  approved=yes\n" % (now.isoformat(timespec="seconds"), STATE["topic"], len(STATE["findings"])))
    STATE["artifacts"] = [mail_path.name, ics_path.name, "run-log.txt"]
    STATE["status"] = "done"
    return True


def reject():
    if STATE["status"] != "awaiting_approval":
        return False
    step("Rejected by human", "nothing was sent, nothing was scheduled")
    STATE["status"] = "rejected"
    return True


class Handler(BaseHTTPRequestHandler):
    server_version = "AgentDemo/1.0"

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
        if parsed.path == "/api/state":
            self._send(200, json.dumps(STATE, ensure_ascii=False))
            return
        self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}") if length else {}
        if parsed.path == "/api/run":
            topic = (payload.get("topic") or "").strip()
            if not topic:
                self._send(400, json.dumps({"error": "empty topic"}))
                return
            run(topic)
            self._send(200, json.dumps(STATE, ensure_ascii=False))
            return
        if parsed.path == "/api/approve":
            ok = approve()
            self._send(200 if ok else 409, json.dumps(STATE, ensure_ascii=False))
            return
        if parsed.path == "/api/reject":
            ok = reject()
            self._send(200 if ok else 409, json.dumps(STATE, ensure_ascii=False))
            return
        self._send(404, json.dumps({"error": "not found"}))


if __name__ == "__main__":
    print("Agent demo on http://127.0.0.1:%d" % PORT)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()

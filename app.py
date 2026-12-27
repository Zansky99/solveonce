#!/usr/bin/env python3
"""SolveOnce server — Python stdlib only (http.server).

Run:  python3 app.py            # http://127.0.0.1:8765
Env:  PORT, MEKO_API_KEY (live Meko), DL_API_KEY (DeepSeek via dl.new),
      SOLVEONCE_DB, SOLVEONCE_LLM=off
"""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from solveonce.agents import SolveOnce
from solveonce.meko import get_backend, MEKO_TOOLS
from solveonce.metrics import estimate_tokens
from solveonce.seed import KB_DOCS

ROOT = os.path.dirname(os.path.abspath(__file__))
LOCK = threading.Lock()
BACKEND = get_backend()
ENGINE = SolveOnce(BACKEND)
ENGINE.seed()


def state():
    tickets = sorted(ENGINE.tickets.values(), key=lambda t: t.get("created", 0))
    kb_chars = sum(len(t) + len(c) for t, c in KB_DOCS)
    return {
        "summary": ENGINE.summary(),
        "tickets": tickets,
        "kb": {"docs": len(KB_DOCS), "chars": kb_chars,
               "tokens": estimate_tokens(ENGINE.baseline_text()),
               "titles": [t for t, _ in KB_DOCS]},
        "meko_tools": MEKO_TOOLS,
        "agents": [
            {"name": "Triage", "role": "Classify category, priority, route"},
            {"name": "Solver", "role": "context_search first — reuse or escalate"},
            {"name": "Researcher", "role": "Solve novel issues from the context slice"},
            {"name": "QA", "role": "Verify steps, citation, completeness"},
        ],
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode())
        except Exception:
            return {}

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            with open(os.path.join(ROOT, "static", "index.html"), "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/health":
            self._json({"ok": True, "backend": BACKEND.mode, "label": BACKEND.label,
                        "time": time.time()})
        elif path == "/api/state":
            self._json(state())
        elif path == "/api/metrics":
            self._json(ENGINE.summary())
        elif path == "/api/meko/status":
            self._json({"mode": BACKEND.mode, "label": BACKEND.label,
                        "tools": MEKO_TOOLS,
                        "live": BACKEND.mode == "meko-live"})
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        data = self._body()
        with LOCK:
            try:
                if path == "/api/reset":
                    ENGINE.seed(force=True)
                    self._json(state())
                elif path == "/api/demo/run":
                    order = ["TCK-1042", "TCK-1043", "TCK-1044", "TCK-1045", "TCK-1046"]
                    done = []
                    for tid in order:
                        if tid in ENGINE.tickets:
                            done.append(ENGINE.resolve(tid)["id"])
                    self._json({"resolved": done, **state()})
                elif path == "/api/tickets":
                    tid = data.get("id") or f"TCK-{1047 + len(ENGINE.tickets)}"
                    t = ENGINE.add_ticket({
                        "id": tid,
                        "customer": data.get("customer", "New Customer"),
                        "company": data.get("company", "—"),
                        "channel": data.get("channel", "email"),
                        "language": "en",
                        "subject": data.get("subject", "(no subject)"),
                        "body": data.get("body", ""),
                    })
                    if data.get("resolve", True):
                        t = ENGINE.resolve(tid)
                    self._json({"ticket": t, **state()})
                elif path.startswith("/api/tickets/") and path.endswith("/resolve"):
                    tid = path.split("/")[3]
                    if tid not in ENGINE.tickets:
                        self._json({"error": "ticket not found"}, 404)
                    else:
                        self._json({"ticket": ENGINE.resolve(tid), **state()})
                elif path == "/api/meko/verify":
                    if BACKEND.mode != "meko-live":
                        self._json({"live": False, "mode": BACKEND.mode,
                                    "message": "MEKO_API_KEY not set — local fallback active. "
                                               "Set the key and restart; no code change needed."})
                    else:
                        tools = BACKEND.list_tools()
                        probe = BACKEND.context_search("SAML SSO login", limit=3)
                        self._json({"live": True,
                                    "tools": [t.get("name") for t in tools],
                                    "probe": str(probe)[:1000]})
                else:
                    self._json({"error": "not found"}, 404)
            except Exception as e:
                self._json({"error": f"{type(e).__name__}: {e}"}, 500)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    print(f"SolveOnce on http://127.0.0.1:{port}  backend={BACKEND.mode} ({BACKEND.label})")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()

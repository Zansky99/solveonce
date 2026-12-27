"""Local fallback store — SQLite, mirrors Meko tool names 1:1.

IMPORTANT: this is a LOCAL FALLBACK for development/demo before a Meko API
key exists. It is NOT proof of live Meko usage. The UI and README label it
as such. Set MEKO_API_KEY and the identical agent code runs against live
Meko (see meko.py) with no changes.

Retrieval is TF-IDF cosine over knowledge + memory + conversation messages,
returning scored, sourced slices — the same contract context_search exposes.
"""
import json
import math
import os
import re
import sqlite3
import time
import uuid
from collections import Counter

STOP = set("the a an and or to of in on for with is are was were be been it this that "
           "i we you they our your their my me us them when after before not no yes "
           "can could should would do does did have has had at by from as if then than "
           "so but about into over under again once here there all any each".split())

def _tokens(text):
    return [t for t in re.findall(r"[a-z0-9][a-z0-9\-]{1,}", (text or "").lower())
            if t not in STOP]

def _id(prefix):
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


class LocalFallbackStore:
    mode = "local-fallback"
    label = "Local fallback (SQLite) — not live Meko"

    def __init__(self, db_path=None):
        self.db_path = db_path or os.environ.get(
            "SOLVEONCE_DB", os.path.join(os.path.dirname(__file__), "..", "data", "solveonce.db"))
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self.db = sqlite3.connect(self.db_path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self._schema()

    def _schema(self):
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS knowledge(id TEXT PRIMARY KEY, title TEXT, content TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS memory(id TEXT PRIMARY KEY, content TEXT, metadata TEXT,
                                          promoted INTEGER DEFAULT 0, created REAL);
        CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY, title TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY, conversation_id TEXT,
                                            role TEXT, content TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS artifacts(id TEXT PRIMARY KEY, name TEXT, content TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS datapacks(id TEXT PRIMARY KEY, name TEXT, description TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS token_usage(id TEXT PRIMARY KEY, tokens INTEGER, label TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS tickets(id TEXT PRIMARY KEY, data TEXT, created REAL);
        """)
        self.db.commit()

    def reset(self):
        for t in ("knowledge", "memory", "conversations", "messages", "artifacts",
                  "datapacks", "token_usage", "tickets"):
            self.db.execute(f"DELETE FROM {t}")
        self.db.commit()

    # -- retrieval core ---------------------------------------------------
    def _corpus(self):
        docs = []
        for r in self.db.execute("SELECT * FROM knowledge"):
            docs.append({"id": r["id"], "source": "knowledge", "title": r["title"],
                         "content": r["content"]})
        for r in self.db.execute("SELECT * FROM memory"):
            meta = json.loads(r["metadata"] or "{}")
            docs.append({"id": r["id"],
                         "source": "memory-promoted" if r["promoted"] else "memory",
                         "title": meta.get("title", "Shared memory"),
                         "content": r["content"], "metadata": meta})
        for r in self.db.execute("SELECT * FROM messages"):
            docs.append({"id": r["id"], "source": "conversation",
                         "title": f"Trace · {r['role']}", "content": r["content"]})
        return docs

    def _search(self, query, limit=5, sources=None):
        docs = [d for d in self._corpus() if not sources or d["source"] in sources]
        if not docs:
            return []
        q = Counter(_tokens(query))
        if not q:
            return []
        df = Counter()
        doc_tokens = []
        for d in docs:
            toks = Counter(_tokens(d["title"] + " " + d["content"]))
            doc_tokens.append(toks)
            for t in toks:
                df[t] += 1
        n = len(docs)
        def vec(counter):
            return {t: (1 + math.log(c)) * (math.log((n + 1) / (df[t] + 1)) + 1)
                    for t, c in counter.items()}
        qv = vec(q)
        qnorm = math.sqrt(sum(v * v for v in qv.values())) or 1.0
        scored = []
        for d, toks in zip(docs, doc_tokens):
            dv = vec(toks)
            dot = sum(qv[t] * dv.get(t, 0.0) for t in qv)
            dnorm = math.sqrt(sum(v * v for v in dv.values())) or 1.0
            score = dot / (qnorm * dnorm)
            # Promoted solutions are the most valuable context; raw trace
            # chatter the least. Weight sources accordingly.
            score *= {"memory-promoted": 1.5, "memory": 1.25,
                      "knowledge": 1.1, "conversation": 0.55}.get(d["source"], 1.0)
            if score > 0.02:
                scored.append({**d, "score": round(score, 4)})
        scored.sort(key=lambda x: -x["score"])
        return scored[:limit]

    # -- Meko-named tools --------------------------------------------------
    def context_search(self, query, limit=5):
        """One search across memory + knowledge + conversation (Meko contract)."""
        return {"results": self._search(query, limit)}

    def memory_add(self, content, metadata=None):
        mid = _id("mem")
        self.db.execute("INSERT INTO memory VALUES (?,?,?,?,?)",
                        (mid, content, json.dumps(metadata or {}), 0, time.time()))
        self.db.commit()
        return {"id": mid, "promoted": False}

    def memory_search(self, query, limit=5):
        return {"results": self._search(query, limit, sources=("memory", "memory-promoted"))}

    def memory_get_all(self):
        rows = self.db.execute("SELECT * FROM memory ORDER BY created").fetchall()
        return {"memories": [{"id": r["id"], "content": r["content"],
                              "metadata": json.loads(r["metadata"] or "{}"),
                              "promoted": bool(r["promoted"])} for r in rows]}

    def memory_promote(self, memory_id):
        cur = self.db.execute("UPDATE memory SET promoted=1 WHERE id=?", (memory_id,))
        self.db.commit()
        return {"id": memory_id, "promoted": cur.rowcount > 0}

    def knowledgebase_search(self, query, limit=5):
        return {"results": self._search(query, limit, sources=("knowledge",))}

    def knowledgebase_upload_document(self, title, content):
        kid = _id("kb")
        self.db.execute("INSERT INTO knowledge VALUES (?,?,?,?)",
                        (kid, title, content, time.time()))
        self.db.commit()
        return {"id": kid, "title": title}

    def conversation_create(self, title):
        cid = _id("conv")
        self.db.execute("INSERT INTO conversations VALUES (?,?,?)", (cid, title, time.time()))
        self.db.commit()
        return {"id": cid, "title": title}

    def conversation_add_message(self, conversation_id, role, content):
        mid = _id("msg")
        self.db.execute("INSERT INTO messages VALUES (?,?,?,?,?)",
                        (mid, conversation_id, role, content, time.time()))
        self.db.commit()
        return {"id": mid}

    def conversation_list(self):
        rows = self.db.execute("SELECT * FROM conversations ORDER BY created").fetchall()
        return {"conversations": [dict(r) for r in rows]}

    def datapack_create(self, name, description=""):
        did = _id("dp")
        self.db.execute("INSERT INTO datapacks VALUES (?,?,?,?)",
                        (did, name, description, time.time()))
        self.db.commit()
        return {"id": did, "name": name}

    def datapack_list(self):
        rows = self.db.execute("SELECT * FROM datapacks ORDER BY created").fetchall()
        return {"datapacks": [dict(r) for r in rows]}

    def datapack_describe(self, datapack_id):
        r = self.db.execute("SELECT * FROM datapacks WHERE id=?", (datapack_id,)).fetchone()
        return dict(r) if r else {"error": "not found"}

    def datapack_metrics(self, datapack_id):
        return {"datapack_id": datapack_id,
                "knowledge_docs": self.db.execute("SELECT COUNT(*) c FROM knowledge").fetchone()["c"],
                "memories": self.db.execute("SELECT COUNT(*) c FROM memory").fetchone()["c"],
                "promoted": self.db.execute(
                    "SELECT COUNT(*) c FROM memory WHERE promoted=1").fetchone()["c"]}

    def artifact_put(self, name, content):
        aid = _id("art")
        self.db.execute("INSERT INTO artifacts VALUES (?,?,?,?)",
                        (aid, name, content, time.time()))
        self.db.commit()
        return {"id": aid, "name": name}

    def artifact_get(self, artifact_id):
        r = self.db.execute("SELECT * FROM artifacts WHERE id=?", (artifact_id,)).fetchone()
        return dict(r) if r else {"error": "not found"}

    def track_token_usage(self, tokens, label=""):
        self.db.execute("INSERT INTO token_usage VALUES (?,?,?,?)",
                        (_id("tok"), int(tokens), label, time.time()))
        self.db.commit()
        total = self.db.execute("SELECT COALESCE(SUM(tokens),0) s FROM token_usage").fetchone()["s"]
        return {"tracked": int(tokens), "total": total}

    # -- SolveOnce ticket persistence (app state, not a Meko tool) --------
    def save_ticket(self, ticket):
        self.db.execute("INSERT OR REPLACE INTO tickets VALUES (?,?,?)",
                        (ticket["id"], json.dumps(ticket), ticket.get("created", time.time())))
        self.db.commit()

    def load_tickets(self):
        rows = self.db.execute("SELECT data FROM tickets ORDER BY created").fetchall()
        return [json.loads(r["data"]) for r in rows]

    def knowledge_stats(self):
        rows = self.db.execute("SELECT title, content FROM knowledge").fetchall()
        return {"docs": len(rows),
                "chars": sum(len(r["title"]) + len(r["content"]) for r in rows),
                "titles": [r["title"] for r in rows]}

    def full_knowledge_text(self):
        rows = self.db.execute("SELECT title, content FROM knowledge ORDER BY created").fetchall()
        return "\n\n".join(f"# {r['title']}\n{r['content']}" for r in rows)

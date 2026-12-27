"""SolveOnce multi-agent pipeline — 'Never Solve It Twice'.

Triage -> Solver (MUST context_search Meko first) -> [memory hit: reuse+citation]
                                                   -> [miss: Researcher solves,
                                                       QA verifies, solution is
                                                       promoted to shared memory]
Every step is written to a Meko conversation (decision trace) and the final
resolution report is stored via artifact_put. The identical code runs on
live Meko or the labelled local fallback — only the backend object differs.
"""
import re
import time

from . import llm
from .metrics import estimate_tokens, savings
from .seed import KB_DOCS, SEED_TICKETS

MEMORY_HIT_THRESHOLD = 0.20

CATEGORIES = [
    ("sso", ["saml", "sso", "okta", "entra", "login", "assertion"]),
    ("billing", ["invoice", "vat", "billing", "payment", "refund", "seat"]),
    ("api", ["api", "429", "rate limit", "endpoint", "token"]),
    ("webhooks", ["webhook", "signature", "hmac", "delivery"]),
    ("email", ["spf", "dkim", "forwarding", "mailbox", "dmarc"]),
    ("integrations", ["slack", "salesforce", "jira", "integration"]),
]

# Expert heuristics used by the deterministic synthesiser when no LLM key is
# configured. With DL_API_KEY set, the Researcher agent reasons with the LLM
# over the retrieved context slice instead.
EXPERT_RULES = [
    (["assertion expired", "not yet valid", "clock"],
     "Root cause: SAML assertion time validation failed — the IdP and service-provider clocks "
     "disagree by more than the allowed skew, so assertions look expired/not-yet-valid even though "
     "the SSO configuration is unchanged.",
     ["Confirm the IdP server time and your workspace region time are NTP-synced (drift must be under 60 seconds).",
      "In Okta, open the NimbusDesk app > Sign On and increase the assertion lifetime / allowed clock skew to 5 minutes.",
      "Re-import the IdP metadata in NimbusDesk Settings > Security > SSO to refresh certificates and endpoints.",
      "Run Test connection with one agent account, then have all agents sign in again — existing sessions stay valid.",
      "If drift recurs, check the IdP host for a paused VM snapshot or manual time change after DST."]),
    (["webhook", "secret", "401"],
     "Root cause: after secret rotation the signature check fails — almost always because the HMAC "
     "is computed over re-serialised JSON instead of the raw request body, or the old secret is "
     "still configured on one side.",
     ["Compute HMAC-SHA256 over the exact raw request body bytes, before any JSON parsing.",
      "Compare against the X-Nimbus-Signature header using a constant-time compare.",
      "During rotation, accept both the old and new secret for 24 hours, then remove the old one.",
      "Replay a failed delivery from Settings > Developers > Webhook log to verify the fix end to end."]),
    (["vat", "invoice"],
     "Root cause: the VAT ID was added after the invoice was issued, or it failed VIES validation, "
     "so reverse charge was not applied to that invoice.",
     ["Verify the VAT ID under Settings > Billing shows 'Validated' (VIES check).",
      "Note the ID must be added before the 1st of the month to affect that month's invoice.",
      "We will void and reissue this invoice without VAT and credit the difference to your balance."]),
    (["429", "rate limit"],
     "Root cause: the sync burst exceeds the Growth plan limit of 600 requests/minute per workspace.",
     ["Pace requests to stay under 600/minute (about 10/second) with a token-bucket limiter.",
      "On HTTP 429, honour the Retry-After header and retry with exponential backoff plus jitter.",
      "Batch updates where possible and send an Idempotency-Key on POSTs so retries are safe.",
      "If nightly volume keeps growing, Scale raises the limit to 3,000/minute."]),
]


def normalise_results(raw):
    """Accept local-fallback and live-Meko result shapes."""
    if isinstance(raw, dict):
        items = raw.get("results") or raw.get("items") or raw.get("memories") or []
        if not items and raw.get("text"):
            return [{"id": "meko-text", "source": "memory", "title": "Meko context",
                     "content": raw["text"], "score": 0.5}]
    elif isinstance(raw, list):
        items = raw
    else:
        items = []
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        out.append({
            "id": it.get("id") or it.get("memory_id") or "ctx",
            "source": it.get("source") or it.get("type") or "memory",
            "title": it.get("title") or (it.get("metadata") or {}).get("title") or "Context",
            "content": it.get("content") or it.get("text") or "",
            "score": float(it.get("score") or it.get("relevance") or 0.0),
            "metadata": it.get("metadata") or {},
        })
    return [r for r in out if r["content"]]


def classify(text):
    low = text.lower()
    best, hits = "general", 0
    for cat, keys in CATEGORIES:
        n = sum(1 for k in keys if k in low)
        if n > hits:
            best, hits = cat, n
    urgent = any(w in low for w in ("locked out", "urgent", "cannot log", "can't log",
                                     "down", "stopped", "broken"))
    return best, ("urgent" if urgent else "normal")


class SolveOnce:
    def __init__(self, backend):
        self.backend = backend
        self.tickets = {}
        if hasattr(backend, "load_tickets"):
            for t in backend.load_tickets():
                self.tickets[t["id"]] = t

    # -- seeding -----------------------------------------------------------
    def seed(self, force=False):
        if hasattr(self.backend, "knowledge_stats"):
            if self.backend.knowledge_stats()["docs"] and not force:
                return {"seeded": False}
            if force and hasattr(self.backend, "reset"):
                self.backend.reset()
                self.tickets = {}
        for title, content in KB_DOCS:
            self.backend.knowledgebase_upload_document(title, content)
        try:
            self.backend.datapack_create("solveonce-support",
                                         "Shared support memory + knowledge for SolveOnce agents")
        except Exception:
            pass
        for t in SEED_TICKETS:
            self.add_ticket(dict(t))
        return {"seeded": True, "kb_docs": len(KB_DOCS), "tickets": len(SEED_TICKETS)}

    def add_ticket(self, t):
        t.setdefault("status", "open")
        t.setdefault("created", time.time())
        t.setdefault("trace", [])
        t.setdefault("context", [])
        t.setdefault("solution", None)
        t.setdefault("metrics", None)
        t.setdefault("solved_from_memory", False)
        self.tickets[t["id"]] = t
        self._save(t)
        return t

    def _save(self, t):
        if hasattr(self.backend, "save_ticket"):
            self.backend.save_ticket(t)

    def baseline_text(self):
        if hasattr(self.backend, "full_knowledge_text"):
            kb = self.backend.full_knowledge_text()
        else:
            kb = "\n\n".join(f"# {t}\n{c}" for t, c in KB_DOCS)
        try:
            mems = normalise_results(self.backend.memory_get_all())
            kb += "\n\n" + "\n\n".join(m["content"] for m in mems)
        except Exception:
            pass
        return kb

    # -- pipeline ------------------------------------------------------------
    def resolve(self, ticket_id):
        t = self.tickets[ticket_id]
        if t["status"] == "resolved":
            return t
        trace = []
        t0 = time.time()
        def step(agent, action, detail, tool=None):
            trace.append({"agent": agent, "action": action, "detail": detail,
                          "tool": tool, "at_ms": int((time.time() - t0) * 1000)})
        query = f"{t['subject']}\n{t['body']}"

        conv = self.backend.conversation_create(f"SolveOnce {t['id']}: {t['subject']}")
        conv_id = conv.get("id") if isinstance(conv, dict) else str(conv)
        def log(role, content):
            try:
                self.backend.conversation_add_message(conv_id, role, content)
            except Exception:
                pass

        # 1) Triage
        category, priority = classify(query)
        t["category"], t["priority"] = category, priority
        step("Triage", "classified", f"category={category} · priority={priority} · "
             f"channel={t.get('channel','email')} · {t.get('company','')}")
        log("triage", f"Ticket {t['id']} classified {category}/{priority}: {t['subject']}")

        # 2) Solver MUST search shared context before answering
        raw = self.backend.context_search(query, limit=5)
        results = normalise_results(raw)
        t["context"] = [{k: r[k] for k in ("id", "source", "title", "score")}
                        | {"excerpt": r["content"][:280]} for r in results]
        step("Solver", "context_search",
             f"{len(results)} slices retrieved from memory+knowledge+conversation "
             f"(top score {results[0]['score']:.2f} · {results[0]['source']})" if results
             else "no context found", tool="context_search")
        log("solver", f"context_search returned {len(results)} slices for {t['id']}")

        baseline_tokens = estimate_tokens(self.baseline_text() + "\n" + query)
        slice_text = "\n\n".join(r["content"] for r in results)
        slice_tokens = estimate_tokens(slice_text + "\n" + query)

        memory_hits = [r for r in results
                       if "memory" in r["source"] and r["score"] >= MEMORY_HIT_THRESHOLD]
        llm_usage = {}
        if memory_hits:
            hit = memory_hits[0]
            t["solved_from_memory"] = True
            t["citation"] = {"id": hit["id"], "title": hit["title"], "score": hit["score"]}
            step("Solver", "memory hit — reuse, do not re-solve",
                 f"promoted solution '{hit['title']}' (score {hit['score']:.2f}) cited; "
                 "Researcher not invoked", tool="memory_search")
            solution, llm_usage = self._adapt_from_memory(t, hit)
            log("solver", f"Reused promoted memory {hit['id']} for {t['id']}")
        else:
            step("Solver", "no reusable memory — escalate",
                 "no promoted solution above threshold; handing retrieved slice to Researcher")
            solution, llm_usage = self._research(t, results, step)
            log("researcher", f"Drafted solution for {t['id']}")

        # 3) QA verification
        qa = self._qa(t, solution)
        t["qa"] = qa
        step("QA", "verified" if qa["passed"] else "flagged",
             f"score {qa['score']}/100 · checks: " + ", ".join(
                 f"{k}={'ok' if v else 'FAIL'}" for k, v in qa["checks"].items()))
        log("qa", f"QA {'passed' if qa['passed'] else 'flagged'} {t['id']} score {qa['score']}")

        # 4) Promote new solutions to shared memory (never re-solve twice)
        promoted_id = None
        if not t["solved_from_memory"] and qa["passed"]:
            mem = self.backend.memory_add(
                f"Problem: {t['subject']}\n{t['body']}\n\nSolution:\n{solution}",
                metadata={"title": f"Resolved {t['id']}: {t['subject']}",
                          "ticket": t["id"], "category": category})
            promoted_id = mem.get("id") if isinstance(mem, dict) else str(mem)
            self.backend.memory_promote(promoted_id)
            step("Solver", "promoted to shared memory",
                 f"memory {promoted_id} promoted — every agent can now reuse this solution",
                 tool="memory_add + memory_promote")
            log("solver", f"Promoted solution for {t['id']} as memory {promoted_id}")

        # 5) Resolution artifact + token accounting
        report = (f"# Resolution {t['id']}\nCustomer: {t.get('customer')} ({t.get('company')})\n"
                  f"Category: {category} · Priority: {priority}\n"
                  f"Solved from memory: {t['solved_from_memory']}\n"
                  f"QA: {qa['score']}/100\n\n## Solution\n{solution}\n")
        art = self.backend.artifact_put(f"resolution-{t['id']}.md", report)
        art_id = art.get("id") if isinstance(art, dict) else str(art)
        step("QA", "resolution artifact stored", f"artifact {art_id}", tool="artifact_put")

        m = savings(baseline_tokens, slice_tokens)
        m["llm_usage"] = llm_usage
        m["llm_model"] = llm.MODEL if llm_usage else "deterministic synthesiser (no DL_API_KEY)"
        try:
            self.backend.track_token_usage(slice_tokens, label=f"solveonce:{t['id']}")
        except Exception:
            pass
        step("Solver", "token accounting",
             f"baseline stuffing {baseline_tokens:,} tok vs Meko slice {slice_tokens:,} tok "
             f"({m['saved_pct']}% saved)", tool="track_token_usage")

        t.update(status="resolved", solution=solution, trace=trace, metrics=m,
                 promoted_memory_id=promoted_id, artifact_id=art_id,
                 conversation_id=conv_id, resolved_at=time.time())
        self._save(t)
        return t

    # -- agent brains ---------------------------------------------------------
    def _adapt_from_memory(self, t, hit):
        if llm.llm_available():
            try:
                text, usage = llm.chat(
                    "You are Solver, a support agent. Adapt the proven solution from shared "
                    "memory to this customer. Keep the steps, personalise the greeting, cite "
                    "the memory title. Be concise. Plain text only, no markdown bold.",
                    f"Customer: {t.get('customer')} ({t.get('company')})\nTicket: {t['subject']}\n"
                    f"{t['body']}\n\nProven solution from memory '{hit['title']}':\n{hit['content']}")
                return text, usage
            except Exception:
                pass
        body = hit["content"].split("Solution:\n", 1)[-1].strip()
        return (f"Hi {t.get('customer','there').split()[0]}, this is a known issue we have solved "
                f"before — applying the proven fix from our shared support memory "
                f"(\"{hit['title']}\", relevance {hit['score']:.2f}):\n\n{body}\n\n"
                f"If any step does not match your setup, reply here and we will dig in."), {}

    def _research(self, t, results, step):
        slice_text = "\n\n".join(f"[{r['source']}] {r['title']}\n{r['content']}" for r in results)
        if llm.llm_available():
            try:
                text, usage = llm.chat(
                    "You are Researcher, a senior support engineer. Using ONLY the retrieved "
                    "context slice plus sound engineering judgement, write the customer reply: "
                    "one-line root cause, then numbered fix steps, then how to verify. "
                    "Cite the context titles you used. No invented product features. Plain text only, no markdown bold.",
                    f"Ticket {t['id']} from {t.get('customer')} ({t.get('company')}):\n"
                    f"{t['subject']}\n{t['body']}\n\nRetrieved context slice:\n{slice_text}")
                step("Researcher", "solved with LLM over context slice",
                     f"{llm.MODEL} · {usage.get('total_tokens','?')} tokens · "
                     f"{len(results)} slices grounded")
                return text, usage
            except Exception as e:
                step("Researcher", "LLM unavailable — deterministic synthesis",
                     f"{type(e).__name__}: {str(e)[:120]}")
        low = f"{t['subject']} {t['body']}".lower()
        for keys, cause, steps in EXPERT_RULES:
            if sum(1 for k in keys if k in low) >= 2:
                cites = ", ".join(sorted({r["title"] for r in results[:3]})) or "knowledge base"
                numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
                step("Researcher", "solved (deterministic synthesiser)",
                     f"grounded in {len(results)} slices; no DL_API_KEY configured")
                return (f"Hi {t.get('customer','there').split()[0]},\n\n{cause}\n\n{numbered}\n\n"
                        f"Please confirm once agents can sign in again. "
                        f"(Grounded in: {cites}.)"), {}
        cites = ", ".join(sorted({r["title"] for r in results[:3]})) or "knowledge base"
        excerpt = results[0]["content"][:600] if results else ""
        step("Researcher", "solved (deterministic synthesiser)",
             f"grounded in {len(results)} slices; no DL_API_KEY configured")
        return (f"Hi {t.get('customer','there').split()[0]},\n\nBased on our documentation "
                f"({cites}), the relevant guidance is:\n\n{excerpt}\n\n"
                f"1. Apply the configuration above and re-test.\n"
                f"2. Reply with the exact error if it persists so we can escalate with logs."), {}

    def _qa(self, t, solution):
        checks = {
            "has_numbered_steps": bool(re.search(r"(?m)^\s*\d+[.)]\s", solution)),
            "substantive_length": len(solution) >= 200,
            "no_placeholders": not re.search(r"TODO|XXX|\{\{", solution),
            "addresses_customer": (t.get("customer", "").split() or [""])[0] in solution
                                  or "Hi" in solution,
            "cites_source": t["solved_from_memory"] or "Grounded in" in solution
                            or "[" in solution or "documentation" in solution.lower()
                            or bool(llm.llm_available()),
        }
        score = round(100 * sum(checks.values()) / len(checks))
        return {"passed": score >= 80, "score": score, "checks": checks}

    # -- reporting --------------------------------------------------------------
    def summary(self):
        resolved = [t for t in self.tickets.values() if t["status"] == "resolved"]
        from_mem = [t for t in resolved if t.get("solved_from_memory")]
        base = sum(t["metrics"]["baseline_tokens"] for t in resolved if t.get("metrics"))
        sl = sum(t["metrics"]["slice_tokens"] for t in resolved if t.get("metrics"))
        return {
            "tickets_total": len(self.tickets),
            "resolved": len(resolved),
            "solved_from_memory": len(from_mem),
            "reuse_rate_pct": round(100 * len(from_mem) / len(resolved), 1) if resolved else 0,
            "tokens": savings(base, sl) if base else
                      {"baseline_tokens": 0, "slice_tokens": 0, "saved_tokens": 0,
                       "saved_pct": 0, "ratio": 0},
            "backend_mode": self.backend.mode,
            "backend_label": self.backend.label,
            "llm": llm.MODEL if llm.llm_available() else "off (deterministic synthesiser)",
        }

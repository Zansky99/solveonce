# SolveOnce — Never Solve It Twice

**ContextCon · Theme 02 Agentic Support · HackerEarth × Yugabyte/Meko**

A global multi-agent support desk built on one rule: **no agent ever solves the
same problem twice.** Every ticket is searched against shared Meko context
(memory + knowledge + conversation) *before* anyone answers. If a proven
solution exists, it is reused with a citation. If not, a Researcher agent
solves it, QA verifies it, and the solution is **promoted to shared Meko
memory** — so the next customer, in any country, on any channel, gets the
answer instantly and at a fraction of the token cost.

![SolveOnce dashboard](docs/screenshots/dashboard.png)

## The problem

Support teams re-solve identical issues forever. Agent A in Berlin fixes an
Okta SAML clock-skew outage on Monday; Agent B in Santiago re-derives the same
fix on Tuesday; an AI agent re-derives it again on Wednesday — each time
stuffing the entire knowledge base into a prompt (expensive, slow, and still
inconsistent). Knowledge lives in heads and closed tickets, not in a shared,
searchable, agent-native memory.

## How SolveOnce works

```
Ticket ──► Triage ──► Solver ──context_search──► Meko (memory+knowledge+conversation)
                        │                              │
                        │◄── promoted solution? ───────┘
                        ├─ YES ─► reuse + cite ─► QA ─► resolved (★ from memory)
                        └─ NO ──► Researcher solves from the retrieved slice
                                  ─► QA verifies ─► memory_add + memory_promote
                                  ─► resolved, and never solved from scratch again
        Every step ─► conversation_create/add_message (decision trace)
        Resolution ─► artifact_put (report) · track_token_usage (economics)
```

Four agents, one shared brain:

| Agent | Job |
|---|---|
| **Triage** | Classify category/priority, route by channel & region |
| **Solver** | **Must** `context_search` Meko before answering; reuse + cite, or escalate |
| **Researcher** | Solve novel issues grounded only in the retrieved context slice (LLM) |
| **QA** | Verify numbered steps, citation, completeness, no placeholders |

## How Meko is used

| Meko tool | Where in SolveOnce |
|---|---|
| `context_search` | Solver's mandatory first step — one search across memory, knowledge and conversation |
| `memory_add` + `memory_promote` | New verified solutions become shared, reusable team memory |
| `memory_search` / `memory_get_all` | Reuse detection and baseline accounting |
| `knowledgebase_upload_document` / `knowledgebase_search` | 50-doc global SaaS knowledge base seeding & retrieval |
| `conversation_create` / `conversation_add_message` | Full decision trace per ticket, auditable by humans and agents |
| `artifact_put` | Resolution report per ticket |
| `datapack_create` | `solveonce-support` datapack for the shared support context |
| `track_token_usage` | Per-ticket token economics |

Meko is reached over its **streamable-HTTP MCP endpoint**
(`https://mcp.mekodata.ai/mcp`, JSON-RPC 2.0, `Authorization: Bearer
mko_tkn_…`, session header honoured, JSON + SSE responses parsed) — see
[`solveonce/meko.py`](solveonce/meko.py).

> **Live-verified on Meko (27 Dec 2026):** connected to
> `https://mcp.mekodata.ai/mcp` — **49 tools** listed, datapack
> `meko_default_datapack` (owner grant) confirmed, a verified SAML resolution
> written with `memory_add` and retrieved by `context_search` (similarity
> 0.73) with Meko reporting **9,800 of 10,000 tokens saved** on that probe.
> Out of the box (no key) SolveOnce runs on a clearly-labelled local SQLite
> fallback mirroring the exact Meko tool names; set `MEKO_API_KEY` and the
> identical agent code runs live with zero code changes. Verify with
> `python3 scripts/verify_meko.py`.

## Measured results (seed scenario, this repo)

50-document knowledge base, 5 global tickets (Berlin, Santiago, Bengaluru,
Munich, Tokyo). Ticket 1 (Okta SAML assertion expired) is solved from scratch
and promoted; ticket 2 (same issue, different customer and continent) is
answered **from memory** — Researcher never invoked.

| Ticket | Outcome | Baseline stuffing | Meko slice | Saved |
|---|---|---:|---:|---:|
| TCK-1042 Berlin SSO | solved + promoted | 5,160 tok | 774 tok | 85.0% |
| TCK-1043 Santiago SSO | ★ from memory | 5,464 tok | 830 tok | 84.8% |
| TCK-1044 Bengaluru webhooks | solved + promoted | 5,467 tok | 626 tok | 88.5% |
| TCK-1045 Munich billing | solved + promoted | 5,713 tok | 490 tok | 91.4% |
| TCK-1046 Tokyo API | solved + promoted | 5,914 tok | 458 tok | 92.3% |
| **Total** | **5/5 resolved, QA 100/100** | | | **24,540 tok · 88.5% · 8.7× compression** |

Baseline = the exact string of the full knowledge base + all promoted memory
+ ticket that a context-stuffing agent would send. Slice = the exact retrieved
context + ticket SolveOnce actually sends. Estimator: ~4 chars/token, applied
identically to both (`solveonce/metrics.py`). Reproduce: `python3 scripts/demo.py`.

The savings grow with the knowledge base and with reuse: every promoted
solution makes the next similar ticket cheaper *and* faster, while the
stuffing baseline only ever gets bigger.

## Quick start

```bash
python3 app.py                 # http://127.0.0.1:8765  (Python 3 stdlib only)
```

Then click **Run demo scenario**, open TCK-1043 to see the ★ solved-from-memory
resolution, its citation, decision trace and token chart. Submit the pre-filled
third SSO ticket (Innsbruck) to watch it reuse memory live.

### Live Meko + LLM

```bash
export MEKO_API_KEY=mko_tkn_...        # Meko Settings > API Keys (free: 1,000 context searches)
python3 scripts/verify_meko.py         # list tools + context_search probe
export DL_API_KEY=...                  # DeepSeek via dl.new (optional but recommended)
python3 app.py
```

Without `DL_API_KEY`, agents use a deterministic synthesiser and label it in
the UI/trace — never silently. Model: `deepseek/deepseek-v4.1-flash-1214`
(reasoning model; `max_tokens ≥ 1500`).

### Tests

```bash
python3 tests/test_solveonce.py        # 9 tests, no dependencies (pytest-compatible)
```

Covers token metrics, classification, SSE parsing, the Meko tool surface,
fallback tool parity, scored retrieval, and the end-to-end solve-once promise
(ticket 2 hits memory, Researcher not invoked, >50% token saving, third
customer also reuses).

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Demo video script:
[docs/DEMO-SCRIPT.md](docs/DEMO-SCRIPT.md).

```
app.py                  stdlib HTTP server + JSON API
solveonce/agents.py     Triage / Solver / Researcher / QA pipeline
solveonce/meko.py       real Meko MCP client (streamable HTTP, JSON-RPC, SSE)
solveonce/store.py      labelled local fallback (SQLite, TF-IDF, same tool names)
solveonce/llm.py        DeepSeek via dl.new (env key, reasoning-safe tokens)
solveonce/seed.py       50-doc global KB + 5 seed tickets
solveonce/metrics.py    reproducible token accounting
static/index.html       product dashboard (queue, agents, context, trace, tokens)
tests/  scripts/  docs/
```

## API

`GET /api/state` · `GET /api/health` · `GET /api/metrics` ·
`GET /api/meko/status` · `POST /api/demo/run` · `POST /api/reset` ·
`POST /api/tickets` · `POST /api/tickets/<id>/resolve` · `POST /api/meko/verify`

## License

MIT — see [LICENSE](LICENSE).

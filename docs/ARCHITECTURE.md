# SolveOnce Architecture

## Principle

Shared context is the product. Agents are replaceable; the promoted memory
they collectively build in Meko is the asset. Every design choice enforces
"search before you solve, promote after you solve."

## Components

```
┌─────────────┐   HTTP/JSON   ┌──────────────────────────────────────────┐
│  Dashboard  │◄─────────────►│  app.py (stdlib http.server)             │
│ queue/agents│               │  /api/state /api/demo/run /api/tickets   │
│ context/    │               └───────────────┬──────────────────────────┘
│ trace/tokens│                               │
└─────────────┘               ┌───────────────▼──────────────────────────┐
                              │  agents.py — SolveOnce pipeline          │
                              │  Triage → Solver → Researcher → QA       │
                              └──────┬───────────────────────┬───────────┘
                          context    │                       │  reasoning
                     ┌───────────────▼──────────┐  ┌─────────▼─────────────┐
                     │ Backend (one interface)  │  │ llm.py                │
                     │ ├─ MekoMCPClient (live)  │  │ DeepSeek via dl.new   │
                     │ └─ LocalFallbackStore    │  │ max_tokens ≥ 1500     │
                     │    (SQLite, labelled)    │  └───────────────────────┘
                     └──────────────────────────┘
```

## Backend interface = Meko tool names

The pipeline calls only Meko-named operations: `context_search`,
`memory_add`, `memory_promote`, `memory_search`, `memory_get_all`,
`knowledgebase_upload_document`, `knowledgebase_search`,
`conversation_create`, `conversation_add_message`, `artifact_put`,
`datapack_create`, `track_token_usage`.

- **Live:** `MekoMCPClient` speaks streamable-HTTP MCP to
  `https://mcp.mekodata.ai/mcp`: `initialize` → `notifications/initialized` →
  `tools/list` / `tools/call`, `Authorization: Bearer $MEKO_API_KEY`,
  `Mcp-Session-Id` captured and replayed, JSON and SSE (`data:` lines)
  responses both parsed, `structuredContent` preferred over text blocks.
- **Fallback:** `LocalFallbackStore` implements the identical names over
  SQLite with TF-IDF cosine retrieval across knowledge + memory + conversation
  messages, returning scored, sourced slices. It exists so the product is
  demoable before a key is provisioned, and is labelled as local fallback in
  the UI, README and API (`backend_mode`). It is not evidence of live Meko.

Switching is an environment variable, not a code change:
`MEKO_API_KEY=mko_tkn_… python3 app.py`, verified by
`scripts/verify_meko.py` (tools/list + context_search probe).

## Pipeline (per ticket)

1. **Conversation opened** (`conversation_create`) — the decision trace.
2. **Triage** classifies category/priority deterministically (fast, free,
   auditable) and logs to the trace.
3. **Solver must `context_search`** (limit 5) across memory + knowledge +
   conversation. Results are normalised from either backend shape and shown
   in the UI with source + relevance score.
4. **Memory hit** (promoted/memory source, score ≥ 0.20): Solver adapts the
   proven solution to the customer, cites the memory title/score, Researcher
   is *not* invoked. Badge: ★ solved from memory.
5. **Miss:** Researcher reasons with the LLM over *only* the retrieved slice
   (grounding + citations required in the prompt), or a deterministic expert
   synthesiser when no LLM key is configured (labelled in trace/UI).
6. **QA** checks numbered steps, substance, no placeholders, customer
   addressed, source cited → score/100; ≥80 passes.
7. **Promotion:** passing novel solutions are `memory_add`-ed with
   problem+solution and `memory_promote`-d to shared memory.
8. **Artifact + accounting:** resolution report via `artifact_put`;
   `track_token_usage` records the slice; baseline-vs-slice metrics computed
   from the exact prompt strings (~4 chars/token both sides).

## Token economics

Baseline stuffing = full KB (50 docs) + all promoted memory + ticket.
Slice = retrieved top-5 context + ticket. Measured on the seed scenario:
**88.5% saved, 8.7× compression** (24,540 tokens over 5 tickets), and the gap
widens as the KB and memory grow — the opposite of context-stuffing, whose
cost grows with every document added.

## Failure behaviour

- LLM error/empty reasoning output → deterministic synthesiser, trace records
  the failure; the ticket still resolves.
- Meko tool errors surface as `MekoError` with HTTP detail; verify script
  distinguishes "no key" from "key rejected".
- Already-resolved tickets are idempotent (resolve returns the stored result).
- No secrets in code or repo: keys come from `MEKO_API_KEY` / `DL_API_KEY`
  environment variables only; `.gitignore` covers env/key/db files.

## Scaling notes (global)

Stateless HTTP tier; state lives in Meko (live mode), so agent workers scale
horizontally and share memory across regions. Triage is deterministic and
free; LLM spend concentrates on genuinely novel tickets and shrinks as reuse
rate climbs — the economic flywheel of the product.

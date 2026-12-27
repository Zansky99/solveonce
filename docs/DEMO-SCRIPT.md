# SolveOnce — Demo Video Script (< 5 minutes)

Record the dashboard at http://127.0.0.1:8765 (fresh Reset first).
Narration in English; keep each scene tight.

## 0:00–0:35 — The problem
**Show:** dashboard, empty stats, ticket queue (Berlin, Santiago, Bengaluru,
Munich, Tokyo).
**Say:** "Support teams solve the same problem again and again. An agent in
Berlin fixes an SSO outage on Monday; Santiago re-derives it on Tuesday; an AI
agent re-derives it on Wednesday — each time stuffing the whole knowledge base
into a prompt. SolveOnce is a multi-agent support desk with one rule: never
solve it twice. Shared context lives in Meko."

## 0:35–1:20 — Ticket 1: solved from scratch, then promoted
**Do:** click **Run demo scenario**; open **TCK-1042** (Berlin, Okta SAML).
**Show:** decision trace — Triage classifies sso/urgent; Solver calls
`context_search` first; no reusable memory, so Researcher solves from the
retrieved slice; QA 100/100; `memory_add + memory_promote`; artifact stored.
**Say:** "Solver is forbidden from answering before searching Meko. No proven
solution exists yet, so Researcher solves it grounded in the retrieved slice,
QA verifies, and the solution is promoted to shared Meko memory. That
promotion is the whole product."

## 1:20–2:20 — Ticket 2: the payoff
**Do:** open **TCK-1043** (Santiago, same SAML issue).
**Show:** ★ solved from memory badge, citation with relevance score, trace
with **no Researcher step**, context panel with the promoted memory on top.
**Say:** "Same issue, different customer, different continent. This time
context_search finds the promoted solution, Solver reuses it with a citation,
and Researcher is never invoked. Solved from memory — instantly, consistently,
and cheap."

## 2:20–3:10 — Token economics
**Show:** stats row + token chart (baseline vs Meko slice), then README table.
**Say:** "Measured, not claimed: across five global tickets, stuffing the
50-document knowledge base plus memory would cost about 27.7 thousand tokens.
The Meko slices actually sent cost about 3.1 thousand — 88.5 percent saved,
8.7× compression. And it improves with use: every promoted solution makes the
next ticket cheaper, while stuffing only gets more expensive."

## 3:10–4:00 — Live reuse by a third customer
**Do:** submit the pre-filled Innsbruck SSO ticket; open the result.
**Show:** ★ from memory again, new citation, trace.
**Say:** "A brand-new customer we've never seen, same root cause — answered
straight from shared memory. That's the flywheel: solve once, reuse forever,
across every agent and region."

## 4:00–4:40 — Meko integration & honesty
**Show:** backend badge, footer tool list, `solveonce/meko.py`,
`scripts/verify_meko.py` output (or README table).
**Say:** "Under the hood: context_search, memory_add and memory_promote,
conversations as decision traces, artifact_put for resolution reports,
track_token_usage for economics — over Meko's streamable-HTTP MCP endpoint.
Full honesty: this recording runs on a clearly-labelled local fallback that
mirrors the Meko tool names, because our API key is still being provisioned.
Set MEKO_API_KEY and the identical code runs live on Meko — here's the verify
command that proves it."

## 4:40–5:00 — Close
**Show:** dashboard stats.
**Say:** "SolveOnce: four agents, one shared Meko memory, and a support desk
that gets cheaper and smarter with every ticket. Never solve it twice."

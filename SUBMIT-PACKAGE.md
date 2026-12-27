# SolveOnce — ContextCon Submit Package

Deadline: **18 Jan 2027 14:59 WIB** (17 Jan 23:59 PT) · HackerEarth solo registration COMPLETE 27 Dec 2026 (Registered, team 1 member)

## Links
- Repository (public): https://github.com/Zansky99/solveonce
- Demo video (2:06, <5 min): `docs/solveonce-demo.mp4` in repo — upload to YouTube unlisted or attach per HackerEarth form at submit time
- Demo narration script: `docs/DEMO-SCRIPT.md`
- Screenshot: `docs/screenshots/dashboard.png`

## Title
SolveOnce — Never Solve It Twice (Theme 02: Agentic Support)

## Description (paste-ready)
SolveOnce is a global multi-agent support desk built on one rule: no agent ever solves the same problem twice. Four agents (Triage, Solver, Researcher, QA) share one Meko context layer. Solver must call context_search before answering; a proven solution is reused with a citation, a novel issue is solved by Researcher, verified by QA, then promoted to shared Meko memory with memory_add/memory_promote so every later agent, in any country, reuses it instantly. Conversations carry the full decision trace, artifacts store resolution reports, and track_token_usage records the economics.

## Measured results
- 5/5 global tickets resolved (Berlin, Santiago, Bengaluru, Munich, Tokyo), QA 100/100
- Token economics: 27,718 baseline stuffing tokens vs 3,178 Meko slice tokens = 88.5% saved, 8.7x compression
- Tests: 9/9 passed (`python3 tests/test_solveonce.py`)

## Live Meko proof (27 Dec 2026)
- Connected to https://mcp.mekodata.ai/mcp, 49 tools listed
- Datapack `meko_default_datapack` confirmed with owner grant
- Verified SAML resolution written via memory_add, retrieved via context_search (similarity 0.73)
- Meko reported 9,800 of 10,000 tokens saved on that probe
- Run live: `MEKO_API_KEY=<key> python3 scripts/verify_meko.py`, then `python3 app.py` (port 8765). Without a key the app runs on a clearly-labelled local fallback mirroring the same tool names.

## Checklist before submit
- [x] HackerEarth account email verified + solo registration complete (27 Dec 2026)
- [x] LinkedIn not required (form submitted without it)
- [ ] Video uploaded, link pasted in form
- [ ] Repo link + description pasted, theme 02 selected
- [ ] Submit before 18 Jan 2027 14:59 WIB, screenshot confirmation

## Judging map (bounty audit 27 Dec 2026)
- Use of Meko 30%: context_search mandatory, memory_add/promote, conversations trace, artifact_put, track_token_usage, datapack — live-verified 49 tools.
- Impact 25%: global support re-solve problem, 5 cities, reuse from memory.
- Technical 20%: tests 9/9, MCP streamable-HTTP client, fallback labelled, no secrets in repo (audited git history).
- Innovation 15%: never-solve-twice rule enforced in agent flow, QA gate before promotion.
- Presentation 10%: dashboard screenshot, 2:06 demo video, measured token table.
## DQ risks checked
- Solo, 18+, global, free, Meko used as context layer: eligible.
- No paid step, no card. Repo public, video <5 min.
- Remaining: video URL/upload at submit; submit before deadline; keep repo public.

"""Unit + end-to-end tests. Run: python3 -m pytest tests/ -q
(or plain: python3 tests/test_solveonce.py) — no pytest dependency required."""
import os
import sys
import tempfile

os.environ["SOLVEONCE_LLM"] = "off"
os.environ.pop("MEKO_API_KEY", None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from solveonce.agents import SolveOnce, classify, normalise_results
from solveonce.meko import MekoMCPClient, _parse_body, MEKO_TOOLS
from solveonce.metrics import estimate_tokens, savings
from solveonce.store import LocalFallbackStore


def fresh_engine():
    tmp = tempfile.mkdtemp()
    store = LocalFallbackStore(os.path.join(tmp, "test.db"))
    eng = SolveOnce(store)
    eng.seed(force=True)
    return eng, store


def test_token_metrics():
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd") == 1
    s = savings(1000, 100)
    assert s["saved_tokens"] == 900 and s["saved_pct"] == 90.0 and s["ratio"] == 10.0


def test_classify():
    assert classify("Okta SAML assertion expired, cannot log in") == ("sso", "urgent")
    assert classify("invoice VAT question")[0] == "billing"


def test_sse_parsing():
    body = 'event: message\ndata: {"jsonrpc":"2.0","id":1,"result":{"ok":true}}\n\n'
    assert _parse_body(body, "text/event-stream")["result"]["ok"] is True
    assert _parse_body('{"result":1}', "application/json")["result"] == 1


def test_meko_tool_surface():
    for tool in ("context_search", "memory_add", "memory_promote", "artifact_put",
                 "conversation_create", "track_token_usage"):
        assert tool in MEKO_TOOLS
    assert hasattr(MekoMCPClient, "context_search")


def test_fallback_mirrors_meko_tools():
    _, store = fresh_engine()
    for tool in MEKO_TOOLS:
        assert hasattr(store, tool), f"fallback missing {tool}"
    assert store.mode == "local-fallback"  # labelled, never claimed as live


def test_context_search_returns_scored_slices():
    _, store = fresh_engine()
    results = normalise_results(store.context_search("SAML SSO Okta login", limit=3))
    assert results and results[0]["score"] > 0
    assert results[0]["source"] in ("knowledge", "memory", "memory-promoted", "conversation")


def test_solve_once_e2e():
    """Core promise: ticket 1 solved from scratch + promoted;
    ticket 2 (same issue, different customer/country) hits memory."""
    eng, store = fresh_engine()
    t1 = eng.resolve("TCK-1042")
    assert t1["status"] == "resolved"
    assert t1["solved_from_memory"] is False
    assert t1["promoted_memory_id"], "new solution must be promoted to shared memory"
    assert t1["qa"]["passed"]
    tools_used = [s["tool"] for s in t1["trace"] if s["tool"]]
    assert "context_search" in tools_used
    assert any("memory_promote" in t for t in tools_used)
    assert "artifact_put" in tools_used
    mems = store.memory_get_all()["memories"]
    assert len(mems) == 1 and mems[0]["promoted"] is True

    t2 = eng.resolve("TCK-1043")
    assert t2["status"] == "resolved"
    assert t2["solved_from_memory"] is True, "second similar ticket must reuse memory"
    assert t2["citation"]["score"] >= 0.20
    assert not any(s["agent"] == "Researcher" for s in t2["trace"]), \
        "Researcher must not re-solve a known issue"
    # Token economics: slice is a small fraction of stuffing everything.
    for t in (t1, t2):
        assert t["metrics"]["slice_tokens"] < t["metrics"]["baseline_tokens"] / 2
        assert t["metrics"]["saved_pct"] > 50
    summary = eng.summary()
    assert summary["solved_from_memory"] == 1
    assert summary["tokens"]["saved_pct"] > 50


def test_third_customer_also_reuses():
    eng, _ = fresh_engine()
    eng.resolve("TCK-1042")
    eng.add_ticket({"id": "TCK-2000", "customer": "Sofia Rossi",
                    "company": "Alpen Hotels (Innsbruck, AT)", "channel": "email",
                    "subject": "Okta SSO assertion not yet valid",
                    "body": "Agents get SAML assertion expired or not yet valid via Okta SSO. "
                            "Owners can use password login."})
    t = eng.resolve("TCK-2000")
    assert t["solved_from_memory"] is True


def test_other_categories_resolve():
    eng, _ = fresh_engine()
    for tid in ("TCK-1044", "TCK-1045", "TCK-1046"):
        t = eng.resolve(tid)
        assert t["status"] == "resolved" and t["solution"]
        assert t["qa"]["score"] >= 80


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS {name}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {name}: {e}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)

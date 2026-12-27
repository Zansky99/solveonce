#!/usr/bin/env python3
"""Verify live Meko: list tools + one context_search probe.

Usage:  MEKO_API_KEY=mko_tkn_... python3 scripts/verify_meko.py
Get a key from Meko Settings > API Keys (free plan: 1,000 context searches).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from solveonce.meko import MekoMCPClient, MekoError, MEKO_TOOLS


def main():
    if not os.environ.get("MEKO_API_KEY"):
        print("MEKO_API_KEY not set — SolveOnce is running on the labelled local "
              "fallback.\nSet the key and re-run; no code change is needed.")
        return 2
    client = MekoMCPClient()
    try:
        info = client.initialize()
        print(f"Connected. Server: {info}  session={client.session_id}")
        tools = client.list_tools()
        names = [t.get("name") for t in tools]
        print(f"Tools ({len(names)}): {', '.join(names)}")
        missing = [t for t in MEKO_TOOLS if t not in names]
        print("Documented tools missing on server:", missing or "none")
        probe = client.context_search("SAML SSO login assertion expired", limit=3)
        print("context_search probe:", str(probe)[:800])
        print("\nMEKO LIVE OK — start the app with the same env and it uses Meko.")
        return 0
    except MekoError as e:
        print(f"MEKO VERIFY FAILED: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

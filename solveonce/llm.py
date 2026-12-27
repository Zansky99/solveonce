"""LLM client — DeepSeek via dl.new (OpenAI-compatible).

Env: DL_API_KEY (required for live calls), DL_BASE_URL, DL_MODEL.
The model is a reasoning model: max_tokens must be generous (>=1500) or
`content` comes back empty. Without a key (or SOLVEONCE_LLM=off) agents use
a deterministic synthesiser and label it as such — never silently.
"""
import json
import os
import urllib.request
import urllib.error

BASE_URL = os.environ.get("DL_BASE_URL", "https://api.dl.new/v1")
MODEL = os.environ.get("DL_MODEL", "deepseek/deepseek-v4.1-flash-1214")


def llm_available() -> bool:
    return bool(os.environ.get("DL_API_KEY")) and os.environ.get("SOLVEONCE_LLM", "on") != "off"


def chat(system: str, user: str, max_tokens: int = 2000, timeout: int = 90):
    """Returns (text, usage_dict). Raises on transport/HTTP errors."""
    key = os.environ.get("DL_API_KEY", "")
    if not key:
        raise RuntimeError("DL_API_KEY not set")
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
        "max_tokens": max(max_tokens, 1500),
        "temperature": 0.2,
    }
    req = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {key}"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"LLM HTTP {e.code}: {e.read().decode('utf-8','replace')[:300]}") from e
    choice = (data.get("choices") or [{}])[0]
    text = (choice.get("message") or {}).get("content") or ""
    if not text.strip():
        raise RuntimeError("LLM returned empty content (reasoning budget?)")
    return text.strip(), data.get("usage", {})

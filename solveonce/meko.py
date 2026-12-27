"""Real Meko MCP client (streamable HTTP, JSON-RPC 2.0).

Endpoint: https://mcp.mekodata.ai/mcp  (docs.mekodata.ai)
Auth:     Authorization: Bearer <MEKO_API_KEY>   (prefix mko_tkn_)
Protocol: initialize -> notifications/initialized -> tools/list / tools/call
Responses may be plain JSON or Server-Sent Events; the Mcp-Session-Id
response header is captured and replayed on every later request.

When MEKO_API_KEY is set, SolveOnce talks to live Meko through this client
with zero code changes. Verify with:  python3 scripts/verify_meko.py
"""
import itertools
import json
import os
import urllib.request
import urllib.error

MEKO_ENDPOINT = os.environ.get("MEKO_MCP_URL", "https://mcp.mekodata.ai/mcp")
PROTOCOL_VERSION = "2025-03-26"

# Tool surface documented at docs.mekodata.ai
MEKO_TOOLS = [
    "context_search", "memory_add", "memory_search", "memory_get_all",
    "memory_promote", "knowledgebase_search", "knowledgebase_upload_document",
    "conversation_create", "conversation_add_message", "conversation_list",
    "datapack_create", "datapack_list", "datapack_describe", "datapack_metrics",
    "artifact_put", "artifact_get", "track_token_usage",
]


class MekoError(RuntimeError):
    pass


def _parse_body(raw: str, content_type: str):
    """Return the JSON-RPC payload from a JSON or SSE response body."""
    raw = raw.strip()
    if not raw:
        return None
    if "text/event-stream" in content_type or raw.startswith("event:") or "\ndata:" in raw:
        payload = None
        for line in raw.splitlines():
            line = line.strip()
            if line.startswith("data:"):
                chunk = line[5:].strip()
                if chunk and chunk != "[DONE]":
                    try:
                        payload = json.loads(chunk)
                    except json.JSONDecodeError:
                        pass
        return payload
    return json.loads(raw)


class MekoMCPClient:
    """Streamable-HTTP MCP client for Meko. One instance = one session."""

    mode = "meko-live"
    label = "Meko live (mcp.mekodata.ai)"

    def __init__(self, api_key=None, endpoint=None, timeout=30):
        self.api_key = api_key or os.environ.get("MEKO_API_KEY", "")
        if not self.api_key:
            raise MekoError("MEKO_API_KEY is not set")
        self.endpoint = endpoint or MEKO_ENDPOINT
        self.timeout = timeout
        self.session_id = None
        self._ids = itertools.count(1)
        self._initialized = False

    # -- transport -------------------------------------------------------
    def _post(self, payload: dict):
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Authorization": f"Bearer {self.api_key}",
        }
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        req = urllib.request.Request(
            self.endpoint, data=json.dumps(payload).encode(),
            headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                sid = resp.headers.get("Mcp-Session-Id") or resp.headers.get("mcp-session-id")
                if sid:
                    self.session_id = sid
                body = resp.read().decode("utf-8", "replace")
                return _parse_body(body, resp.headers.get("Content-Type", ""))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:500]
            raise MekoError(f"Meko MCP HTTP {e.code}: {detail}") from e
        except urllib.error.URLError as e:
            raise MekoError(f"Meko MCP unreachable: {e.reason}") from e

    def _rpc(self, method: str, params: dict = None):
        payload = {"jsonrpc": "2.0", "id": next(self._ids), "method": method}
        if params is not None:
            payload["params"] = params
        result = self._post(payload)
        if result is None:
            raise MekoError(f"Empty response for {method}")
        if "error" in result:
            raise MekoError(f"Meko MCP error on {method}: {result['error']}")
        return result.get("result", {})

    def _notify(self, method: str):
        self._post({"jsonrpc": "2.0", "method": method})

    # -- MCP lifecycle ---------------------------------------------------
    def initialize(self):
        if self._initialized:
            return self.server_info
        result = self._rpc("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "solveonce", "version": "1.0.0"},
        })
        self.server_info = result.get("serverInfo", {})
        self._notify("notifications/initialized")
        self._initialized = True
        return self.server_info

    def list_tools(self):
        self.initialize()
        result = self._rpc("tools/list", {})
        return result.get("tools", [])

    def call_tool(self, name: str, arguments: dict = None):
        self.initialize()
        result = self._rpc("tools/call", {"name": name, "arguments": arguments or {}})
        if result.get("isError"):
            raise MekoError(f"Meko tool {name} error: {result.get('content')}")
        # Prefer structured content; fall back to concatenated text blocks.
        if result.get("structuredContent") is not None:
            return result["structuredContent"]
        texts = [c.get("text", "") for c in result.get("content", [])
                 if isinstance(c, dict) and c.get("type") == "text"]
        joined = "\n".join(t for t in texts if t)
        try:
            return json.loads(joined)
        except (json.JSONDecodeError, TypeError):
            return {"text": joined}

    # -- SolveOnce-facing tool wrappers (same names as the fallback) -----
    def context_search(self, query, limit=5):
        return self.call_tool("context_search", {"query": query, "limit": limit})

    def memory_add(self, content, metadata=None):
        return self.call_tool("memory_add", {"content": content, "metadata": metadata or {}})

    def memory_search(self, query, limit=5):
        return self.call_tool("memory_search", {"query": query, "limit": limit})

    def memory_get_all(self):
        return self.call_tool("memory_get_all", {})

    def memory_promote(self, memory_id):
        return self.call_tool("memory_promote", {"memory_id": memory_id})

    def knowledgebase_search(self, query, limit=5):
        return self.call_tool("knowledgebase_search", {"query": query, "limit": limit})

    def knowledgebase_upload_document(self, title, content):
        return self.call_tool("knowledgebase_upload_document",
                              {"title": title, "content": content})

    def conversation_create(self, title):
        return self.call_tool("conversation_create", {"title": title})

    def conversation_add_message(self, conversation_id, role, content):
        return self.call_tool("conversation_add_message", {
            "conversation_id": conversation_id, "role": role, "content": content})

    def conversation_list(self):
        return self.call_tool("conversation_list", {})

    def datapack_create(self, name, description=""):
        return self.call_tool("datapack_create", {"name": name, "description": description})

    def datapack_list(self):
        return self.call_tool("datapack_list", {})

    def datapack_describe(self, datapack_id):
        return self.call_tool("datapack_describe", {"datapack_id": datapack_id})

    def datapack_metrics(self, datapack_id):
        return self.call_tool("datapack_metrics", {"datapack_id": datapack_id})

    def artifact_put(self, name, content):
        return self.call_tool("artifact_put", {"name": name, "content": content})

    def artifact_get(self, artifact_id):
        return self.call_tool("artifact_get", {"artifact_id": artifact_id})

    def track_token_usage(self, tokens, label=""):
        return self.call_tool("track_token_usage", {"tokens": tokens, "label": label})


def get_backend(db_path=None):
    """Live Meko when a key exists, otherwise the clearly-labelled local
    fallback store that mirrors the same tool names."""
    if os.environ.get("MEKO_API_KEY"):
        return MekoMCPClient()
    from .store import LocalFallbackStore
    return LocalFallbackStore(db_path)

# MCP Gateway Architecture
## Purpose
A lightweight MCP gateway that sits between NEXUS and MCP servers.
Provides centralized auth, rate limiting, connection pooling, and observability.
## Architecture
NEXUS Phase → MCP Gateway :3102 → MCP Server 1
                                     → MCP Server 2
                                     → MCP Server 3
## Transport
Agent-to-gateway: Streamable HTTP (JSON-RPC 2.0).
Gateway-to-server: stdio (local) or HTTP (remote).
## Auth
- Gateway accepts Bearer token from NEXUS (MCP_GATEWAY_TOKEN env var)
- Gateway authenticates to backend servers per their auth config
## Tool Discovery
On connection, NEXUS calls `tools/list` on the gateway.
Gateway aggregates tools from all registered servers.
Response includes `server_name` in tool metadata for routing.
## Tool Invocation
NEXUS calls `tools/call` on the gateway:
```json
{
  "name": "read_file",
  "arguments": { "path": "." },
  "_meta": { "server_hint": "filesystem" }
}
```
Gateway routes to the correct server. No server_hint → try in registration order.
## Rate Limiting
- Global: 60 req/min
- Per-server: 30 req/min
- Per-tool: 10 req/min (expensive tools like web_search)
## Error Handling
- Server unavailable → try next server with same capability
- Timeout → retry once, then return error
- Auth failure → flag in observability
## Graceful Degradation
If gateway is unreachable → set mcp_available: false in carry-forward.
Phases degrade: use LLM parametric knowledge instead of tool results.
All claims marked ⚠ UNVERIFIED (no MCP).

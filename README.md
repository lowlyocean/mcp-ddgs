# mcp-ddgs

A simple Model Context Protocol server for searching DuckDuckGo, based on
[Open-WebUI's built-in Web Search feature](https://github.com/open-webui/open-webui/blob/3f3a5bb0ab8ce3425f317f1e57b084523aa2b2a5/backend/open_webui/retrieval/web/duckduckgo.py).

Served over **Streamable HTTP** (single POST endpoint at `/mcp`) per MCP
spec revision 2026-07-28, with backwards compatibility for 2025-era clients
(2025-03-26 through 2025-11-25). The deprecated HTTP+SSE transport (`/sse`)
is no longer served.

## How the transport works

The server negotiates the wire per request:

- **Modern clients** (send `MCP-Protocol-Version: 2026-07-28`) get the
  sessionless, single-exchange protocol of revision 2026-07-28: each POST
  carries its protocol version and client capabilities in `params._meta`,
  and there is no `initialize` handshake or `Mcp-Session-Id`. Use
  `server/discover` to probe capabilities and versions.
- **Legacy clients** (2025-03-26 … 2025-11-25, including `mcp-remote` and
  most current MCP clients) keep the familiar `initialize` handshake with a
  session ID and SSE response streams.

Request-level routing headers (`Mcp-Method`, `Mcp-Name`) are validated on
the modern wire; a mismatch is rejected with HTTP 400 and JSON-RPC error
`-32020 HeaderMismatch`, and an unknown protocol version with
`UnsupportedProtocolVersionError` listing the supported versions.

## Environment

| Variable            | Default     | Purpose                                                                 |
|---------------------|-------------|-----------------------------------------------------------------------|
| `PORT`              | `8000`      | TCP port to listen on                                                |
| `HOST`              | `0.0.0.0`   | Bind address                                                          |
| `MCP_ALLOWED_HOSTS` | _(none)_    | Extra `Host` entries allowed by DNS-rebinding protection, comma-separated (e.g. `192.168.1.50`) |

DNS-rebinding protection is always on. The server automatically allows
loopback (`localhost`, `127.0.0.1`, `[::1]`), the address the hostname
resolves to, and the bind address when it is an IP literal. **If clients
connect through an address the container does not own** (Docker bridge
networks, a reverse proxy), add it to `MCP_ALLOWED_HOSTS` — otherwise
requests with that `Host` header are rejected with HTTP 421.

## Running

### Docker

```bash
docker build -t mcp-ddgs .
docker run -e PORT=9831 -p 9831:9831 mcp-ddgs
```

### Local development

```bash
uv sync
PORT=8000 uv run python server.py
```

## Client configuration

Point your MCP client at `http://<host>:<port>/mcp` (Streamable HTTP).
Examples:

```jsonc
// Generic MCP client config
{
  "mcpServers": {
    "ddgs": {
      "type": "streamable-http",
      "url": "http://<host>:9831/mcp"
    }
  }
}
```

```jsonc
// Via mcp-remote (bridges a remote server to stdio)
{
  "mcpServers": {
    "ddgs": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "http://<host>:9831/mcp"]
    }
  }
}
```

> **Note:** the previous `/sse` endpoint no longer exists; update any client
> or proxy configuration that still points at it.
import os
import socket
from typing import Annotated

from duckduckgo_search import DDGS
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import Field

# Initialize the MCP server
server = MCPServer(
    "ddgs",
    description="Search DuckDuckGo and return the results as a list of dictionaries",
)


@server.tool()
async def search(
    query: Annotated[str, Field(description="The query to search for")],
) -> list[dict]:
    """
    Search using DuckDuckGo's Search API and return the results as a list of dictionaries
    """
    # Use the DDGS context manager to create a DDGS object
    with DDGS() as ddgs:
        # Use the ddgs.text() method to perform the search
        ddgs_gen = ddgs.text(
            # "auto" in duckduckgo-search 7.x only shuffles between DDG's own
            # html/lite endpoints — pure DuckDuckGo, no other engines mixed in.
            query, safesearch="moderate", max_results=3, backend="auto"
        )
        # Check if there are search results
        if ddgs_gen:
            # Convert the search results into a list
            search_results = [r for r in ddgs_gen]
        else:
            search_results = []

    # Return the list of search results
    return [
        {
            "link": result["href"],
            "title": result.get("title"),
            "snippet": result.get("body"),
        }
        for result in search_results
    ]


def _allowed_hosts() -> list[str]:
    """Build the Host allow list used for DNS-rebinding protection.

    Always allows loopback, adds the addresses the hostname resolves to (so the
    server is reachable by its own address when bound to the host network),
    adds the bind address when it is an IP literal, and adds anything the
    operator lists in ``MCP_ALLOWED_HOSTS`` (comma-separated). The last entry
    matters for Docker bridge networks, where clients reach the container
    through the host IP rather than an address the container itself owns.
    """
    hosts = {"localhost:*", "127.0.0.1:*", "[::1]:*", "0.0.0.0:*"}

    # Addresses the host name resolves to (works both in a plain venv and in
    # Docker, where the daemon adds the container IP to /etc/hosts).
    try:
        _name, _addrs, _hostnames = socket.gethostbyname_ex(socket.gethostname())
    except OSError:
        _addrs = []
    for addr in _addrs:
        hosts.add(f"{addr}:*")

    # The bind address, when the operator set it to a concrete IP.
    bind_host = os.environ.get("HOST", "0.0.0.0")
    if bind_host and bind_host not in ("0.0.0.0", "::"):
        hosts.add(f"{bind_host}:*")

    # Operator additions, e.g. the Docker host IP for bridge networking.
    for entry in os.environ.get("MCP_ALLOWED_HOSTS", "").split(","):
        entry = entry.strip()
        if entry:
            hosts.add(entry if entry.endswith(":*") else f"{entry}:*")

    return sorted(hosts)


if __name__ == "__main__":
    # Serve over Streamable HTTP at a single POST endpoint (/mcp), per
    # protocol revision 2026-07-28. The SDK negotiates the wire per request:
    # clients presenting a modern MCP-Protocol-Version header get the
    # sessionless single-exchange protocol of 2026-07-28, while older clients
    # (2025-03-26 through 2025-11-25) keep the initialize handshake and SSE
    # response streams of the revisions they speak. The deprecated HTTP+SSE
    # transport (/sse) is intentionally not served anymore.
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    server.run(
        transport="streamable-http",
        host=host,
        port=port,
        streamable_http_path="/mcp",
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=_allowed_hosts(),
            allowed_origins=[
                "http://localhost:*",
                "http://127.0.0.1:*",
                "http://[::1]:*",
            ],
        ),
    )
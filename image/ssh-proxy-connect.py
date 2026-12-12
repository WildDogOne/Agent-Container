#!/usr/bin/python3
"""ssh ProxyCommand helper: tunnel SSH through the Agent-Container egress proxy.

ssh invokes this as its ProxyCommand (system-wide ssh config written by
entrypoint.sh): it sends an HTTP CONNECT for <host> <port> to the loopback
mitmproxy, which allowlists the connect exactly like any other target - the
domain must be on the allowlist and the port must be opened by a `:port` entry
(`github.com:22`), so allowed-hosts.txt stays the single enforcement point for
SSH too. On 200 the socket becomes a raw bidirectional tunnel: SSH is
end-to-end encrypted and this helper never sees the protocol, it only relays
bytes - same position as the default HTTPS tunnel.

Direct SSH egress stays firewalled (nftables output chain rejects :22 for dev);
what actually leaves the container is the proxy's own agentproxy connection.

Usage: ssh-proxy-connect.py <host> <port>   (ssh's "%h %p")
"""
import os
import socket
import sys
import threading
from urllib.parse import urlparse


def main():
    if len(sys.argv) != 3:
        sys.stderr.write("ssh-proxy-connect: usage: ssh-proxy-connect.py <host> <port>\n")
        return 1
    host, port = sys.argv[1], sys.argv[2]

    # Same proxy env entrypoint.sh exports (upper- and lowercase mirrors), with
    # the loopback default as a fallback for a bare `docker run` without them.
    proxy = (os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
             or os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")
             or "http://127.0.0.1:3128")
    parsed = urlparse(proxy)
    proxy_host = parsed.hostname or "127.0.0.1"
    proxy_port = parsed.port or 3128
    try:
        sock = socket.create_connection((proxy_host, proxy_port), timeout=15)
    except OSError as exc:
        sys.stderr.write("ssh-proxy-connect: cannot reach the egress proxy at "
                         "%s:%d: %s\n" % (proxy_host, proxy_port, exc))
        return 1

    # IPv6 targets need brackets in the request line (same rule as the
    # allowlist format, see inspect-proxy.py) - a bare `CONNECT 2001:db8::1:22`
    # is ambiguous for the proxy's request-line parser.
    target = "[%s]:%s" % (host, port) if ":" in host else "%s:%s" % (host, port)
    sock.sendall(("CONNECT %s HTTP/1.1\r\nHost: %s\r\n\r\n"
                  % (target, target)).encode())

    # Read the CONNECT response headers, then stop: anything already buffered
    # past the header block is tunnel payload and must be relayed, not parsed.
    buf = b""
    try:
        while b"\r\n\r\n" not in buf:
            chunk = sock.recv(4096)
            if not chunk:
                sys.stderr.write("ssh-proxy-connect: the egress proxy closed the "
                                 "connection without responding\n")
                return 1
            buf += chunk
            if len(buf) > 65536:
                sys.stderr.write("ssh-proxy-connect: implausible CONNECT response "
                                 "headers from the proxy\n")
                return 1
    except OSError as exc:
        # includes the connect timeout firing during the header read (mitmdump
        # answers 200 only once its own upstream connect is done)
        sys.stderr.write("ssh-proxy-connect: no CONNECT response from the egress "
                         "proxy: %s\n" % exc)
        return 1
    head, rest = buf.split(b"\r\n\r\n", 1)
    status = head.split(b"\r\n", 1)[0].decode("latin-1", "replace")
    parts = status.split(" ")
    code = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
    if code != 200:
        # The addon's deny path answers 403 with a human-readable reason body
        # ("... is not in the egress allowlist...") - read and surface it.
        detail = rest
        clen = None
        for line in head.split(b"\r\n")[1:]:
            name, _, value = line.partition(b":")
            if name.strip().lower() == b"content-length":
                try:
                    clen = int(value.strip())
                except ValueError:
                    pass
        while clen is not None and len(detail) < clen:
            try:
                chunk = sock.recv(4096)
            except OSError:
                break
            if not chunk:
                break
            detail += chunk
        sys.stderr.write("ssh-proxy-connect: the egress proxy refused %s: %s"
                         % (target, status))
        if detail:
            sys.stderr.write(" | %s" % detail.decode("latin-1", "replace").strip())
        sys.stderr.write("\n")
        return 1

    # The 15 s connect timeout must not survive into the tunnel: an interactive
    # ssh session idles far longer, and a timeout mid-relay would kill (or
    # half-close) the connection.
    sock.settimeout(None)

    def stdin_to_sock():
        try:
            while True:
                data = os.read(0, 65536)
                if not data:
                    break
                sock.sendall(data)
        except OSError:
            pass
        try:
            sock.shutdown(socket.SHUT_WR)
        except OSError:
            pass

    threading.Thread(target=stdin_to_sock, daemon=True).start()
    try:
        if rest:
            sys.stdout.buffer.write(rest)
            sys.stdout.buffer.flush()
        while True:
            data = sock.recv(65536)
            if not data:
                break
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()
    except OSError:
        pass  # ssh hung up first - the tunnel is over either way
    finally:
        try:
            sock.close()
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

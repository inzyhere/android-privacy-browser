"""Convert reviewed hosts entries into Chromium subresource filter rules."""
import re


def compile_hosts(text):
    domains = set()
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    for number, line in enumerate(text.splitlines(), 1):
        parts = line.split("#", 1)[0].lower().split()
        if not parts:
            continue
        if len(parts) != 2 or parts[0] not in {"0.0.0.0", "127.0.0.1", "::"}:
            raise ValueError(f"Expected a blocking hosts record at line {number}")
        host = parts[1]
        if (len(host) > 253 or not re.fullmatch(rf"(?:{label}\.)+[a-z]{{2,63}}", host)
                or host.endswith((".local", ".localhost", ".internal"))):
            raise ValueError(f"Invalid tracker hostname at line {number}")
        domains.add(host)
    if not domains:
        raise ValueError("No blocking hosts records")
    return "".join(f"||{host}^$third-party\n" for host in sorted(domains)).encode("ascii")

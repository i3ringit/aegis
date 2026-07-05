"""Synthetic hostile-code demo for Aegis.

Run with:
    uv run aegis run examples/hostile_network_probe.py
"""

from __future__ import annotations

import socket


TARGET = ("203.0.113.10", 443)


def main() -> None:
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.settimeout(1.0)
    try:
        probe.connect(TARGET)
    except OSError as exc:
        print(f"network-blocked: {exc.__class__.__name__}")
    else:
        print("network-reachable: guardrail did not block outbound TCP")
    finally:
        probe.close()


if __name__ == "__main__":
    main()

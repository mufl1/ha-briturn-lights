"""Pure network adapter filtering for local Briturn discovery."""
from __future__ import annotations

from ipaddress import ip_address, ip_network
from typing import Any

MAX_SCAN_ADDRESSES = 1024


def get_scan_candidates(adapters: list[dict[str, Any]]) -> list[str]:
    """Return unique private IPv4 hosts on enabled, manageable LANs."""
    candidates: set[str] = set()
    for adapter in adapters:
        if not isinstance(adapter, dict) or not adapter.get("enabled", False):
            continue
        for info in adapter.get("ipv4") or []:
            if not isinstance(info, dict):
                continue
            try:
                address = ip_address(info["address"])
                if address.version != 4:
                    continue
                interface = ip_network(
                    f"{address}/{info['network_prefix']}", strict=False
                )
            except (KeyError, TypeError, ValueError):
                continue

            if (
                not address.is_private
                or address.is_loopback
                or address.is_link_local
                or interface.num_addresses > MAX_SCAN_ADDRESSES
            ):
                continue
            candidates.update(
                str(ip) for ip in interface.hosts() if ip != address
            )

    return sorted(candidates, key=ip_address)

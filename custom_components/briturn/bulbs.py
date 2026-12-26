"""Pure helpers that map a bulb's stable key to its MAC and current IP address.

A bulb's key is the IP address it was configured with. It is part of entity and
device identifiers, so it never changes; ``addresses`` overrides where the bulb
is actually reached after the router moves it.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

HOST = "host"
HOSTS = "hosts"
MACS = "macs"
ADDRESSES = "addresses"

_ARP_TABLE = Path("/proc/net/arp")
_ARP_COMPLETE = 0x2


def bulb_keys(data: Mapping[str, Any]) -> list[str]:
    """Return the stable keys of every bulb in a config entry."""
    if hosts := data.get(HOSTS):
        return list(hosts)
    return [data[HOST]] if data.get(HOST) else []


def bulb_address(data: Mapping[str, Any], key: str) -> str:
    """Return the IP address where a bulb is currently reached."""
    return data.get(ADDRESSES, {}).get(key, key)


def bulb_mac(data: Mapping[str, Any], key: str) -> str | None:
    """Return the learned MAC address of a bulb, if any."""
    return data.get(MACS, {}).get(key)


def with_address(data: Mapping[str, Any], key: str, address: str) -> dict[str, Any]:
    """Return entry data with a bulb moved to another address."""
    return {**data, ADDRESSES: {**data.get(ADDRESSES, {}), key: address}}


def with_mac(data: Mapping[str, Any], key: str, mac: str) -> dict[str, Any]:
    """Return entry data with a bulb's learned MAC address."""
    return {**data, MACS: {**data.get(MACS, {}), key: mac}}


def without_mac(data: Mapping[str, Any], key: str) -> dict[str, Any]:
    """Return entry data that will learn a bulb's MAC address again."""
    return {**data, MACS: {k: v for k, v in data.get(MACS, {}).items() if k != key}}


def without_bulb(data: Mapping[str, Any], key: str) -> dict[str, Any]:
    """Return multi-bulb entry data with one bulb removed."""
    result = {**data, HOSTS: [host for host in data[HOSTS] if host != key]}
    for field in (MACS, ADDRESSES):
        if field in result:
            result[field] = {k: v for k, v in result[field].items() if k != key}
    return result


def new_bulb_data(hosts: Iterable[str], used_keys: Iterable[str]) -> dict[str, Any]:
    """Build data for new bulbs whose IP may still be the key of a moved bulb."""
    taken = set(used_keys)
    keys: list[str] = []
    addresses: dict[str, str] = {}
    for host in hosts:
        key, number = host, 2
        while key in taken:
            key = f"{host}-{number}"
            number += 1
        taken.add(key)
        keys.append(key)
        if key != host:
            addresses[key] = host
    return {HOSTS: keys, ADDRESSES: addresses} if addresses else {HOSTS: keys}


def parse_arp_table(text: str) -> dict[str, str]:
    """Map IPs to MACs from Linux's ARP table, ignoring ambiguous MACs.

    One MAC on several IPs means a stale entry or a repeater that hides the
    real device, so it cannot identify a bulb.
    """
    entries: dict[str, str] = {}
    for line in text.splitlines()[1:]:
        fields = line.split()
        if len(fields) < 6:
            continue
        try:
            complete = int(fields[2], 16) & _ARP_COMPLETE
        except ValueError:
            continue
        mac = fields[3].lower()
        if complete and mac != "00:00:00:00:00:00":
            entries[fields[0]] = mac
    counts = Counter(entries.values())
    return {ip: mac for ip, mac in entries.items() if counts[mac] == 1}


def read_mac(address: str) -> str | None:
    """Look up a recently contacted IP; blocking, returns None off-LAN or off-Linux."""
    try:
        return parse_arp_table(_ARP_TABLE.read_text()).get(address)
    except OSError:
        return None

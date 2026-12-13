#!/usr/bin/env python3
"""Generate a Shadowrocket rule set from OpenAI's ChatGPT Voice IP feed."""

from __future__ import annotations

import argparse
from datetime import datetime
import gzip
import ipaddress
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
import time
import urllib.request


DEFAULT_SOURCE = "https://openai.com/chatgpt-voice.json"
DEFAULT_OUTPUT = Path("rules/ChatGPT-Voice.list")


def fetch_bytes(url: str, limit: int = 4_000_000) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "shadowrocket-config-updater/1.0"},
    )
    for delay in (0, 2, 5):
        time.sleep(delay)
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                data = response.read(limit + 1)
                if data[:2] == b"\x1f\x8b":
                    with gzip.GzipFile(fileobj=BytesIO(data)) as compressed:
                        data = compressed.read(limit + 1)
                if len(data) > limit:
                    raise ValueError(f"response too large: {url}")
                return data
        except OSError:
            if delay == 5:
                raise
    raise RuntimeError("unreachable")


def fetch_json(url: str) -> dict:
    return json.loads(fetch_bytes(url))


Network = ipaddress.IPv4Network | ipaddress.IPv6Network


def timestamp(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None or len(value.splitlines()) != 1:
        raise ValueError("invalid Voice creation time")
    return stamp


def checked(networks: list[Network]) -> set[Network]:
    if not 600 <= len(networks) <= 2048:
        raise ValueError(f"unexpected Voice prefix count: {len(networks)}")
    if len(set(networks)) != len(networks):
        raise ValueError("duplicate Voice addresses")
    for net in networks:
        if net.num_addresses != 1 or not net.network_address.is_global:
            raise ValueError(f"review required for non-public or non-host Voice prefix: {net}")
    return set(networks)


def extract_networks(payload: dict) -> list[Network]:
    networks = []
    for item in payload["prefixes"]:
        keys = {"ipv4Prefix", "ipv6Prefix"}.intersection(item)
        if len(keys) != 1:
            raise ValueError("invalid Voice entry")
        key = keys.pop()
        net = ipaddress.ip_network(item[key], strict=True)
        if key != f"ipv{net.version}Prefix":
            raise ValueError("Voice address family mismatch")
        networks.append(net)
    return sorted(checked(networks), key=lambda n: (n.version, int(n.network_address)))


def read_voice(content: str) -> tuple[datetime, set[Network]]:
    lines = content.splitlines()
    [created] = [s.removeprefix("# SOURCE-CREATION-TIME: ") for s in lines
                 if s.startswith("# SOURCE-CREATION-TIME: ")]
    networks = []
    for line in lines:
        if not line or line.startswith("#"):
            continue
        kind, prefix, option = line.split(",")
        net = ipaddress.ip_network(prefix, strict=True)
        expected = "IP-CIDR6" if net.version == 6 else "IP-CIDR"
        if kind != expected or option != "no-resolve":
            raise ValueError(f"invalid Voice rule: {line}")
        networks.append(net)
    if f"# TOTAL: {len(networks)}" not in lines:
        raise ValueError("Voice count does not match its header")
    return timestamp(created), checked(networks)


def validate_change(previous: str, proposed: str) -> None:
    current_time, current = read_voice(previous)
    new_time, new = read_voice(proposed)
    if new_time < current_time or (new_time == current_time and current != new):
        raise ValueError("stale or inconsistent Voice snapshot")
    if len(current - new) * 5 > len(current) or len(new - current) * 2 > len(current):
        raise ValueError(f"review Voice change: +{len(new - current)} -{len(current - new)}")


def render(payload: dict, source: str) -> str:
    networks = extract_networks(payload)
    creation_time = payload["creationTime"]
    timestamp(creation_time)
    lines = [
        "# NAME: ChatGPT Voice",
        f"# SOURCE: {source}",
        f"# SOURCE-CREATION-TIME: {creation_time}",
        "# MANAGED-BY: scripts/update_chatgpt_voice.py",
        f"# TOTAL: {len(networks)}",
    ]
    for network in networks:
        rule_type = "IP-CIDR" if network.version == 4 else "IP-CIDR6"
        lines.append(f"{rule_type},{network},no-resolve")
    return "\n".join(lines) + "\n"


def write_if_changed(path: Path, content: str) -> bool:
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False

    path.parent.mkdir(parents=True, exist_ok=True)
    file_descriptor, temporary_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as output:
            output.write(content)
        os.replace(temporary_name, path)
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)
    return True


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    arguments = parser.parse_args()

    payload = fetch_json(arguments.source)
    content = render(payload, arguments.source)
    if arguments.output.exists():
        validate_change(arguments.output.read_text(encoding="utf-8"), content)
    changed = write_if_changed(arguments.output, content)
    print(f"{'updated' if changed else 'unchanged'}: {arguments.output}")


if __name__ == "__main__":
    main()

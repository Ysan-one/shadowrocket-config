"""Reviewable policy for the ten V2 references. Never fetch a URL from an unchecked config."""
from dataclasses import dataclass
from pathlib import Path
import re


PROJECT = "Ysan-one/shadowrocket-config"
BM = "blackmatrix7/ios_rule_script"
ACL = "ACL4SSR/ACL4SSR"
RAW = "https://raw.githubusercontent.com/"
REVISION = re.compile(r"[0-9a-f]{40}")


@dataclass(frozen=True)
class Feed:
    repo: str
    path: str
    policy: str
    minimum: int
    kind: str = "RULE-SET"

    @property
    def name(self) -> str:
        return Path(self.path).name

    def url(self, revision: str) -> str:
        return f"{RAW}{self.repo}/{revision}/{self.path}"

    def rule(self, revision: str) -> str:
        return f"{self.kind},{self.url(revision)},{self.policy}"


# Reviewed order, policies and conservative minimum non-comment line counts.
FEEDS = (
    Feed(PROJECT, "rules/ChatGPT-Voice.list", "PROXY", 600),
    Feed(BM, "rule/Shadowrocket/XueQiu/XueQiu.list", "DIRECT", 8),
    Feed(BM, "rule/Shadowrocket/AdvertisingLite/AdvertisingLite.list", "REJECT", 300),
    Feed(BM, "rule/Shadowrocket/AdvertisingLite/AdvertisingLite_Domain.list", "REJECT", 30000, "DOMAIN-SET"),
    Feed(BM, "rule/Clash/WeChat/WeChat.list", "DIRECT", 24),
    Feed(ACL, "Clash/Ruleset/Porn.list", "PROXY", 18),
    Feed(PROJECT, "Apple-Podcasts-Direct.list", "DIRECT", 28),
    Feed(BM, "rule/Clash/China/China.list", "DIRECT", 2900),
    Feed(BM, "rule/Shadowrocket/Proxy/Proxy.list", "PROXY", 100),
    Feed(BM, "rule/Shadowrocket/Proxy/Proxy_Domain.list", "PROXY", 5400, "DOMAIN-SET"),
)


def revisions(lines: list[str]) -> dict[str, str]:
    """Bind each external provider to a single immutable commit, including split lists."""
    refs = [line for line in lines if line.startswith(("RULE-SET,", "DOMAIN-SET,"))]
    if len(refs) != len(FEEDS):
        raise ValueError(f"expected {len(FEEDS)} rule references, got {len(refs)}")
    result = {PROJECT: "main"}
    for spec, line in zip(FEEDS, refs):
        url = line.split(",")[1]
        ref = url.removeprefix(f"{RAW}{spec.repo}/").split("/", 1)[0]
        if line != spec.rule(ref) or (spec.repo != PROJECT and not REVISION.fullmatch(ref)):
            raise ValueError(f"wrong URL, order, revision, type or policy for {spec.name}")
        if result.setdefault(spec.repo, ref) != ref:
            raise ValueError(f"inconsistent revision for {spec.repo}")
    return result

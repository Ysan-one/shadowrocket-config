"""Expand the ten approved feeds and check hostname precedence, without DNS or MITM."""
from dataclasses import dataclass
from fnmatch import fnmatchcase
import ipaddress
import re
from urllib.parse import unquote

from feed_policy import FEEDS, Feed
from validate_shadowrocket import DIRECT_CLIENTS, priority_domains


HOST = re.compile(r"(?:[a-zA-Z0-9_-]+\.)+[a-zA-Z0-9_-]+")
DOMAIN_TYPES = {"DOMAIN", "DOMAIN-SUFFIX"}
# These are application requests, including negative controls and deliberate ad exceptions.
EXAMPLES = {
    "DIRECT": """
        h5.ele.me security-center.ele.me acs.m.taobao.com fourier.taobao.com unitacs.m.taobao.com
        log.mmstat.com s-gm.mmstat.com wgo.mmstat.com waimai.meituan.com pay.weixin.qq.com
        gwp.xiaojukeji.com apilocate.amap.com apis.map.qq.com loc.map.baidu.com wallet.95516.com
        game.weixin.qq.com ssl.ptlogin2.qq.com trpc.gamecenter.qq.com res.wx.qq.com qq.com
        login.game.qq.com lolm.qq.com gmeconf.qcloud.com gmespeech.qcloud.com kf.qq.com
        ucweb.com www.ucweb.com xueqiu.com patcher.riotgames.com riotcdn.net
        apps.apple.com maps.apple.com gsp-ssl.ls.apple.com music.apple.com icloud.com
        podcasts.apple.com acast.com steamcontent.com gateway.icloud.com apps.mzstatic.com
        default.fe2.apple-dns.net other.v.aaplimg.com
    """,
    "PROXY": """
        raw.githubusercontent.com chatgpt.com auth.openai.com api.openai.com ios.chat.openai.com
        ws.chatgpt.com cdn.oaistatic.com files.oaiusercontent.com humb.apple.com searchgpt.com
        sora.com www.sora.com claude.app claude.ai api.anthropic.com a-api.anthropic.com
        test.claudemcpcontent.com test.livepreview.claude.app js.hcaptcha.com challenges.cloudflare.com
        api.revenuecat.com api.rc-backup.com gemini.google.com aistudio.google.com
        api-siri-prod.apple.com gspe1-ssl.ls.apple.com apple-relay.apple.com mask.icloud.com
        guzzoni-apple-com.v.aaplimg.com bag-smoot.v.aaplimg.com seed-siri-apple-com.v.aaplimg.com
        apple-relay.akamaized.net api.smoot.apple.com seed.siri.apple.com ropes.apple.com
        muse.ai test.metaaivm.com meta.ai store.steampowered.com auth.riotgames.com
        account.riotgames.com pvp.net t.me telegram.org notion.so 1password.com tiktok.com
    """,
    "REJECT": """
        otheve.beacon.qq.com pingfore.qq.com gm.mmstat.com d-wgo.mmstat.com
        cms.ucweb.com iyes.youku.com apiv4-iyes.youku.com
    """,
}
EXTERNAL_PAGES = ("t.me", "telegram.org", "chat.com", "notion.so", "1password.com", "tiktok.com")
MESSENGERS = ("WeChat/8.0", "MicroMessenger/8.0", "MicroMessenger Client", "MicroMessengerClient/8.0", "QQ/9.0")


def parse(feed: Feed, text: str) -> list[tuple[str, str]]:
    """Reject error pages, truncated lists, extra policy columns and unknown syntax."""
    rules = []
    for i, raw in enumerate(text.lstrip("\ufeff").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("#", "//")):
            continue
        if feed.kind == "DOMAIN-SET":
            kind = "DOMAIN-SUFFIX" if line.startswith(".") else "DOMAIN"
            value = line.removeprefix(".")
            opts = []
        else:
            kind, value, *opts = line.split(",")
        valid = False
        if kind in DOMAIN_TYPES:
            valid = HOST.fullmatch(value) or (feed.name == "China.list" and value in {"cn", "ms"})
        elif kind == "DOMAIN-KEYWORD":
            valid = re.fullmatch(r"[a-zA-Z0-9_.-]{2,}", value)
        elif kind in {"IP-CIDR", "IP-CIDR6"}:
            net = ipaddress.ip_network(value, strict=True)
            # Some Shadowrocket sources also use IP-CIDR for IPv6.
            valid = kind == "IP-CIDR" or net.version == 6
        elif kind == "IP-ASN":
            valid = value.isdecimal() and 0 < int(value) < 2**32
        elif kind == "USER-AGENT":
            valid = feed.name in {"Apple-Podcasts-Direct.list", "Proxy.list"} and bool(value)
        elif kind == "URL-REGEX":
            valid = feed.name == "AdvertisingLite.list" and value.startswith("^https?")
        if not valid or opts != (["no-resolve"] if kind.startswith("IP-") else []):
            raise ValueError(f"{feed.name}:{i}: unexpected {kind[:24]} rule or options")
        rules.append((kind, value))
    if len(rules) < feed.minimum or len(rules) != len(set(rules)):
        raise ValueError(f"{feed.name}: too few or duplicate rules ({len(rules)})")
    return rules


def check_changes(feed: Feed, before: list[tuple[str, str]], after: list[tuple[str, str]]) -> None:
    removed = set(before) - set(after)
    added = set(after) - set(before)
    if len(removed) * 5 > len(before) or len(added) * 2 > len(before):
        raise ValueError(f"{feed.name}: unexpected change +{len(added)} -{len(removed)}")
    # Human review for broader matches, including IP ranges, regexes and user agents.
    if any(kind not in DOMAIN_TYPES for kind, _ in removed | added):
        raise ValueError(f"{feed.name}: non-domain matchers changed, review required")


@dataclass(frozen=True, order=True)
class Rule:
    rank: int
    policy: str
    source: str
    kind: str
    value: str


class Routes:
    def __init__(self, config: str, feeds: dict[str, list[tuple[str, str]]]):
        self.exact = {}
        self.suffix = {}
        self.keywords = []
        self.clients = []
        self.declared = []
        sources = iter(FEEDS)
        self.final = Rule(10**9, "DIRECT", "FINAL", "FINAL", "*")
        rank = 0
        for line in config.split("[Rule]", 1)[1].splitlines():
            if not line.strip() or line.startswith(("#", "FINAL,")):
                continue
            kind, value, policy, *_ = line.split(",")
            source = "V2"
            entries = [(kind, value)]
            if kind in {"RULE-SET", "DOMAIN-SET"}:
                source = next(sources).name
                entries = feeds[source]
            for matcher, key in entries:
                rank += 1
                rule = Rule(rank, policy, source, matcher, unquote(key).lower())
                if matcher in DOMAIN_TYPES:
                    self.declared.append(rule)
                    index = self.exact if matcher == "DOMAIN" else self.suffix
                    index.setdefault(rule.value, rule)
                elif matcher == "DOMAIN-KEYWORD":
                    self.keywords.append(rule)
                elif matcher == "USER-AGENT":
                    self.clients.append(rule)

    def resolve(self, host: str, client: str = "") -> Rule:
        host = host.lower().rstrip(".")
        best = self.exact.get(host, self.final)
        suffix = host
        while suffix:
            rule = self.suffix.get(suffix)
            if rule and rule.rank < best.rank:
                best = rule
            suffix = suffix.partition(".")[2]
        for rule in self.keywords:
            if rule.rank >= best.rank:
                break
            if rule.value in host:
                best = rule
                break
        if client:
            for rule in self.clients:
                if rule.rank >= best.rank:
                    break
                if fnmatchcase(client.lower(), rule.value):
                    return rule
        return best

    def check(self) -> set[tuple[str, str, str, str]]:
        for policy, hosts in EXAMPLES.items():
            for host in hosts.split():
                match = self.resolve(host)
                if match.policy != policy or match == self.final:
                    raise ValueError(f"{host} needs {policy}, got {match}")
        for entry in priority_domains():
            host = entry.lstrip(".")
            for sample in [host] + (["test." + host] if entry.startswith(".") else []):
                match = self.resolve(sample)
                if match.source != "V2" or match.policy != "DIRECT":
                    raise ValueError(f"{sample} lost priority: {match}")
        for pattern in (*MESSENGERS, *DIRECT_CLIENTS):
            expected = "PROXY" if pattern in MESSENGERS else "DIRECT"
            for host in EXTERNAL_PAGES:
                if self.resolve(host, pattern.replace("*", "8.0")).policy != expected:
                    raise ValueError(f"unexpected policy for {host} with {pattern}")

        # Existing exceptions are intentional. Compare the set, not merely the count.
        conflicts = set()
        samples = 0
        for rule in self.declared:
            hosts = [rule.value]
            if rule.kind == "DOMAIN-SUFFIX":
                hosts.append("audit." + rule.value)
            for host in hosts:
                samples += 1
                match = self.resolve(host)
                if rule.policy != match.policy:
                    conflicts.add((rule.source, host, rule.policy, match.policy))
        print(f"Checked {samples} hostname cases, 186 client cases, {len(conflicts)} precedence exceptions")
        return conflicts

#!/usr/bin/env python3
"""Small offline checks for the maintained Shadowrocket V2 files."""

from __future__ import annotations

from pathlib import Path
import sys
from urllib.parse import unquote

from feed_policy import FEEDS, PROJECT, revisions
from update_chatgpt_voice import read_voice


CONFIG = Path("Shadowrocket-v2.conf")
PRIORITY = Path(__file__).with_name("priority-direct.txt")
SIRI_EXACT_PROXY = {
    "apple-relay.akamaized.net", "guzzoni-apple-com.v.aaplimg.com",
    "bag-smoot.v.aaplimg.com", "seed-siri-apple-com.v.aaplimg.com",
}
DIRECT_CLIENTS = {
    "中国工商银行*", "京东到家*", "企业微信*", "优酷*", "即刻*", "网易云音乐*",
    "*Vainglory*", "AdBlock*", "Best Trace*", "MegaWerewolf*", "Microsoft*", "Moke*",
    "NeteaseMusic*", "RemotePlay*", "TIM*", "TeamViewer*", "WebTorrent*", "YYeTs*",
    "arrowio*", "balls*", "cmb*", "cmblife*", "eusoft_ting_en_iphone", "hearthstone*",
    "hide*", "ting_en",
}
UPDATE_URL = "https://raw.githubusercontent.com/Ysan-one/shadowrocket-config/main/Shadowrocket-v2.conf"
VOICE_RULES = Path("rules/ChatGPT-Voice.list")
VOICE_RULE_URL = "https://raw.githubusercontent.com/Ysan-one/shadowrocket-config/main/rules/ChatGPT-Voice.list"
PODCAST_RULES = Path("Apple-Podcasts-Direct.list")
WECHAT_RULE_URL = (
    "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/"
    "rule/Clash/WeChat/WeChat.list"
)
CHINA_RULE_URL = (
    "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/"
    "rule/Clash/China/China.list"
)
ADULT_RULE_URL = (
    "https://raw.githubusercontent.com/ACL4SSR/ACL4SSR/master/"
    "Clash/Ruleset/Porn.list"
)
RULE_TYPES = {
    "DOMAIN",
    "DOMAIN-KEYWORD",
    "DOMAIN-SET",
    "DOMAIN-SUFFIX",
    "FINAL",
    "GEOIP",
    "IP-CIDR",
    "IP-CIDR6",
    "RULE-SET",
    "USER-AGENT",
}
POLICIES = {"DIRECT", "PROXY", "REJECT"}


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def active_lines(path: Path) -> list[tuple[int, str]]:
    if not path.exists():
        fail(f"missing file: {path}")
    return [
        (number, stripped)
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if (stripped := line.strip()) and not stripped.startswith("#")
    ]


def validate_first_routes(
    rules: list[tuple[int, str]], hosts: set[str], expected: list[str]
) -> None:
    # Check the first matching hostname rule for each hop, not just the presence of a rule.
    pending = hosts.copy()
    for number, line in rules:
        kind, value, *options = (part.strip() for part in line.split(","))
        # The voice list is validated below as no-resolve IP ranges, not hostnames.
        if expected[0] == "PROXY" and line == f"RULE-SET,{VOICE_RULE_URL},PROXY":
            continue
        if kind not in {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD"}:
            break  # Don't guess whether an opaque list or IP rule would match.
        value = value.lower()
        matched = {
            host for host in pending
            if host == value
            or (kind == "DOMAIN-SUFFIX" and host.endswith("." + value))
            or (kind == "DOMAIN-KEYWORD" and value in host)
        }
        if matched and (kind == "DOMAIN-KEYWORD" or options != expected):
            fail(f"{CONFIG}:{number}: expected {','.join(expected)} first for {', '.join(sorted(matched))}")
        pending -= matched
        if not pending:
            return
    fail(f"missing early {','.join(expected)} route for {', '.join(sorted(pending))}")


def validate_claude_mobile_paths(rules: list[tuple[int, str]]) -> None:
    hosts = {
        "claude.ai", "platform.claude.com", "a-api.anthropic.com", "a-cdn.anthropic.com",
        "mcp-proxy.anthropic.com", "example.frame.claudeusercontent.com",
        "example.claudemcpcontent.com", "accounts.google.com", "oauth2.googleapis.com",
        "challenges.cloudflare.com", "claude.new", "www.claude.new", "claude.app",
        "clau.de", "claude.site", "www.claude.app", "example.livepreview.claude.app",
        "hcaptcha.com", "js.hcaptcha.com", "newassets.hcaptcha.com",
        "shop.app", "shop.com", "app.link.com",
    }
    validate_first_routes(rules, hosts, ["PROXY", "force-remote-dns"])


def validate_local_services(general: list[tuple[int, str]], rules: list[tuple[int, str]]) -> None:
    settings = {}
    for _, line in general:
        key, sep, value = line.partition("=")
        if sep:
            settings[key.strip().lower()] = value.strip()
    if settings.get("dns-direct-fallback-proxy", "").lower() != "false":
        fail("direct DNS failures must not fall back to the proxy")
    if settings.get("update-url") != UPDATE_URL:
        fail("V2 update-url must point to the main branch subscription")

    skipped = {item.strip().lower() for item in settings.get("skip-proxy", "").split(",")}
    core = {"ele.me", "elenet.me", "elemecdn.com", "taobao.com", "lolm.qq.com"}
    for domain in core:
        if not {domain, "*." + domain} <= skipped:
            fail(f"missing HTTP proxy exception for {domain} or its subdomains")

    # Include actual AdvertisingLite collisions and the former local REJECT entries.
    hosts = core | {
        "taobaoshangou.ele.me", "client-api.ele.me", "newton-api.ele.me", "grand.ele.me",
        "security-center.ele.me", "agw.elenet.me", "assets.elemecdn.com", "fengniao.ele.me",
        "acs.m.taobao.com", "unitacs.m.taobao.com", "fourier.taobao.com", "m.tb.cn",
        "poplayer.template.alibaba.com", "g.alicdn.com", "ynuf.aliapp.org", "acjs.aliyun.com",
        "waimai.meituan.com", "verify.meituan.com", "dreport.meituan.net", "waimai.sankuai.com",
        "www.dpfile.com", "www.jddj.com", "mapi.m.jd.com", "www.imdada.cn",
        "gwp.xiaojukeji.com", "page.udache.com", "common.diditaxi.com.cn", "didichuxing.com",
        "hxz.hongyibo.com.cn", "www.t3go.cn", "mobile.caocaokeji.cn", "m.hellobike.com",
        "apilocate.amap.com", "apiinit.amap.com", "restapi.amap.com", "is.autonavi.com",
        "apis.map.qq.com", "mapapi.qq.com", "loc.map.baidu.com", "lc.map.baidu.com",
        "mapopen-docs-assets.bj.bcebos.com", "id.189.cn", "id.dlife.cn", "e.dlife.cn",
        "amdc.alipay.com", "ynuf.alipay.com", "gw.alipayobjects.com", "pay.weixin.qq.com",
        "servicewechat.com", "wallet.95516.com", "wap.cmpassport.com", "opencloud.wostore.cn",
        "e.189.cn", "turing.captcha.qcloud.com", "gcaptcha4.geetest.com", "ac.dun.163yun.com",
        "fengkongcloud.com", "fraudmetrix.cn", "shuzilm.cn",
    }
    validate_first_routes(rules, hosts, ["DIRECT"])


def priority_domains() -> set[str]:
    return {item for _, line in active_lines(PRIORITY) for item in line.split()}


def validate_priority(rules: list[tuple[int, str]]) -> None:
    # Keep an independent inventory so even removal of the last rule is detected.
    expected = set()
    hosts = set()
    for entry in priority_domains():
        host = entry.lstrip(".")
        suffix = entry.startswith(".")
        expected.add(f"{'DOMAIN-SUFFIX' if suffix else 'DOMAIN'},{host},DIRECT")
        hosts.add(host)
        if suffix:
            hosts.add("test." + host)
    missing = expected - {line for _, line in rules[:len(expected)]}
    if missing:
        fail(f"missing or displaced priority rules: {sorted(missing)}")
    validate_first_routes(rules, hosts, ["DIRECT"])
    validate_first_routes(rules, {"ssl.ptlogin2.qq.com", "trpc.gamecenter.qq.com"}, ["DIRECT"])

    # International Riot Mobile account traffic must keep its own policy.
    validate_first_routes(
        rules,
        {"auth.riotgames.com", "account.riotgames.com", "api.riotgames.com", "pp.riotgames.com", "pvp.net"},
        ["PROXY", "force-remote-dns"],
    )


def validate_config() -> None:
    lines = active_lines(CONFIG)
    active_text = "\n".join(line for _, line in lines)
    if ("[General]" not in [line for _, line in lines]) or ("[Rule]" not in [line for _, line in lines]):
        fail("configuration must contain [General] and [Rule]")

    rule_index = next(index for index, (_, line) in enumerate(lines) if line == "[Rule]")
    rules = [(number, line) for number, line in lines[rule_index + 1 :] if not line.startswith("[")]
    if not rules or rules[-1][1] != "FINAL,DIRECT" or sum(s.startswith("FINAL,") for _, s in rules) != 1:
        fail("FINAL,DIRECT must be the last rule")

    try:
        refs = revisions([line for _, line in rules])
    except ValueError as error:
        fail(str(error))
    # Match markers against provider paths, independent of the reviewed commit IDs.
    aliases = {f.rule(refs[f.repo]): f.rule("master") for f in FEEDS if f.repo != PROJECT}
    rules = [(n, aliases.get(line, line)) for n, line in rules]
    seen: dict[tuple[str, str], tuple[int, str]] = {}
    for number, line in rules:
        fields = [field.strip() for field in line.split(",")]
        rule_type = fields[0]
        if rule_type not in RULE_TYPES:
            fail(f"{CONFIG}:{number}: unsupported rule type {rule_type}")
        if rule_type == "FINAL":
            if fields != ["FINAL", "DIRECT"]:
                fail(f"{CONFIG}:{number}: invalid FINAL rule")
            continue
        if len(fields) < 3:
            fail(f"{CONFIG}:{number}: incomplete rule")
        if fields[2] not in POLICIES:
            fail(f"{CONFIG}:{number}: unsupported policy {fields[2]}")

        key = (rule_type, fields[1].lower())
        if key in seen:
            previous_number, previous_policy = seen[key]
            fail(
                f"{CONFIG}:{number}: duplicate matcher from line {previous_number} "
                f"({previous_policy} then {fields[2]})"
            )
        seen[key] = (number, fields[2])

    validate_local_services(lines[:rule_index], rules)
    validate_priority(rules)
    validate_claude_mobile_paths(rules)
    validate_first_routes(rules, SIRI_EXACT_PROXY, ["PROXY", "force-remote-dns"])
    validate_first_routes(
        rules, {"searchgpt.com", "sora.com", "www.sora.com"}, ["PROXY", "force-remote-dns"]
    )

    required = {
        ("DOMAIN", "raw.githubusercontent.com"): "PROXY",
        ("DOMAIN-SUFFIX", "githubusercontent.com"): "PROXY",
        ("DOMAIN-SUFFIX", "openai.com"): "PROXY",
        ("DOMAIN-SUFFIX", "claude.ai"): "PROXY",
        ("DOMAIN-SUFFIX", "google.com"): "PROXY",
        ("DOMAIN-SUFFIX", "cm.steampowered.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "steamchina.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "steamcontent.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "steamserver.net"): "DIRECT",
        ("DOMAIN-SUFFIX", "steamusercontent.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "steampowered.com"): "PROXY",
        ("DOMAIN-SUFFIX", "steamcommunity.com"): "PROXY",
        ("DOMAIN-SUFFIX", "steam-chat.com"): "PROXY",
        ("DOMAIN-SUFFIX", "steamstatic.com"): "PROXY",
        ("DOMAIN-SUFFIX", "onlyfans.com"): "PROXY",
        ("DOMAIN-SUFFIX", "fansly.com"): "PROXY",
        ("DOMAIN-SUFFIX", "fanvue.com"): "PROXY",
        ("DOMAIN-SUFFIX", "manyvids.com"): "PROXY",
        ("DOMAIN-SUFFIX", "justfor.fans"): "PROXY",
        ("DOMAIN-SUFFIX", "clips4sale.com"): "PROXY",
        ("DOMAIN-SUFFIX", "cam4.com"): "PROXY",
        ("DOMAIN-SUFFIX", "stripchat.com"): "PROXY",
        ("DOMAIN-SUFFIX", "myfreecams.com"): "PROXY",
        ("DOMAIN-SUFFIX", "e-hentai.org"): "PROXY",
        ("DOMAIN-SUFFIX", "exhentai.org"): "PROXY",
        ("DOMAIN-SUFFIX", "jable.tv"): "PROXY",
        ("DOMAIN-SUFFIX", "javdb.com"): "PROXY",
        ("DOMAIN-SUFFIX", "javbus.com"): "PROXY",
        ("DOMAIN-SUFFIX", "netflav.com"): "PROXY",
        ("DOMAIN-SUFFIX", "riotcdn.net"): "DIRECT",
        ("DOMAIN-SUFFIX", "pvp.net"): "PROXY",
        ("DOMAIN-SUFFIX", "rgpub.io"): "DIRECT",
        ("DOMAIN-SUFFIX", "rstatic.net"): "DIRECT",
        ("DOMAIN-SUFFIX", "leagueoflegends.com"): "DIRECT",
        ("DOMAIN", "l3cdn.riotgames.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "patcher.riotgames.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "lolm.qq.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "gamedl.qq.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "gcloudcs.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "auth.riotgames.com"): "PROXY",
        ("DOMAIN-SUFFIX", "api.riotgames.com"): "PROXY",
        ("DOMAIN-SUFFIX", "pp.riotgames.com"): "PROXY",
        ("DOMAIN", "api-siri-prod.apple.com"): "PROXY",
        **{("DOMAIN", host): "PROXY" for host in SIRI_EXACT_PROXY},
        ("DOMAIN", "ropes.apple.com"): "PROXY",
        ("DOMAIN-SUFFIX", "apple-carry-relay.cloudflare.com"): "PROXY",
        ("DOMAIN", "guzzoni.apple.com"): "PROXY",
        ("DOMAIN-SUFFIX", "smoot.apple.com"): "PROXY",
        ("DOMAIN-SUFFIX", "apple-relay.apple.com"): "PROXY",
        ("DOMAIN-SUFFIX", "apple-relay.cloudflare.com"): "PROXY",
        ("DOMAIN-SUFFIX", "apple-relay.fastly-edge.com"): "PROXY",
        ("DOMAIN-SUFFIX", "cp4.cloudflare.com"): "PROXY",
        ("DOMAIN-SUFFIX", "siri.apple.com"): "PROXY",
        ("DOMAIN", "mask.icloud.com"): "PROXY",
        ("DOMAIN", "mask-h2.icloud.com"): "PROXY",
        ("DOMAIN", "mask-api.icloud.com"): "PROXY",
        ("DOMAIN", "mask-api.fe2.apple-dns.net"): "PROXY",
        ("DOMAIN", "mask.apple-dns.net"): "PROXY",
        ("DOMAIN", "apple-relay.mask.apple-dns.net"): "PROXY",
        ("DOMAIN", "gspe1-ssl.ls.apple.com"): "PROXY",
        ("DOMAIN-SUFFIX", "maps.apple.com"): "DIRECT",
        ("DOMAIN", "gsp-ssl.ls.apple.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "facetime.apple.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "facetime.net"): "DIRECT",
        ("DOMAIN-SUFFIX", "push.apple.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "applemusic.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "musickit.net"): "DIRECT",
        ("DOMAIN-SUFFIX", "tv.apple.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "mzstatic.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "icloud-content.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "gateway.icloud.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "aaplimg.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "apple-dns.net"): "DIRECT",
        ("DOMAIN-SUFFIX", "zuche.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "xueqiu.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "imedao.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "icbc.com.cn"): "DIRECT",
        ("DOMAIN-SUFFIX", "unionpay.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "bilibili.com"): "DIRECT",
        ("DOMAIN-SUFFIX", "quark.cn"): "DIRECT",
        ("DOMAIN-SUFFIX", "qq.com"): "DIRECT",
        ("RULE-SET", WECHAT_RULE_URL.lower()): "DIRECT",
        ("RULE-SET", ADULT_RULE_URL.lower()): "PROXY",
    }
    for key, policy in required.items():
        if key not in seen or seen[key][1] != policy:
            fail(f"missing required route: {key[0]},{key[1]},{policy}")

    config_text = CONFIG.read_text(encoding="utf-8")
    if f"RULE-SET,{VOICE_RULE_URL},PROXY" not in active_text.splitlines():
        fail("ChatGPT Voice rule set is not routed through PROXY")

    ordered_markers = [
        "DOMAIN-SUFFIX,lolm.qq.com,DIRECT",
        "DOMAIN,raw.githubusercontent.com,PROXY,force-remote-dns",
        "DOMAIN-SUFFIX,githubusercontent.com,PROXY,force-remote-dns",
        "DOMAIN-SUFFIX,steamcontent.com,DIRECT",
        "DOMAIN-SUFFIX,steampowered.com,PROXY,force-remote-dns",
        "DOMAIN-SUFFIX,riotcdn.net,DIRECT",
        "DOMAIN-SUFFIX,leagueoflegends.com,DIRECT",
        "DOMAIN-SUFFIX,auth.riotgames.com,PROXY,force-remote-dns",
        "DOMAIN,api-siri-prod.apple.com,PROXY,force-remote-dns",
        "DOMAIN,ropes.apple.com,PROXY,force-remote-dns",
        "DOMAIN-SUFFIX,apple-carry-relay.cloudflare.com,PROXY,force-remote-dns",
        "DOMAIN-SUFFIX,siri.apple.com,PROXY,force-remote-dns",
        "DOMAIN,mask.icloud.com,PROXY,force-remote-dns",
        "DOMAIN,mask-h2.icloud.com,PROXY,force-remote-dns",
        "DOMAIN,mask-api.icloud.com,PROXY,force-remote-dns",
        "DOMAIN,mask-api.fe2.apple-dns.net,PROXY,force-remote-dns",
        "DOMAIN,mask.apple-dns.net,PROXY,force-remote-dns",
        "DOMAIN,apple-relay.mask.apple-dns.net,PROXY,force-remote-dns",
        "DOMAIN,gspe1-ssl.ls.apple.com,PROXY,force-remote-dns",
        "DOMAIN-SUFFIX,maps.apple.com,DIRECT",
        "DOMAIN-SUFFIX,facetime.apple.com,DIRECT",
        "DOMAIN-SUFFIX,applemusic.com,DIRECT",
        "DOMAIN-SUFFIX,musickit.net,DIRECT",
        "DOMAIN-SUFFIX,gateway.icloud.com,DIRECT",
        "DOMAIN-SUFFIX,ls.apple.com,PROXY,force-remote-dns",
        "DOMAIN-SUFFIX,apple.com,DIRECT",
        "DOMAIN-SUFFIX,zuche.com,DIRECT",
        "DOMAIN-SUFFIX,xueqiu.com,DIRECT",
        "DOMAIN-SUFFIX,icbc.com.cn,DIRECT",
        "DOMAIN,ucweb.com,DIRECT",
        "RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Shadowrocket/AdvertisingLite/AdvertisingLite.list,REJECT",
        f"RULE-SET,{WECHAT_RULE_URL},DIRECT",
        "DOMAIN-SUFFIX,onlyfans.com,PROXY,force-remote-dns",
        "DOMAIN-SUFFIX,fansly.com,PROXY,force-remote-dns",
        f"RULE-SET,{ADULT_RULE_URL},PROXY",
        "RULE-SET,https://raw.githubusercontent.com/Ysan-one/shadowrocket-config/main/Apple-Podcasts-Direct.list,DIRECT",
        "DOMAIN-SUFFIX,qq.com,DIRECT",
        "DOMAIN-SUFFIX,ucweb.com,DIRECT",
        f"RULE-SET,{CHINA_RULE_URL},DIRECT",
        "RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Shadowrocket/Proxy/Proxy.list,PROXY",
    ]
    rule_lines = {line: number for number, line in rules}
    for marker in ordered_markers:
        if marker not in rule_lines:
            fail(f"missing required rule: {marker}")
    positions = [rule_lines[marker] for marker in ordered_markers]
    if positions != sorted(positions):
        fail("required routing rules are out of order")

    client_rules = [(n, unquote(line)) for n, line in rules if line.startswith("USER-AGENT,")]
    required_clients = {f"USER-AGENT,{name},DIRECT" for name in DIRECT_CLIENTS}
    if (len(client_rules) != len(required_clients)
            or {line for _, line in client_rules} != required_clients
            or any(not positions[-2] < n < positions[-1] for n, _ in client_rules)):
        fail("client rules changed or moved outside the China / Proxy boundary")

    if "DOMAIN-SUFFIX,ls.apple.com,DIRECT" in config_text:
        fail("broad ls.apple.com direct rule can bypass Apple AI region checks")
    if "DOMAIN-KEYWORD,siri" in active_text:
        fail("broad Siri keyword rule can proxy unrelated third-party domains")
    if "DOMAIN,mask-api.fe.apple-dns.net" in active_text:
        fail("non-resolving mask-api.fe host must use the current fe2 hostname")
    if "DOMAIN,mask-t.apple-dns.net" in active_text:
        fail("non-resolving mask-t host must not be treated as a required route")
    if "DOMAIN-SUFFIX,riotgames.com,PROXY" in config_text:
        fail("broad riotgames.com proxy rule can send mainland game downloads through the proxy")
    if "xpdigital/Apple-Rule" in config_text:
        fail("removed xpdigital Apple AI repository must not remain referenced")
    if "DEST-PORT,3478,DIRECT" in config_text:
        fail("port-wide UDP 3478 direct rule can bypass ChatGPT Voice proxying")
    if "rule/Shadowrocket/WeChat/WeChat.list" in config_text:
        fail("Shadowrocket WeChat list includes broad USER-AGENT routes; use the scoped list")
    if "rule/Shadowrocket/China/China.list" in active_text:
        fail("Shadowrocket China list includes broad WeChat and QQ USER-AGENT routes")

    first_remote_resource = min(
        config_text.index("RULE-SET,https://raw.githubusercontent.com/"),
        config_text.index("DOMAIN-SET,https://raw.githubusercontent.com/"),
    )
    github_proxy_rule = config_text.index(
        "DOMAIN,raw.githubusercontent.com,PROXY,force-remote-dns"
    )
    if github_proxy_rule > first_remote_resource:
        fail("GitHub Raw proxy rule must precede all remote rule resources")


def validate_voice_rules() -> None:
    try:
        read_voice(VOICE_RULES.read_text(encoding="utf-8"))
    except (ValueError, OSError) as error:
        fail(f"{VOICE_RULES}: {error}")


def validate_podcast_rules() -> None:
    allowed_types = {"DOMAIN", "DOMAIN-SUFFIX", "USER-AGENT"}
    seen: set[tuple[str, str]] = set()
    for number, line in active_lines(PODCAST_RULES):
        fields = [field.strip() for field in line.split(",")]
        if len(fields) != 2 or fields[0] not in allowed_types:
            fail(f"{PODCAST_RULES}:{number}: invalid podcast rule")
        key = (fields[0], fields[1].lower())
        if key in seen:
            fail(f"{PODCAST_RULES}:{number}: duplicate podcast matcher")
        seen.add(key)

    required = {
        ("DOMAIN-SUFFIX", "podcasts.apple.com"),
        ("DOMAIN-SUFFIX", "acast.com"),
        ("DOMAIN-SUFFIX", "buzzsprout.com"),
        ("DOMAIN-SUFFIX", "libsyn.com"),
        ("DOMAIN-SUFFIX", "podbean.com"),
        ("DOMAIN-SUFFIX", "spreaker.com"),
        ("USER-AGENT", "*podcasts*"),
    }
    missing = sorted(required - seen)
    if missing:
        fail(f"missing required Apple Podcasts routes: {missing}")

    forbidden = {"amazonaws.com", "cloudfront.net", "spotifycdn.com"}
    for rule_type, value in seen:
        if rule_type == "DOMAIN-SUFFIX" and value in forbidden:
            fail(f"podcast list contains overly broad shared CDN: {value}")


def main() -> None:
    validate_config()
    validate_voice_rules()
    validate_podcast_rules()
    print("Shadowrocket V2 validation passed")


if __name__ == "__main__":
    main()

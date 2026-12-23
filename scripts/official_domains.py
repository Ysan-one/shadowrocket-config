"""Review public vendor documentation. Text from these pages never generates routing rules."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import re
from urllib.error import URLError

from update_chatgpt_voice import fetch_bytes


SOURCES = {
    "Apple Siri": ("https://support.apple.com/en-us/101555", "PROXY", """
        guzzoni.apple.com *.smoot.apple.com apple-relay.cloudflare.com
        apple-relay.fastly-edge.com cp4.cloudflare.com apple-relay.apple.com
    """),
    "Tencent GME": ("https://cloud.tencent.com/document/product/607/51461", "DIRECT", """
        gmeconf.qcloud.com gmespeech.qcloud.com qcloud.rtc.qq.com rtc.qcloud.qq.com
        tcloud.tim.qq.com yun.tim.qq.com
    """),
    "OpenAI": ("https://help.openai.com/en/articles/9247338-network-recommendations-for-chatgpt-errors-on-web-and-apps", "PROXY", """
        *.auth.openai.com *.chatgpt.com *.ct.sendgrid.net *.intercom.io *.intercomcdn.com
        *.oaistatic.com *.oaiusercontent.com *.openai.com *.oaistatsig.com android.chat.openai.com
        auth0.openai.com cdn.openaimerge.com cdn.platform.openai.com cdn.workos.com
        challenges.cloudflare.com chat.openai.com desktop.chat.openai.com forwarder.workos.com
        frontend-apps-multi-region.workos.com humb.apple.com images.workoscdn.com ios.chat.openai.com
        js.intercomcdn.com js.stripe.com o207216.ingest.sentry.io o33249.ingest.sentry.io
        rum.browser-intake-datadoghq.com setup.auth.openai.com setup.workos.com tcr9i.chat.openai.com
        workos.imgix.net ws.chatgpt.com chatgpt.com
    """),
    "Claude": ("https://code.claude.com/docs/en/desktop", "PROXY", """
        *.anthropic.com *.claude.ai *.claude.app *.claude.com *.claudemcpcontent.com
        *.claudeusercontent.com *.hcaptcha.com *.livepreview.claude.ai *.livepreview.claude.app
        a.claude.ai anthropic.com api.anthropic.com assets-proxy.anthropic.com assets.claude.ai
        bridge.claudeusercontent.com challenges.cloudflare.com claude.ai claude.app claude.com
        downloads.claude.ai hcaptcha.com platform.claude.com s-cdn.anthropic.com sso.claude.com
    """),
}


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden = True

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = False

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def extract(name: str, html: str) -> set[str]:
    if name == "Apple Siri":
        # Keep iCloud, Maps and other unrelated tables out of the Siri baseline.
        section = html.partition('id="aisirisearch"')[2].partition("</h2>")[2]
        html, boundary, _ = section.partition("<h2")
        if not boundary:
            return set()
    elif name == "Claude":
        html = html.split('id="network-access-requirements"', 1)[-1]
    parser = VisibleText()
    parser.feed(html)
    text = " ".join(" ".join(parser.parts).split())
    if name == "Claude":
        text = text.partition("a shared proxy")[0]
    elif name == "OpenAI":
        text = text.partition("responding with unexpected content:")[2].partition("Security software")[0]
    elif name == "Tencent GME":
        text = text.partition("域名白名单")[2].partition("上一篇")[0]
    domains = set(re.findall(r"(?<![\w.-])(?:\*\.)?(?:[a-z0-9-]+\.)+[a-z]{2,}(?![\w-])", text.lower()))
    if name == "Tencent GME":
        domains -= {"cloud.tim.qq.com", "openmsf.3g.qq.com"}  # Windows XP only
    return domains


def check_known(routes) -> None:
    for name, (_, policy, baseline) in SOURCES.items():
        for domain in baseline.split():
            rule = routes.resolve(domain.replace("*.", "audit."))
            if rule.policy != policy or rule == routes.final:
                raise ValueError(f"{name} {domain} expected {policy}, got {rule}")


def review(routes) -> list[str]:
    def inspect(name):
        url, policy, baseline = SOURCES[name]
        try:
            current = extract(name, fetch_bytes(url).decode())
        except (URLError, OSError, ValueError) as error:
            return f"{name} 文档暂时无法读取，需复核（{type(error).__name__}）"
        old = set(baseline.split())
        if len(current) < len(old) // 2:
            return f"{name} 文档结构可能有变化，需复核"
        if current == old:
            return ""
        added = sorted(current - old)
        removed = sorted(old - current)
        mismatch = [h for h in added if routes.resolve(h.replace("*.", "audit.")).policy != policy]
        return f"{name} 需复核，新增 {added[:15]}，移除 {removed[:15]}，分流待核实 {mismatch[:15]}"

    with ThreadPoolExecutor(max_workers=3) as pool:
        return [issue for issue in pool.map(inspect, SOURCES) if issue]

"""Offline maintenance tests. Do not change the checked-out subscription or contact vendors."""
from contextlib import redirect_stderr
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_routes as routing
from feed_policy import FEEDS, PROJECT, Feed, revisions
import maintain
import official_domains
import update_chatgpt_voice as voice
import validate_shadowrocket as local


CONFIG = local.CONFIG.read_text(encoding="utf-8")
REFS = revisions(CONFIG.splitlines())
VOICE = local.VOICE_RULES.read_text()


class PolicyTests(unittest.TestCase):
    def test_good_files(self):
        local.validate_config()
        local.validate_podcast_rules()
        local.validate_voice_rules()
        self.assertEqual(len(local.priority_domains()), 216)
        self.assertEqual(len(local.DIRECT_CLIENTS), 26)
        self.assertEqual(len(FEEDS), 10)

    def assert_rejected(self, text):
        self.assertNotEqual(text, CONFIG)
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / "test.conf"
            copy.write_text(text)
            with patch.object(local, "CONFIG", copy), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    local.validate_config()

    def test_every_required_rule(self):
        required = {spec.rule(REFS[spec.repo]) for spec in FEEDS}
        required.update(s for s in CONFIG.splitlines() if s.startswith("USER-AGENT,"))
        for item in local.priority_domains():
            kind = "DOMAIN-SUFFIX" if item.startswith(".") else "DOMAIN"
            required.add(f"{kind},{item.lstrip('.')},DIRECT")
        self.assertEqual(len(required), 252)
        for rule in sorted(required):
            with self.subTest(rule=rule):
                self.assert_rejected(CONFIG.replace(rule + "\n", ""))
                policy = "PROXY" if rule.endswith(",DIRECT") else "DIRECT"
                wrong = rule.rsplit(",", 1)[0] + "," + policy
                self.assert_rejected(CONFIG.replace(rule, wrong))

    def test_order_and_client_identifiers(self):
        for pat in ("QQ*", "WeChat*", "MicroMessenger*", "MicroMessenger%20Client", "MicroMessengerClient*"):
            self.assert_rejected(CONFIG.replace("AdBlock*", pat))
        self.assert_rejected(CONFIG.replace("[Rule]", "[Rule]\nFINAL,DIRECT"))
        self.assert_rejected(CONFIG.replace("DOMAIN-SUFFIX,qq.com,DIRECT", "DOMAIN-SUFFIX,qq.com,PROXY"))
        self.assert_rejected(CONFIG.replace("update-url =", "# update-url ="))
        self.assert_rejected(CONFIG.replace("dns-direct-fallback-proxy = false", "dns-direct-fallback-proxy = true"))
        china = FEEDS[7]
        for revision in ("master", "a" * 40):
            self.assert_rejected(CONFIG.replace(china.rule(REFS[china.repo]), china.rule(revision)))

    def test_siri_exact_routes(self):
        for host in local.SIRI_EXACT_PROXY:
            rule = f"DOMAIN,{host},PROXY,force-remote-dns"
            with self.subTest(host=host):
                self.assert_rejected(CONFIG.replace(rule + "\n", ""))
                self.assert_rejected(CONFIG.replace(rule, f"DOMAIN,{host},PROXY"))
                self.assert_rejected(CONFIG.replace(rule, rule.replace("DOMAIN,", "DOMAIN-SUFFIX,")))
        direct = "DOMAIN-SUFFIX,aaplimg.com,DIRECT"
        self.assert_rejected(CONFIG.replace(direct + "\n", "").replace("[Rule]", "[Rule]\n" + direct))

    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as directory, patch("maintain.report"):
            target = Path(directory) / "restore.conf"
            with patch("subprocess.check_output", return_value="b" * 40):
                maintain.backup(CONFIG, target)
            snapshot = target.read_text()
            self.assertNotIn("update-url", snapshot)
            for spec in FEEDS:
                self.assertIn(spec.rule("b" * 40 if spec.repo == PROJECT else REFS[spec.repo]), snapshot)


class VoiceTests(unittest.TestCase):
    def payload(self, count, date="2026-01-02T00:00:00Z"):
        return {"creationTime": date, "prefixes": [
            {"ipv4Prefix": f"20.10.{i // 256}.{i % 256}/32"} for i in range(count)
        ]}

    def sample(self, count, date="2026-01-02T00:00:00Z"):
        return voice.render(self.payload(count, date), voice.DEFAULT_SOURCE)

    def test_update(self):
        voice.validate_change(VOICE, VOICE)
        previous = self.sample(850, "2026-01-01T00:00:00Z")
        voice.validate_change(previous, self.sample(840))
        for size in (0, 1, 599, 620, 1300, 2049):
            with self.subTest(size=size), self.assertRaises(ValueError):
                voice.validate_change(previous, self.sample(size))
        with self.assertRaises(ValueError):
            voice.validate_change(self.sample(850), previous)
        with self.assertRaises(ValueError):
            voice.validate_change(self.sample(850), self.sample(851))

    def test_malformed(self):
        for entry in ({}, {"ipv4Prefix": "20.10.0.0/32"}, {"ipv4Prefix": "0.0.0.0/0"},
                      {"ipv4Prefix": "192.168.5.7/32"}, {"ipv6Prefix": "20.4.5.6/32"}):
            data = self.payload(820)
            data["prefixes"].append(entry)
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                voice.render(data, voice.DEFAULT_SOURCE)
        with self.assertRaises(ValueError):
            voice.read_voice(VOICE.replace(",no-resolve", "", 1))

    def test_bad_download_preserves_file(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "voice.list"
            target.write_text(VOICE)
            with patch.object(sys, "argv", ["update", "--output", str(target)]), \
                    patch.object(voice, "fetch_json", return_value=self.payload(1)):
                with self.assertRaises(ValueError):
                    voice.main()
            self.assertEqual(target.read_text(), VOICE)


class FeedTests(unittest.TestCase):
    def test_invalid_remote_content(self):
        feed = Feed("test", "x.list", "DIRECT", 2)
        for text in ("", "<html>Not found</html>", "DOMAIN,one.example", "USER-AGENT,WeChat*",
                     "DOMAIN,x.example,PROXY\nDOMAIN,y.example", "DOMAIN,x.example\nDOMAIN,x.example"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                routing.parse(feed, text)
        self.assertEqual(routing.parse(feed, "# v1\nDOMAIN,x.example\nDOMAIN-SUFFIX,y.example"),
                         [("DOMAIN", "x.example"), ("DOMAIN-SUFFIX", "y.example")])

    def test_policy_change_under_parent(self):
        before = routing.Routes("[Rule]\nDOMAIN-SUFFIX,qq.com,DIRECT", {})
        after = routing.Routes("[Rule]\nDOMAIN,kf.qq.com,REJECT\nDOMAIN-SUFFIX,qq.com,DIRECT", {})
        self.assertEqual(after.resolve("kf.qq.com").policy, "REJECT")
        self.assertEqual(after.resolve("other.qq.com").policy, "DIRECT")
        self.assertEqual(before.resolve("notqq.com"), before.final)
        with self.assertRaisesRegex(ValueError, "kf.qq.com"):
            maintain.check_transitions(before, after)

    def test_domain_sets_and_order(self):
        feed = Feed("test", "x.list", "REJECT", 2, "DOMAIN-SET")
        records = routing.parse(feed, ".ad.example\nonly.example")
        cfg = "[Rule]\nDOMAIN,good.ad.example,DIRECT\nRULE-SET,stub,REJECT\nDOMAIN-KEYWORD,example,PROXY"
        routes = routing.Routes(cfg, {FEEDS[0].name: records})
        self.assertEqual(routes.resolve("good.ad.example").policy, "DIRECT")
        self.assertEqual(routes.resolve("other.ad.example").policy, "REJECT")
        self.assertEqual(routes.resolve("only.example").policy, "REJECT")
        self.assertEqual(routes.resolve("sub.only.example").policy, "PROXY")

    def test_changes_need_review(self):
        feed = FEEDS[1]
        old = [("DOMAIN", f"t{i}.example") for i in range(50)]
        routing.check_changes(feed, old, old[1:] + [("DOMAIN", "new.example")])
        for new in (old[15:], old + [("USER-AGENT", "*")], old + [("DOMAIN-KEYWORD", "qq")],
                    old + [("IP-CIDR", "0.0.0.0/0")], old + [("DOMAIN", str(x)) for x in range(26)]):
            with self.assertRaises(ValueError):
                routing.check_changes(feed, old, new)

    def test_document_sections(self):
        html = """<script>bad.example</script>域名白名单<p>ok.example</p>
                  <p>cloud.tim.qq.com</p>上一篇 ignored.example"""
        self.assertEqual(official_domains.extract("Tencent GME", html), {"ok.example"})
        with patch("official_domains.fetch_bytes", return_value=b"<html>unavailable</html>"):
            self.assertEqual(len(official_domains.review(None)), len(official_domains.SOURCES))

    def test_apple_network_section(self):
        html = """<h2>iCloud</h2><p>gateway.icloud.com</p>
                  <h2 id="aisirisearch" class="gb-header">Apple Intelligence, Siri, and Search</h2>
                  <table><tr><td>guzzoni.apple.com</td><td>*.smoot.apple.com</td></tr>
                  <tr><td>new-relay.example</td><td>443</td></tr></table>
                  <h2 id="domains">Associated Domains</h2><p>unrelated.example</p>"""
        self.assertEqual(official_domains.extract("Apple Siri", html),
                         {"guzzoni.apple.com", "*.smoot.apple.com", "new-relay.example"})
        for changed in (html.replace("aisirisearch", "renamed"), html.split('<h2 id="domains"')[0]):
            self.assertEqual(official_domains.extract("Apple Siri", changed), set())

    def test_upstream_revision(self):
        sha = "a" * 40
        ref = "refs/heads/master"
        with patch("maintain.subprocess.check_output", return_value=f"{sha}\t{ref}\n"):
            self.assertEqual(maintain.upstream_head(FEEDS[1].repo), sha)
        for malformed in ("", "garbage\t" + ref, sha + "\trefs/heads/unexpected"):
            with patch("maintain.subprocess.check_output", return_value=malformed), self.assertRaises(ValueError):
                maintain.upstream_head(FEEDS[1].repo)

    def test_candidate_only_updates_relevant_provider(self):
        feed = FEEDS[5]
        rules = [("DOMAIN", f"t{i}.example") for i in range(25)]
        data = {spec.name: "old" for spec in FEEDS}
        data[voice.DEFAULT_OUTPUT.name] = VOICE
        old = {feed.name: rules}
        new_sha = "d" * 40
        empty = routing.Routes("[Rule]\nFINAL,DIRECT", {})

        def head(repo):
            return new_sha if repo == feed.repo else REFS[repo]

        proposed = "\n".join(",".join(row) for row in rules + [("DOMAIN", "new.example")])
        with patch("maintain.upstream_head", side_effect=head), \
                patch("maintain.voice.fetch_json", return_value={}), \
                patch("maintain.voice.render", return_value=VOICE), \
                patch("maintain.voice.fetch_bytes", return_value=proposed.encode()), \
                patch("maintain.assess", return_value=(old, empty, set())) as assess, patch("maintain.report"):
            config, addresses = maintain.propose(CONFIG, REFS, data, old, empty, set())
            self.assertEqual(revisions(config.splitlines()), {**REFS, feed.repo: new_sha})
            self.assertEqual(addresses, VOICE)
            assess.return_value = old, empty, {("x.list", "new.example", "DIRECT", "PROXY")}
            with self.assertRaisesRegex(ValueError, "new precedence conflicts"):
                maintain.propose(CONFIG, REFS, data, old, empty, set())

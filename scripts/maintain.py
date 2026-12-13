"""Check the published rules and prepare one atomic Git update, with no live client traffic."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess

import check_routes
from feed_policy import FEEDS, PROJECT, REVISION, revisions
import official_domains
import update_chatgpt_voice as voice
import validate_shadowrocket as local


def report(message: str) -> None:
    print(message, flush=True)
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as stream:
            print(f"- {message}", file=stream)


def download(refs: dict[str, str]) -> dict[str, str]:
    def load(feed):
        url = feed.url(refs[feed.repo])
        data = voice.fetch_bytes(url).decode("utf-8-sig")
        if not data.strip():
            raise ValueError(f"{feed.name} is empty")
        return feed.name, data

    with ThreadPoolExecutor(max_workers=5) as pool:
        return dict(pool.map(load, FEEDS))


def assess(config: str, data: dict[str, str]):
    rules = {feed.name: check_routes.parse(feed, data[feed.name]) for feed in FEEDS}
    routes = check_routes.Routes(config, rules)
    official_domains.check_known(routes)
    conflicts = routes.check()
    local_conflicts = sorted(row for row in conflicts if row[0] == "V2")
    if local_conflicts:
        raise ValueError(f"local routing shadowed: {local_conflicts[:8]}")
    return rules, routes, conflicts


def backup(config: str, path: Path) -> None:
    # Only published commits on main are used as restore points by Actions.
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    for feed in FEEDS:
        if feed.repo == PROJECT:
            config = config.replace(feed.rule("main"), feed.rule(sha))
    lines = [line for line in config.splitlines() if not line.startswith("update-url")]
    path.write_text(f"# V2 恢复版本 {sha}，已关闭主配置自动更新。\n" + "\n".join(lines) + "\n")
    report(f"已生成可独立导入的恢复配置，基准提交 {sha[:12]}")


def check_transitions(before, after) -> None:
    # A new ad host can pre-empt a broader business suffix without shadowing a declared apex.
    hosts = {rule.value for table in (before, after) for rule in table.declared}
    for host in sorted(hosts):
        old = before.resolve(host)
        new = after.resolve(host)
        if old.policy != new.policy and old != before.final and new != after.final:
            raise ValueError(f"{host} changed policy from {old.policy} to {new.policy}")


def propose(config: str, refs: dict[str, str], data: dict[str, str], rules: dict, routes, conflicts: set):
    latest = dict(refs)
    for repo in refs.keys() - {PROJECT}:
        sha = voice.fetch_json(f"https://api.github.com/repos/{repo}/commits/master")["sha"]
        if not REVISION.fullmatch(sha):
            raise ValueError(f"unexpected Git revision for {repo}")
        latest[repo] = sha
    revised = data.copy()
    if latest != refs:
        # Read all parts of a provider from the same commit, even if master moves.
        for feed in FEEDS:
            if latest[feed.repo] != refs[feed.repo]:
                content = voice.fetch_bytes(feed.url(latest[feed.repo])).decode("utf-8-sig")
                revised[feed.name] = content
    proposed_voice = voice.render(voice.fetch_json(voice.DEFAULT_SOURCE), voice.DEFAULT_SOURCE)
    previous_voice = data[voice.DEFAULT_OUTPUT.name]
    voice.validate_change(previous_voice, proposed_voice)
    revised[voice.DEFAULT_OUTPUT.name] = proposed_voice
    dirty = set()
    for feed in FEEDS:
        if feed.repo == PROJECT or revised[feed.name] == data[feed.name]:
            continue
        old = rules[feed.name]
        new = check_routes.parse(feed, revised[feed.name])
        if old != new:
            check_routes.check_changes(feed, old, new)
            dirty.add(feed.repo)
            report(f"{feed.name} 旧版 {len(old)} 条，新版 {len(new)} 条")
    if not dirty and proposed_voice == previous_voice:
        return config, previous_voice
    for feed in FEEDS:
        if feed.repo in dirty:
            config = config.replace(feed.rule(refs[feed.repo]), feed.rule(latest[feed.repo]))
    revisions(config.splitlines())
    _, candidate, proposed_conflicts = assess(config, revised)
    new_conflicts = proposed_conflicts - conflicts
    if new_conflicts:
        raise ValueError(f"{len(new_conflicts)} new precedence conflicts: {sorted(new_conflicts)[:8]}")
    if dirty:
        check_transitions(routes, candidate)
    if proposed_voice != previous_voice:
        report(f"OpenAI Voice 候选地址数 {len(voice.read_voice(proposed_voice)[1])}")
    return config, proposed_voice


def run(preview: bool, update: bool, snapshot: Path | None) -> None:
    local.main()
    config = local.CONFIG.read_text(encoding="utf-8")
    refs = revisions(config.splitlines())
    data = download(refs)
    for feed in FEEDS:
        if feed.repo == PROJECT:
            disk = Path(feed.path).read_text(encoding="utf-8")
            if update and data[feed.name] != disk:
                raise ValueError(f"published {feed.name} differs from main")
            data[feed.name] = disk  # Pull requests may carry changes not yet on main.
    if update and voice.fetch_bytes(local.UPDATE_URL).decode() != config:
        raise ValueError("published V2 subscription differs from main")
    rules, routes, conflicts = assess(config, data)
    report(f"已校验 {len(FEEDS)} 个订阅，{sum(map(len, rules.values()))} 条远程记录，"
           f"{len(local.priority_domains())} 条优先直连和 {len(local.DIRECT_CLIENTS)} 条客户端规则")
    if snapshot:
        backup(config, snapshot)
    if not (preview or update):
        return

    warnings = official_domains.review(routes)
    for warning in warnings:
        print(f"::warning::{warning}")
        report(warning)
    if not warnings:
        report("腾讯云 GME、OpenAI、Claude 公开网络文档的域名与基准一致")

    candidate, addresses = propose(config, refs, data, rules, routes, conflicts)
    if candidate == config and addresses == data[voice.DEFAULT_OUTPUT.name]:
        report("没有需要发布的规则变动")
    elif update:
        # All data is checked before touching the working tree. Both files ship in one Git commit.
        voice.write_if_changed(local.CONFIG, candidate)
        voice.write_if_changed(voice.DEFAULT_OUTPUT, addresses)
        local.main()
        report("候选配置和语音名单通过检查，可以一起提交")
    else:
        report("候选规则检查通过，本次为只读预演")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", help="also inspect upstream updates without writing")
    mode.add_argument("--update", action="store_true", help="stage validated updates in a clean main checkout")
    parser.add_argument("--snapshot", type=Path, help="save a pinned rollback config before any update")
    options = parser.parse_args()
    run(options.preview, options.update, options.snapshot)

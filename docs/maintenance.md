# V2 每日检查

[每日运行记录](https://github.com/Ysan-one/shadowrocket-config/actions/workflows/update-chatgpt-voice.yml) · [提交检查](https://github.com/Ysan-one/shadowrocket-config/actions/workflows/validate.yml)

## 哪些内容会自动更新

主配置固定了 8 份外部名单的 Git 提交号。同一来源的拆分名单使用同一提交。仓库自己维护的 Apple 播客和 ChatGPT Voice 名单继续使用 `main` 地址。每天 18:23 UTC（次日北京时间 02:23）检查一次。

1. 在干净的主分支上校验本地文件，下载 10 份名单，确认已发布的主配置、播客和语音文件与仓库一致。用当前版本生成恢复文件。
2. 通过 Git 直接读取两个第三方仓库的上游提交号，在同一提交下下载相应名单。仅注释变化时不切换版本。另取 OpenAI 官方语音地址。
3. 比较新旧规则，模拟域名和客户端的首条命中。发现异常时停止自动发布。正常变化一起提交，普通推送遇到并发变更会失败，不覆盖别人的提交。
4. 普通提交和合并请求只触发校验。主分支相关文件变化还会触发只读预演。手动运行默认也只预演，取消 `preview` 才允许发布。分支推送检查固定版本，合并请求还会只读预演完整的上游更新。

## 如何判断异常

- 对照 [独立域名清单](../scripts/priority-direct.txt)检查 166 条国内生活服务和 50 条国服手游规则，测试根域和子域。检查 26 条原有客户端规则，以及微信、QQ 外链的 186 个客户端与目标地址组合。
- 校验名单的引用顺序、来源、策略、格式、最低条数与重复记录。检查域名、后缀、关键词及可见的客户端标识。检查关键代理入口和广告例外，对照当前已知的跨名单优先级，新增冲突或已显式分流的地址在两种明确策略之间切换时停止自动发布。
- 上游新增条数超过原数量的 50%，或移除超过 20%，需要人工复核。同一批次即使总数相近，也分别计算增删。关键词、IP 段、ASN、客户端和 URL 正则等宽泛匹配出现变化时，也要复核。
- 语音名单当前只自动接收 600 至 2,048 条不重复的公网单地址前缀。时间倒退、相同时间戳却有不同地址、异常增删、未知格式或更宽网段都将停止更新。上述阈值是本仓库的保护设置，服务商大幅调整格式时应核对来源再修改。
- 对照 [Apple 智能、Siri 与搜索](https://support.apple.com/en-us/101555#aisirisearch)、[腾讯云中国站 GME](https://cloud.tencent.com/document/product/607/51461)、[OpenAI 网络要求](https://help.openai.com/en/articles/9247338-network-recommendations-for-chatgpt-errors-on-web-and-apps)及 [Claude 桌面网络要求](https://code.claude.com/docs/en/desktop#network-access-requirements)的公开域名。已确认的主机策略错误会阻止发布。页面改版、暂时无法读取或新增域名仅在运行摘要中警告，网页内容不会自动变成分流规则。Apple 只检查 Siri 所在的表格，不自动跟踪 DNS 别名。单独维护的 Siri 别名和转发入口必须使用精确主机名、代理和远程 DNS。

域名模拟无法重现手机客户端的模块、DNS、实时 ASN 与 GeoIP、动态对局 IP 或登录后的全部请求。检查器会解析 IP 规则和语音地址，禁止自动引入新的第三方网段。它不解密流量，也不访问用户账号。

## 复核、恢复和测试

检查失败时，在 Actions 的失败步骤中查找文件名、主机或数量变化。上游出现正常的大幅调整时，先审核差异，按需调整主配置中的固定提交号、规则基准和测试，再通过合并请求发布。恢复文件见 [README](../README.md#每日检查与恢复)。如需恢复仓库发布状态，可从最后正常的 Git 提交取回主配置和对应自有名单，通过检查后再提交。

在仓库根目录使用 Python 3.12 即可运行。第一条测试不联网，第二条按固定版本校验，第三条会读取上游并预演更新，均不改动正式配置。

```sh
python -B -m unittest discover -s tests
python -B scripts/maintain.py
python -B scripts/maintain.py --preview
```

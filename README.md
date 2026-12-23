# Shadowrocket 配置

这是用于 iPhone、iPad 和 Apple Vision Pro 的 Shadowrocket 远程配置。

## 配置地址

当前仅维护 V2，作为正式使用的配置：

V2 使用分层结构和持续维护的远程规则，补齐 ChatGPT Voice、TikTok、Telegram、Notion、1Password 等容易被旧名单漏掉的流量，同时继续让 Apple 地图、FaceTime、iMessage、Apple Music、Apple TV、Apple 播客、iCloud、App Store、哔哩哔哩、夸克和其他中国大陆服务直连：

```text
https://raw.githubusercontent.com/Ysan-one/shadowrocket-config/main/Shadowrocket-v2.conf
```

已在使用 V2 的设备继续使用上述地址，按原方式更新即可。

## 在设备中安装 V2

1. 复制上面的 V2 配置地址。
2. 打开 Shadowrocket，进入“配置”。
3. 点击右上角“+”，粘贴地址并下载。
4. 点击下载后的 `Shadowrocket-v2.conf`，选择“使用配置”。
5. 在 Shadowrocket 的“设置 → 自动更新 → 配置”中开启自动后台更新。
6. 在苹果系统“设置 → 通用 → 后台 App 刷新”中允许 Shadowrocket 后台刷新。

ChatGPT Voice 的地址来自 [OpenAI 官方名单](https://openai.com/chatgpt-voice.json)。语音优先使用 UDP 3478，代理节点需支持 UDP 才能获得更好的通话质量。

## 每日检查与恢复

订阅地址保持不变。第三方名单固定到已验证的版本。请保持小火箭的**配置自动更新**开启，这样第三方名单换版时，手机能收到新地址。只刷新节点订阅无法更新配置。

[每日巡检](https://github.com/Ysan-one/shadowrocket-config/actions/workflows/update-chatgpt-voice.yml)计划在北京时间每天 02:23 运行，GitHub 可能延迟调度。工作流下载 10 份名单，检查内容和分流顺序，再对照上游版本。通过检查的名单变更和语音地址变更会一起提交。没有变化时不提交。手动运行默认只预演。

若要临时恢复，在上述页面打开最近一次正常运行，从 Artifacts 下载 `shadowrocket-restore` 开头的压缩包。解压后将 `Shadowrocket-V2-restore.conf` 导入小火箭。恢复配置固定了 10 个名单版本，仍需联网下载这些文件。它不自动跟随主配置更新，恢复正常后选回原 V2 即可。每份备份保留 30 天。

[检查范围、更新保护和测试方法](docs/maintenance.md)

## Siri AI 连接检查

更新并启用 V2，确认首页「全局路由」为「配置」。用同一节点重试原来失败的问题，在小火箭请求记录里核对对应域名。切换节点前先保存失败时的域名、策略和错误提示，避免把节点变化误判成规则变化。

- [Apple 公布的网络要求](https://support.apple.com/zh-cn/101555)列出 `guzzoni.apple.com`、`*.smoot.apple.com`、`apple-relay.apple.com`、`apple-relay.cloudflare.com`、`apple-relay.fastly-edge.com` 和 `cp4.cloudflare.com`。V2 对这些入口使用 `PROXY` 和远程 DNS。专用云计算和扩展列有 TCP、UDP 443，节点的传输能力也会影响连接。
- 2026-12-23 核对公共 DNS 时，`guzzoni.apple.com`、`api.smoot.apple.com` 和 `seed.siri.apple.com` 分别指向 `guzzoni-apple-com.v.aaplimg.com`、`bag-smoot.v.aaplimg.com` 和 `seed-siri-apple-com.v.aaplimg.com`。V2 对这三个别名和[社区记录的转发入口](https://github.com/hagezi/dns-blocklists/blob/main/share/apple-private-relay.txt) `apple-relay.akamaized.net` 使用精确匹配。仅当客户端按这些主机名分流时，补充规则才会生效。解析返回别名本身无法证明手机曾经直连。
- 若显示语言或地区不可用，核对[设备语言、Siri 语言和 Apple 账户地区](https://support.apple.com/en-us/127893)。Apple 说明[中国大陆暂不提供 Siri AI](https://support.apple.com/zh-cn/105037)。若请求已命中代理仍超时，查看 [Apple 系统状态](https://www.apple.com/support/systemstatus/)中的 Siri 和专用云计算，再用另一个支持 UDP 的稳定节点复测。

V2 已内置原 `xpdigital/Apple-Rule` 的核心规则，不再依赖其远程链接。现有 Apple 转发相关的三个精确别名为 `mask-api.fe2.apple-dns.net`、`mask.apple-dns.net` 和 `apple-relay.mask.apple-dns.net`。配置保留 `aaplimg.com` 与 `apple-dns.net` 的直连兜底，不使用全局 `siri` 关键词。

## 淘宝闪购、外卖和打车优先直连

更新并启用 V2，将 Shadowrocket 首页的“全局路由”设为“配置”。重新打开点餐或打车 App 后，打开活动页、刷新收货地址或选择上车点，在请求记录中查看对应域名是否命中 `DIRECT`。

| 场景 | 可核对的域名示例 |
| --- | --- |
| 淘宝闪购（饿了么）、淘宝活动与安全中心 | `taobaoshangou.ele.me`、`client-api.ele.me`、`security-center.ele.me`、`acs.m.taobao.com`、`fourier.taobao.com` |
| 美团外卖、京东外卖与配送 | `waimai.meituan.com`、`verify.meituan.com`、`www.jddj.com`、`www.imdada.cn` |
| 滴滴、花小猪、曹操、T3、哈啰等 | `gwp.xiaojukeji.com`、`hxz.hongyibo.com.cn`、`mobile.caocaokeji.cn`、`www.t3go.cn`、`m.hellobike.com` |
| 高德、腾讯和百度定位 | `apilocate.amap.com`、`apis.map.qq.com`、`loc.map.baidu.com` |
| 支付、号码认证和设备校验 | `mobilegw.alipay.com`、`pay.weixin.qq.com`、`wallet.95516.com`、`wap.cmpassport.com`、`id.189.cn`、`id.dlife.cn`、`e.dlife.cn`、`ynuf.aliapp.org` |

V2 把上述服务的直连规则放在代理关键词和广告名单之前。淘宝闪购的几个核心域名还通过 `skip-proxy` 跳过系统 HTTP 代理接口，交给 Shadowrocket 的 TUN 接口按 `DIRECT` 连接。淘宝、京东、支付宝等共用域名的活动弹层、广告和统计请求也可能恢复。其他域名继续按原规则分流。单独安装的模块优先级可能高于本配置。

为避免直连域名在 DNS 解析失败后改走代理，V2 关闭了 `dns-direct-fallback-proxy`。这是全局设置。所有直连域名在国内主、备用 DNS 都失败时会连接失败。已指定 `PROXY` 和远程 DNS 的服务继续按原策略连接。

规则按域名匹配。新接口、第三方域名和仅有 IP 的连接需要结合真机记录核对。直连不会关闭系统 VPN、改变定位或关闭平台安全校验，也不能保证领券资格。

[淘宝闪购官网](https://taobaoshangou.ele.me/) · [淘宝闪购第三方 SDK 说明](https://h5.ele.me/legal-agreement/terms/suit_bu1_other/suit_bu1_other202106161716_65049.html) · [淘宝闪购规则中心](https://h5.ele.me/alsc-risk-rule-center-fe) · [AdvertisingLite 域名名单](https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Shadowrocket/AdvertisingLite/AdvertisingLite_Domain.list) · [Shadowrocket 参数与规则优先级说明](https://github.com/LOWERTOP/Shadowrocket#规则优先级)

## 腾讯《英雄联盟手游》国服优先直连

适用于[中国区 App Store 的《英雄联盟手游》](https://apps.apple.com/cn/app/id1455054000)（`com.tencent.lolm`）。更新并启用 V2，首页“全局路由”选择“配置”，再重新打开游戏。可以保持小火箭连接。

国服入口、QQ 和微信授权、游戏内活动、GCloud 更新及腾讯游戏语音相关域名在代理和广告名单之前匹配 `DIRECT`。例如 `lolm.qq.com`、`lolm.lv.game.qq.com`、`game.weixin.qq.com`、`game.gtimg.cn` 和 `gmeconf.qcloud.com`。使用这些共享服务的其他 App 也会直连。Riot Mobile 国际账号接口仍走代理，第三方统计域名仍按广告规则处理。

国服活动登录、自助查询和 QQ 分享使用的 `login.game.qq.com`、`milo.qq.com`、`open.mobile.qq.com`、`cgi.connect.qq.com`，以及客服使用的 `kf.qq.com` 和 `kf-ui.cdn-go.cn`，都按完整主机名优先直连。

腾讯游戏语音使用动态 IP。对局或语音连接若只显示 IP，仍按 IP 规则分流，未匹配的流量由 `FINAL,DIRECT` 直连。可在“数据 → 代理”查看登录、更新、对局和语音期间的实际策略。公开网页和 SDK 文档无法覆盖每一局的服务器地址。

[腾讯国服官网](https://lolm.qq.com/main.html) · [Apple 通用链接关联记录](https://app-site-association.cdn-apple.com/a/v1/lolm.qq.com) · [腾讯游戏资源更新](https://gcloud.tencent.com/pages/products/dolphin.html) · [腾讯游戏语音](https://gcloud.tencent.com/pages/products/gvoice.html) · [腾讯云 GME 中国站网络要求](https://cloud.tencent.com/document/product/607/51461) · [国际站网络要求](https://www.tencentcloud.com/zh/document/product/607/35232)

## Claude Duet 使用配置分流

App Store ID `6803276000` 对应 Claude Duet。Apple 的通用链接记录确认，iOS 的邮件登录和邀请链接使用 `claude.ai` 与 `claude.app`。V2 对这两个域名及其子域优先使用 `PROXY` 与远程 DNS，覆盖 Claude 官方文档列出的动态预览地址 `*.livepreview.claude.app`。[App Store](https://apps.apple.com/us/app/claude-duet-by-anthropic/id6803276000) · [Apple 的 claude.ai 关联记录](https://app-site-association.cdn-apple.com/a/v1/claude.ai) · [Apple 的 claude.app 关联记录](https://app-site-association.cdn-apple.com/a/v1/claude.app) · [Claude 网络要求](https://code.claude.com/docs/en/desktop#network-access-requirements)

- 登录网页使用的 `hcaptcha.com` 和其动态资源子域走代理。该服务也供其他网站使用。[Claude 网络要求](https://code.claude.com/docs/en/desktop#network-access-requirements) · [hCaptcha 开发指南](https://docs.hcaptcha.com/#content-security-policy-settings)
- 可选的 Shop Pay 授权入口 `shop.app`、`shop.com` 按主机名代理，Stripe Link 的 `app.link.com` 由 `link.com` 规则覆盖。[Duet 的 Shop Pay 说明](https://support.claude.com/en/articles/17666489-how-to-use-shop-pay-with-claude-duet) · [Shop Pay 结账入口](https://shopify.dev/docs/agents/carts-and-checkout/shop-pay-handler) · [Shop 网页说明](https://help.shop.app/en/shop/shopping/shop-on-the-web) · [Duet 的 Link 说明](https://support.claude.com/en/articles/17666484-how-to-use-link-by-stripe-with-claude-duet)

更新 V2 后，将 Shadowrocket 的“全局路由”设为“配置”。登录后的语音通话、文件预览和后台重连仍需在已获邀请的设备上验证。账号能否使用 Duet 取决于 Anthropic 的预览资格、支持地区和账号政策。[Claude Duet 官方使用说明](https://support.claude.com/en/articles/17631495-get-started-with-claude-duet)

## 快捷指令获取 LifeCal 日历图片

V2 为 `lifecal-virid.vercel.app` 配置了精确的 `PROXY` 与远程 DNS 规则，优先于广告和通用分流规则。仅匹配这个站点；`/days` 路径及图片尺寸参数保留在快捷指令的 URL 中。

1. 在 Shadowrocket 的“配置”中更新当前使用的远程配置，并确认已启用；“全局路由”选择“配置”，保持代理连接。
2. 在“快捷指令”中新建指令，添加“URL”操作，填入以下地址：

   ```text
   https://lifecal-virid.vercel.app/days?height=2796&width=1290
   ```

3. 添加“获取 URL 内容”操作，方法选择 `GET`。
4. 添加“快速查看”来预览图片，或添加“存储到相簿”来保存图片。

该接口直接返回 PNG 图片。分流规则决定网络出口，实际获取速度取决于所选节点和图片服务的响应时间。

## Muse / Meta AI 使用配置分流

V2 显式覆盖 Muse、Meta AI、Meta 账号、Facebook、Instagram、Threads、Messenger、WhatsApp，以及它们的主要图片、视频和文件资源域名，统一使用 `PROXY` 与远程 DNS，优先于广告和通用分流规则。

2026-09-21 根据 [Meta 官方 Muse 公告](https://about.fb.com/news/2026/09/introducing-muse-personal-ai-agent/)和 [Muse 官网](https://muse.ai/)公开页面的 CSP、前端脚本核对，补入 `muse.ai`、`meta.ai`、`metaaiusercontent.com`、`ecto1usercontent.com`、仍被引用的 Hatch 兼容入口，以及 Meta 专用的 Fastly / Cloudflare 隐私中继主机。共享 CDN 仅匹配 Meta 专用主机。

Muse 的手机 App 和网页会[直接连接个人云端虚拟机](https://research.meta.ai/blog/security-and-safety-for-ai-agents-our-approach-with-muse)。官方前端用 `FEATHER_VM_HOST_SUFFIX` 指定 `.metaaivm.com`，每个用户的虚拟机使用不同的 UUID 子域名。因此 `metaaivm.com` 及其全部子域名也必须走 `PROXY` 与远程 DNS；仅代理官网和登录域名，仍可能出现首页能打开、内部功能一直加载的问题。

内容与嵌入页面另覆盖 Meta 的 `meta-agents-apps.workers.dev` 账户、Facebook 内容兼容域名和视频短链、Instagram 私信短链，以及页面声明的 GIF、Stripe / Link、验证码和生产身份/支付认证依赖。核查依据、通用名单兜底与实际日志的区别，见[域名核查记录](docs/meta-routing-audit.md)。

在 Shadowrocket 中更新并重新使用 `Shadowrocket-v2.conf`，将“全局路由”设为“配置”，继续选择此前全局代理下能正常使用 Muse 的节点，然后完全退出并重新打开 Muse。

如果仍有个别功能失败，可在 Shadowrocket 请求记录中优先检查 `*.metaaivm.com`，以及 `muse.ai`、`api.muse.ai`、`agent.meta.ai` 和 `auth.meta.com` 是否命中 `PROXY`，再根据失败请求补充域名。这些规则已通过配置检查，登录后的完整 App 流程仍需在实际设备上确认。

## 使用原则

- 未命中优先规则的广告和跟踪域名继续使用 `REJECT`。
- GFW 黑名单中的站点使用 `PROXY`。
- RevenueCat 的 `api.revenuecat.com` 和官方备用接口 `api.rc-backup.com` 在广告规则之前使用 `PROXY` 与远程 DNS，改善会员状态、购买验证和恢复购买的连接可靠性；仅匹配这两个接口，不改变 App Store 下载或 iCloud 同步的分流。
- ChatGPT/OpenAI 的登录、接口、静态资源、WebSocket、iOS 设备校验和 Google 登录链路统一使用 `PROXY` 与远程 DNS，避免规则模式下混用大陆直连 IP 和代理 IP。访问 `searchgpt.com`、`sora.com` 和 `www.sora.com` 时，首次跳转也使用代理与远程 DNS。
- GitHub 云端配置和远程规则使用的 `raw.githubusercontent.com`、`*.githubusercontent.com` 精确走 `PROXY`，避免大陆直连 GitHub Raw 时更新偶发失败；普通 GitHub 网站不会因此全部消耗代理流量。
- iOS 系统认证网页会话不再旁路 Shadowrocket；`auth.openai.com`、`setup.auth.openai.com`、`auth0.openai.com` 以及当前 Cloudflare 别名均有最优先代理兜底。
- Claude 登录、聊天和文件使用的 `claude.ai`、`claude.com`、`claude.app`、`anthropic.com`、`claudeusercontent.com`，以及交互卡片使用的 `claudemcpcontent.com`，都按父域名优先走 `PROXY` 与远程 DNS。[交互卡片开发指南](https://claude.com/docs/connectors/building/mcp-apps/getting-started) · [iPhone / iPad 交互卡片说明](https://support.claude.com/en/articles/13454812-use-interactive-connectors-in-claude)
- `claude.new`、`www.claude.new`、`clau.de` 和旧作品链接 `claude.site` 的第一跳也按主机名精确代理。
- Gemini、Google 登录及常用图片、视频和资源域名统一使用 `PROXY` 与远程 DNS。
- Steam 商店、登录、社区、聊天和网页静态资源使用 `PROXY` 与远程 DNS；游戏下载、客户端更新、直播/预告片媒体、用户图片及中国大陆内容节点优先 `DIRECT`，避免大型游戏和视频占用代理额度。游戏服务器流量未做整段代理，继续由直连兜底以降低延迟。
- Riot Mobile 的国际账号登录、配置、社交和战绩接口使用 `PROXY`。腾讯版《英雄联盟手游》国服相关服务、游戏下载和 Riot/LoL 公共静态资源优先 `DIRECT`。
- Apple Intelligence 和 Siri 的官方核心域名，以及本机记录中的新版 Siri AI 搜索接口 `api-siri-prod.apple.com`、云端处理入口 `ropes.apple.com` 和 `*.apple-carry-relay.cloudflare.com` 都走 `PROXY`；`*.siri.apple.com` 和地区判断主机 `gspe1-ssl.ls.apple.com` 也走代理。三个 iCloud Private Relay 主机及当前有效的三个 Apple DNS/Relay 别名固定走代理，不代理整个 `icloud.com` 或 `apple-dns.net`。使用新版 Siri AI 时请在 Shadowrocket 首页选择稳定的美国节点；分流无法修复苹果云端自身的连接故障。
- Apple 地图的已确认主机使用 `DIRECT`，但不会把整个 `ls.apple.com` 放行，避免未来未知的 Siri AI 主机从大陆出口连接。
- FaceTime、iMessage、Apple 推送和 Apple 的 `17.0.0.0/8` 网络使用 `DIRECT`。配置没有使用 UDP 3478 端口级直连，因为 ChatGPT Voice 也会使用这个端口。
- Apple TV、App Store、苹果系统更新以及 iCloud 照片和文件内容使用 `DIRECT`，避免大流量下载消耗代理额度。
- Apple Music 的歌曲、无损音频、资料和苹果 CDN 使用 `DIRECT`；切换中区或美区 Apple ID 不会改变分流结果。QQ 音乐、网易云、酷狗等国内音乐服务继续由国内规则直连。
- Apple 播客的苹果目录、封面、进度同步、苹果 CDN 和常见第三方节目托管平台使用 `DIRECT`；播客广告规则仍然优先于平台直连规则。
- 神州租车、雪球、主要中国大陆银行、银联和互联网银行的核心域名放在广告规则之前显式 `DIRECT`；雪球另有专用远程列表补充相关证券和基金域名。
- 微信支付、小程序和登录接口优先直连。微信图片、视频、文件和通话继续使用微信专用名单及 ASN 规则。微信与 QQ 内打开的外部链接按目标地址分流。通用中国大陆规则使用[不含客户端匹配的 China.list](https://github.com/blackmatrix7/ios_rule_script/blob/master/rule/Clash/China/China.list)。原名单中其他 26 条 `USER-AGENT` 直连规则保留在主配置内，随 V2 更新。
- 只给 UC 首页 `ucweb.com` 和百度地图文档资源 `mapopen-docs-assets.bj.bcebos.com` 增加精确直连例外。其他 UC 子域和共享存储主机仍受广告规则过滤。
- 国内 App 开屏广告和常见广告 SDK 使用 AdvertisingLite 远程规则在本机 `REJECT`，另保留两条优酷广告拦截规则。配置不启用 MITM，无需安装解密证书。
- 未匹配的站点最终使用 `DIRECT`。
- 百度、哔哩哔哩、高德、淘宝、微信、京东、国内视频、夸克等常用国内服务设置了显式 `DIRECT` 保护。

V2 使用阿里和腾讯的加密 DoH 作为本地 DNS，并提供局域网 IPv6 绕过；广告过滤使用一份 AdvertisingLite 远程规则。通用中国大陆规则放在通用海外代理规则之前，最终使用 `FINAL,DIRECT` 控制代理流量成本。

这里的 Apple TV 直连指苹果自有系统和内容服务。Apple TV 上的 YouTube、Netflix 等第三方应用仍会按照各自域名的规则决定直连或代理。

Apple 播客与 Apple TV 不同：公开播客的 RSS 和音频文件可以由节目发行方放在任意服务器。本仓库的 `Apple-Podcasts-Direct.list` 覆盖苹果服务和常见播客托管平台；若某个特定节目使用自己的独立音频域名，它仍可能按照通用规则连接，需要结合 Shadowrocket 请求记录补充该节目实际使用的域名。

如果 ChatGPT 在“全局路由 → 配置”下提示 `unsupported_country_region_territory`，请先更新并重新使用本配置，再完全退出 ChatGPT 后重新打开，并继续选择“使用 Google 登录”。若弹窗仍显示旧错误，请在 iOS 的 Safari 网站数据中删除 `openai` 和 `chatgpt` 记录后重试。若同一节点在全局代理下可用、配置模式不可用，请在 Shadowrocket 请求记录中确认 `auth.openai.com` 命中 `PROXY`，而不是 `DIRECT`。

分流配置只能控制网络出口，不能改变或隐藏 Apple ID / Google 账号地区、付款资料、手机号码、App Store 商店区、系统定位权限或服务商自己的风控记录。对于有地区限制的服务，完整代理规则只能降低因域名漏配而混用大陆直连 IP 的风险，不能保证账号不会被限制。

广告规则不会专门处理 YouTube 视频广告，也不包含 YouTube、Googlevideo 或 YTImg 等正常播放域名。命中广告规则的请求会在设备本地拒绝，不会消耗代理流量。个别 App 如果因误拦出现登录、支付或页面加载异常，应为对应域名增加直连白名单。

为保留淘宝闪购的活动入口，`unitacs.m.taobao.com` 和 `poplayer.template.alibaba.com` 已改为优先直连。通过共用接口下发的广告或设备上已有的缓存仍可能显示。

## 检测到代理的国内 App

`DIRECT` 只能让网络请求使用本地出口，不能隐藏 iOS 顶部的 VPN 状态或小火箭创建的隧道。神州租车和部分银行 App 如果直接检测 VPN 是否开启，即使其全部域名均为 `DIRECT`，仍可能显示“检测到手机打开了代理”。

可以使用苹果“快捷指令”中的“设置 VPN”操作自动处理：

1. 新建个人自动化，触发条件选择“App”，勾选神州租车和需要使用的银行 App，选择“已打开”。
2. 添加“设置 VPN”操作，选择断开 Shadowrocket，并设为立即运行。
3. 再创建一条相同 App 的“已关闭”自动化，添加“设置 VPN”并重新连接 Shadowrocket。
4. 如果系统的“设置 VPN”中没有显示 Shadowrocket，可使用 Shadowrocket 的 `shadowrocket://disconnect` 和 `shadowrocket://connect` URL 方案作为备选。

## 安全说明

本仓库不应加入机场订阅地址、节点密码、UUID、私钥或其他敏感凭据。节点订阅应继续在每台设备的 Shadowrocket 中单独管理。

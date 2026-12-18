# CQ iOS 云端构建

CQ 是独立、非官方的 Telegram 开源客户端。上游代码及许可证保留，禁止冒用 Telegram 官方证书或品牌。

| 设置 | 值 |
|---|---|
| 应用显示名称 | CQ |
| Bundle ID | `je.cq.tg` |
| 独立 URL scheme | `cq` |
| Xcode / Bazel | 读取 `versions.json` |
| GitHub runner | `xcode-27` (Apple Silicon) |

## 手机操作

在 GitHub 仓库的 Actions → CQ iOS Cloud Build → Run workflow（master 分支）选择：

- preflight：检查 Xcode、配置及源码，不需要 Apple 签名或 Telegram API 凭据。
- simulator：完整模拟器编译，使用无效的占位 API 凭据，仅供编译检查。生成的模拟器 IPA **不能安装在 iPhone**。
- testflight：在所有独立品牌、签名和 App Store Connect 配置就绪后，编译并上传签名 IPA 至 App Store Connect。仅 master 可执行。不会自动提交 App Store 审核或公开发布 IPA。

初次编译可能耗时很久或超过标准 runner 的可用磁盘空间/内存；请先运行 preflight，再运行 simulator。当前构建需要真实 GitHub Actions 验证。

## Codemagic 免费备选构建

仓库根目录的 `codemagic.yaml` 增加手动 `cq-simulator` 流程：个人账户的 Mac mini M2，Xcode 27.1，最多 120 分钟。它不配置自动触发、付费功能、Apple 签名或真实 Telegram 凭据。

1. 在 [Codemagic](https://codemagic.io/) 注册或登录个人账户，保持免费方案，不添加付款方式。
2. Add application → HTTPS/SSH → Public repository，填入 `https://github.com/1004cq/CQ.git`。无需安装 GitHub App 或提供 GitHub token。
3. 选择 iOS（原生）/ YAML配置，完成应用的添加。Start new build → `master` → `cq-simulator`。
4. 构建会检查固定 Xcode 版本、CQ 图标在真机和模拟器的平台兼容性，然后完整下载依赖并通过 Bazel 编译。成功后生成 `CQ-simulator.ipa`；模拟器版本不可以安装到真机。
5. 2026-12-16 起个人账户的免费 Mac mini M2 额度为每月 250 分钟（以 Codemagic 账户显示的最新限额为准）。完整编译可能需要一小时以上，请先确认剩余额度；免费机器可能排队。

原 GitHub Actions 签名分发流程保留。Codemagic 模拟器工作流仍无凭据，已在构建 #3 成功验证全部 12,107 个动作。

### Codemagic 真机签名与 TestFlight（单独手动启动）

新增 `cq-testflight` 工作流，仍使用 Mac mini M2 和固定版本 Xcode，最长 120 分钟。正式发起前：

1. 在 Codemagic 独立配置 Apple Developer Portal integration，名称为 `CQ-Codemagic`，使用专用 App Store Connect API key（最小必要权限）；不要复制 GitHub 的签名密钥，也不提交 P8/P12 到仓库。
2. 在 Code signing identities 配置有效的 Apple Distribution 证书和 7 个 App Store provisioning profiles。构建按 `je.cq.tg` 与扩展 bundle ID 筛选，并检查签名身份、有效期、主应用 App Group 和生产推送 entitlement。需要一个同样的有效签名身份覆盖全部 profiles。
3. 在 CQ 应用的私密环境变量区创建 `cq-device` 组，填写 `CQ_API_ID`、`CQ_API_HASH`、`CQ_TEAM_ID`、`CQ_APPSTORE_ID`；选择 Secret 保护敏感值。App Store Connect API 密钥由专用 integration 提供。仅在审查独立品牌、隐私和条款提示并确认内部测试授权后设置 `CQ_RELEASE_BRANDING_READY=true`。
4. 核对个人免费额度，再手动选择 master 与 `cq-testflight`。确认没有付费或最高优先级选项。工作流前置拒绝缺失凭据、缺失 profile 或未确认品牌审查的构建。
5. 工作流使用 Bazel `release_arm64` 生成签名 IPA，验证真实设备平台、App 名称、Bundle ID 和代码签名后，只上传到 App Store Connect；不发布公开 IPA、不自动提交 App Store、不邀请外部测试者。待苹果处理完成，在 App Store Connect 的 TestFlight 中加入自己的内部测试人员。
6. 不设置跨构建共享缓存或签名产物上传。完成或失败后的清理脚本删除 CQ 私密构建目录；若取消或超时，依赖 Codemagic 临时构建机器回收。配置已通过静态检查，尚需真实签名构建验证。

## Apple Developer 和 Telegram 准备

1. 在 [Telegram API](https://my.telegram.org/apps) 申请自己的 API ID / API Hash；不要用官方 API ID 或示例 ID 登录。
2. 在 [Certificates, Identifiers & Profiles](https://developer.apple.com/account/resources/identifiers/list) 注册明确的 App ID：`je.cq.tg`，启用 Push Notifications、App Groups；创建 app group `group.je.cq.tg`。
3. 注册以下扩展的 App ID，并依据真实 entitlement 配置其能力及 App Group。为主 app 和各扩展生成 App Store Distribution provisioning profile（不是 Development、企业或 Ad Hoc）。
4. 创建/导出 Apple Distribution 证书及对应私钥的 P12；若没有 Mac，可以在可信环境中创建 CSR/密钥，或使用现有的证书私钥。勿使用共享的网上签名服务。
5. 在 [App Store Connect](https://appstoreconnect.apple.com/apps) 创建 CQ 应用（Bundle ID `je.cq.tg`），记录数字 Apple ID；创建最小权限的适用 App Store Connect API Key。
6. 在 GitHub Settings → Environments 创建 `cq-signing`，部署分支限制为 master；只在这个 environment 中添加 Secrets。仓库是公开的，绝不能把证书、配置、profile、P8 或密码提交到仓库或发在聊天里。对所有可修改 CI 的人员限制权限，审查源码和上游依赖再签名。
7. CQ 构建会从已提交的自定义 PNG 生成主图标并替换所有备用图标。先执行 preflight 并检查模拟器中的实际图标、确认 App 内品牌和隐私提示均独立、确认 Telegram API 条款、GPL 许可证与 App Store 审核要求。完成后才设置 environment variable `CQ_RELEASE_BRANDING_READY=true`。

### GitHub Environment Secrets

| 名称 | 内容 |
|---|---|
| CQ_API_ID | 自己的 Telegram API ID |
| CQ_API_HASH | 自己的 Telegram API Hash |
| CQ_TEAM_ID | 10 位 Apple Team ID |
| CQ_APPSTORE_ID | App Store Connect 数字 Apple ID（不是 Bundle ID） |
| CQ_CERT_P12_B64 | Apple Distribution P12 的 Base64 |
| CQ_CERT_PASSWORD | 对应 P12 密码 |
| CQ_ASC_KEY_ID | App Store Connect API Key ID |
| CQ_ASC_ISSUER_ID | App Store Connect Issuer ID |
| CQ_ASC_PRIVATE_KEY | 原始 P8 文本（完整含头尾） |

| Profile secret（各自文件 Base64） | App ID |
|---|---|
| CQ_PROFILE_MAIN | je.cq.tg |
| CQ_PROFILE_SHARE | je.cq.tg.Share |
| CQ_PROFILE_NOTIFICATION_CONTENT | je.cq.tg.NotificationContent |
| CQ_PROFILE_NOTIFICATION_SERVICE | je.cq.tg.NotificationService |
| CQ_PROFILE_INTENTS | je.cq.tg.SiriIntents |
| CQ_PROFILE_WIDGET | je.cq.tg.Widget |
| CQ_PROFILE_BROADCAST_UPLOAD | je.cq.tg.BroadcastUpload |

每个 profile 的 Base64 单独存储，以降低超出 GitHub secret 长度限制的概率。当前不嵌入 Watch 或 WidgetRuntime 扩展（需要额外的 profile）。不公开上传签名 IPA，TestFlight 由 Apple 分发。签名模式的配置、证书与描述文件仅写入临时目录或临时钥匙串；任务结束清理。不使用含证书或 API 配置的 Actions cache。

## 当前范围

已修改显示名称及构建用 Bundle ID，增加手动 cloud build、独立配置生成、profile 验证及 TestFlight 上传步骤。上游的 Swift target / 可执行文件名仍为 Telegram（保持构建兼容性），不影响 iOS 主屏幕显示名与 Bundle ID。主图标采用用户提供的 `build-system/CQ/CQ-AppIcon.png`（1024×1024，不含透明通道）；`prepare.py` 调用 `branding.py` 生成独立的 `CQAppIcon.xcassets`，并按原尺寸统一替换备用图标与旧图标资源。在 macOS 云端 preflight 中使用 actool 校验实际图标目录。首次启动已改为独立 CQ 欢迎页：直接使用 CQ 图标、0.7 秒原图淡入与轻微上浮缩放、支持系统 Reduce Motion，对 Telegram API 的非官方客户端身份作显著提示，并提供 CQ 隐私说明及 Telegram 官方隐私政策入口。保留上游登录、语言选择和账号连接流程；实际模拟器动效、真机运行及隐私审查仍需验证，签名上传门槛保持。Apple 账号付费本身不等于已准备好签名证书、profiles 或 API 权限。


### CQ 首次启动视觉检查（上传前）

- 预期：用户指定的 `CQ-AppIcon.png`（来自 `https://me.cq.je/CQ.png`）在桌面与欢迎页使用同源图，欢迎页 logo 从向下 10pt、90% 缩放和透明状态在约 0.7 秒内轻微上浮、淡入到原尺寸；文字与按钮位置不跟随缩放。开启「减少动态效果」时直接显示静态 Logo。滚动应能访问大字模式下的所有说明和按钮。
- 在实际模拟器录制首次启动的帧，按 `AGENTS.md` 运行 `tools/animation_sheet.py` 审核；检查 logo、明暗模式、大字、完整免责声明、两个隐私链接和进入手机号登录页。当前只有静态源代码检查，不能将动画称为已通过运行验证。
- [CQ 隐私说明](CQ-PRIVACY.md) 和 [GPLv2 许可证](LICENSE) 已补充。Telegram iOS 的官方许可为 GPL v2 或后续版本，上游和第三方许可保留。隐私说明不宣称全面安全审计；内部测试前核对继承的 SDK、数据流、Apple 隐私申报和服务条款，之后才能设置品牌就绪变量。
- TestFlight 仅内部测试；不要将 CQ 或其素材冒充 Telegram 官方。App Store Connect 的产品描述也应突出 CQ 是接入 Telegram API 的非官方第三方客户端。

## CQ login-time network management review

- Fresh install: open the welcome screen's Proxy & Stable Connection button; confirm the same fixed entry in the proxy list reached after a login timeout.
- Select the fixed entry before Telegram authorization; verify live transport status, disabled managed-service activation while no production provisioner is configured, and the back-to-proxy-list action. Test editing/sharing user-owned proxies independently.
- Record simulator UI frames for both paths and inspect small phones, iPad and large accessibility text. No publication until the production credential gateway, server adapter, actual route switching, and signed device tests are reviewed.

## 私有 Ad Hoc 真机 IPA

`cq-adhoc` 仅用于开发者本人已登记的 iPhone 测试，不上传 TestFlight 或 App Store，不解除正式发布门槛。
使用同一 Apple Distribution 证书及单设备专用的七项 Ad Hoc 描述文件（引用名 `cq-adhoc-*`）；在 Codemagic 的私有 `cq-adhoc-device` 组中配置 Secret `CQ_ADHOC_DEVICE_SHA256`（登记 UDID 转为大写并去掉首尾空白后计算 SHA-256）。不要把 UDID、凭据、profile 或 IPA 放进公开仓库。
工作流使用免费 M2，手动 master 启动，最多 120 分钟。签名时以及 IPA 解包后验证七项 profile 的 Bundle ID、Team ID、有效期、分发类型、主应用推送和 App Group 权限，并确保每一项仅包含该设备。仅在所有签名验证通过后将 `CQ.ipa` 作为 Codemagic 产物；不发送公共链接或外部通知。私有测试不代表自动稳定连接已部署，也不等同于公开发布审核。

# CQ 隐私说明 / CQ privacy notice

**CQ 是独立、非官方的 Telegram 开源客户端。** CQ 使用 Telegram API 连接 Telegram 的通信服务，不代表 Telegram 官方，也不由 Telegram 运营。本文说明 CQ 当前测试版本的预期数据用途，不能代替 Telegram 的服务政策，也不是对继承的全部代码或依赖项的独立安全审计。

## 中文

- **账号与通信：** CQ 使用 Telegram API 进行登录、会话同步、消息收发和通话。Telegram 服务处理账号、云端聊天与相关服务数据。Telegram 的秘密聊天与云端聊天具有不同的数据存储模式，请参阅官方隐私政策，不能把普通云端聊天视为秘密聊天。
- **设备数据和权限：** 客户端会在设备上保存运行所需的会话、设置、缓存等信息。联系人同步、照片、摄像头、麦克风和通知等功能可能涉及相应的系统权限；请根据需要授权，可通过 iOS 设置管理权限。也可在应用设置管理联系人同步、缓存及账户会话。
- **服务与第三方：** CQ 基于 Telegram iOS 源码；此次 CQ 独立品牌改动没有新增自建账号服务器、广告 SDK 或数据上传接口。继承的 Telegram 服务、网络功能及系统服务仍可能按照各自的政策处理数据。Apple TestFlight 可按照其服务设置提供测试诊断和反馈；不要在反馈中包含验证码、私钥或聊天内容。
- **代理：** 使用代理时，代理运营者可能获得连接的 IP 地址、时间和流量元数据。网络管理查看当前连接状态，并复用现有检测机制，仅探测当前已启用的代理。CQ 自营服务入口暂未接入实际凭据服务或自动路由；若未来上线，将另行告知连接元数据和短期凭据的用途。登录前可访问网络管理；该入口不会要求提供 Telegram 手机号、验证码或会话给 CQ 自营服务。代理设置页仍可能主动检测已保存的服务器；请仅添加可信服务器。\n- **安全：** 请仅使用自己的 Telegram 账号；不要向他人提供验证码或两步验证密码。当前版本是内部测试版本，尚未完成独立安全审计，请勿用于敏感或关键用途。
- **数据管理：** 可以通过 Telegram 的隐私与安全、数据与存储、设备/会话设置管理相关服务数据。删除 CQ 客户端不等于删除 Telegram 云端账号。
- **联系：** 项目问题可在 [CQ 仓库](https://github.com/1004cq/CQ) 反馈。公开问题区请勿提交个人资料、登录凭据或私密消息。

## English

CQ is an independent, unofficial client using the Telegram API, not an official Telegram product.

- **Account and communications:** The Telegram service processes account and cloud-chat data when you sign in, synchronize conversations, send messages, or use calling features. Cloud chats and secret chats have different storage models; consult the Telegram privacy policy.
- **Device data and permissions:** The client stores session information, settings and caches on the device as needed to operate. Features may request iOS permissions for contacts, photos, the camera, microphone or notifications. Manage permissions in iOS Settings and review contact syncing, caches and sessions in the app.
- **Services:** This CQ branding change adds no custom account server, advertising SDK or data-upload endpoint. Inherited Telegram, networking and system functionality remains subject to their own policies. Apple TestFlight may process testing diagnostics and feedback according to its settings.
- **Proxies:** A proxy operator may see connection IP addresses, timing and traffic metadata. The Network Management screen observes transport status and reuses the existing probe for the enabled proxy only. The built-in CQ managed-service row is not connected to a live credential endpoint or automatic routing. Before enabling the service, CQ will explain the use of connection metadata and temporary credentials. Network Management is accessible before signing in; CQ's managed-service entry does not require Telegram phone numbers, login codes or sessions. The existing proxy editor may test saved servers; only add ones you trust.\n- **Beta safety:** This internal beta has not had an independent security audit. Never disclose login codes, two-step verification passwords, or private messages in public feedback. Removing the app does not delete your Telegram cloud account.
- **Contact:** See [the CQ source repository](https://github.com/1004cq/CQ) for project feedback. Do not post personal data or credentials in public issues.

## Source and service policies / 源码及服务政策

- [CQ source code / CQ 源码](https://github.com/1004cq/CQ)
- [Telegram iOS upstream / 上游](https://github.com/TelegramMessenger/Telegram-iOS)
- [Telegram Privacy Policy / Telegram 隐私政策](https://telegram.org/privacy)
- [Telegram API Terms / Telegram API 条款](https://core.telegram.org/api/terms)
- [upstream licensing / 上游许可](https://telegram.org/apps)：Telegram for iOS is distributed under GNU GPL version 2 or later. See [LICENSE](LICENSE) and the existing third-party license notices. CQ keeps the source available; Telegram trademarks remain their respective owner's property.

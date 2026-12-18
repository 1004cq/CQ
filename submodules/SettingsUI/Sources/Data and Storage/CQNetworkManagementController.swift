import Foundation
import UIKit
import Display
import SwiftSignalKit
import TelegramCore
import TelegramPresentationData
import ItemListUI
import AccountContext

public func cqNetworkManagementTitle(strings: PresentationStrings) -> String {
    return strings.baseLanguageCode.lowercased().hasPrefix("zh") ? "网络管理" : "Network Management"
}

// The managed service is not a user-owned proxy and never enters ProxySettings.servers.
func cqManagedConnectionTitle(strings: PresentationStrings) -> String {
    return strings.baseLanguageCode.lowercased().hasPrefix("zh") ? "CQ 稳定连接" : "CQ Stable Connection"
}

func cqManagedConnectionSetupStatus(strings: PresentationStrings) -> String {
    // Until the provisioner and node-side authentication are configured, never
    // show "Automatic", a checkmark or a working enable switch.
    return strings.baseLanguageCode.lowercased().hasPrefix("zh") ? "服务待接入" : "Setup required"
}

private struct CQNetworkManagementEntry: ItemListNodeEntry {
    enum Kind: Equatable {
        case header
        case value
        case proxy
        case managedSwitch
        case data
        case note
    }

    var stableId: Int
    var section: ItemListSectionId
    var theme: PresentationTheme
    var kind: Kind
    var title: String
    var value: String = ""

    static func == (lhs: CQNetworkManagementEntry, rhs: CQNetworkManagementEntry) -> Bool {
        return lhs.stableId == rhs.stableId && lhs.section == rhs.section
            && lhs.theme === rhs.theme && lhs.kind == rhs.kind
            && lhs.title == rhs.title && lhs.value == rhs.value
    }

    static func < (lhs: CQNetworkManagementEntry, rhs: CQNetworkManagementEntry) -> Bool {
        return lhs.stableId < rhs.stableId
    }

    func item(presentationData: ItemListPresentationData, arguments: Any) -> ListViewItem {
        let arguments = arguments as! CQNetworkManagementArguments
        switch self.kind {
        case .header:
            return ItemListSectionHeaderItem(presentationData: presentationData, text: self.title, sectionId: self.section)
        case .value:
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, title: self.title, label: self.value, sectionId: self.section, style: .blocks, disclosureStyle: .none, action: nil)
        case .managedSwitch:
            // No activation until a verified provisioning service is integrated.
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: self.title, value: false, enableInteractiveChanges: false, enabled: false, sectionId: self.section, style: .blocks, updated: { _ in })
        case .proxy:
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, title: self.title, label: self.value, sectionId: self.section, style: .blocks, action: arguments.openProxy)
        case .data:
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, title: self.title, label: self.value, sectionId: self.section, style: .blocks, action: arguments.openData)
        case .note:
            return ItemListTextItem(presentationData: presentationData, text: .plain(self.title), sectionId: self.section)
        }
    }
}

private struct CQNetworkManagementArguments {
    let openProxy: () -> Void
    let openData: () -> Void
}

/// Reports the account transport engine's state without requiring authorization.
/// Proxy settings are shared upstream; this screen never changes them automatically.
public func cqNetworkManagementController(context: AccountContext) -> ViewController {
    return cqNetworkManagementController(
        accountManager: context.sharedContext.accountManager,
        sharedContext: context.sharedContext,
        context: context,
        network: context.account.network,
        presentationData: context.sharedContext.currentPresentationData.with { $0 },
        updatedPresentationData: context.sharedContext.presentationData,
        openedFromProxyList: false
    )
}

/// The login-time proxy sheet uses UnauthorizedAccount.network and the same
/// account manager. An authorized AccountContext is needed only for data settings.
func cqNetworkManagementController(
    accountManager: AccountManager<TelegramAccountManagerTypes>,
    sharedContext: SharedAccountContext,
    context: AccountContext?,
    network: Network,
    presentationData: PresentationData,
    updatedPresentationData: Signal<PresentationData, NoError>,
    openedFromProxyList: Bool
) -> ViewController {
    let proxySettings = accountManager.sharedData(keys: [SharedDataKeys.proxySettings])
    |> map { sharedData -> ProxySettings in
        return sharedData.entries[SharedDataKeys.proxySettings]?.get(ProxySettings.self) ?? .defaultSettings
    }
    |> distinctUntilChanged

    // Only check an already enabled proxy, not inactive saved endpoints.
    // The existing proxy editor remains the explicit place to test all saved proxies.
    let statusesContext = ProxyServersStatuses(network: network, servers: proxySettings
    |> map { settings -> [ProxyServerSettings] in
        if settings.enabled, let server = settings.activeServer {
            return [server]
        }
        return []
    })

    var pushControllerImpl: ((ViewController) -> Void)?
    var backToProxyList: (() -> Void)?
    let arguments = CQNetworkManagementArguments(openProxy: {
        if openedFromProxyList {
            backToProxyList?()
        } else {
            pushControllerImpl?(proxySettingsController(accountManager: accountManager, sharedContext: sharedContext, context: context, network: network, mode: .default, presentationData: presentationData, updatedPresentationData: updatedPresentationData))
        }
    }, openData: {
        if let context {
            pushControllerImpl?(dataAndStorageController(context: context))
        }
    })

    let signal = combineLatest(updatedPresentationData, proxySettings, statusesContext.statuses(), network.connectionStatus)
    |> map { presentationData, settings, statuses, connectionStatus -> (ItemListControllerState, (ItemListNodeState, Any)) in
        let strings = presentationData.strings
        let theme = presentationData.theme
        let zh = strings.baseLanguageCode.lowercased().hasPrefix("zh")
        let tr: (String, String) -> String = { chinese, english in zh ? chinese : english }

        let status: String
        let route: String
        switch connectionStatus {
        case .waitingForNetwork:
            status = tr("等待网络", "Waiting for network")
            route = "—"
        case let .connecting(_, issues):
            status = issues ? tr("代理连接异常", "Proxy connection issue") : tr("正在连接", "Connecting")
            route = tr("尚未连接", "Not connected")
            // The address is only the attempted route, not a connected route.
        case let .updating(proxyAddress):
            status = tr("正在同步", "Synchronizing")
            route = proxyAddress == nil ? tr("直连", "Direct") : tr("代理", "Proxy")
        case let .online(proxyAddress):
            status = tr("已连接", "Connected")
            route = proxyAddress == nil ? tr("直连", "Direct") : tr("代理", "Proxy")
        }

        let configuredRoute: String
        var probe = "—"
        var callProxy = tr("未启用", "Off")
        if settings.enabled, let server = settings.activeServer {
            switch server.connection {
            case .socks5:
                configuredRoute = "SOCKS5"
                if settings.useForCalls {
                    callProxy = tr("已配置", "Configured")
                }
            case .mtp:
                configuredRoute = "MTProto"
            case .web:
                configuredRoute = "WEB"
            }
            if case .web = server.connection {
                probe = tr("不支持检测", "Not tested")
            } else {
                switch statuses[server] ?? .checking {
                case .checking:
                    probe = tr("检测中", "Checking")
                case .notAvailable:
                    probe = tr("不可用", "Unavailable")
                case let .available(seconds):
                    if seconds.isFinite, seconds > 0.0, seconds < 3600.0 {
                        let milliseconds = Int((seconds * 1000.0).rounded())
                        probe = milliseconds == 0 ? "<1 ms" : "\(milliseconds) ms"
                    }
                }
            }
        } else {
            configuredRoute = tr("未使用应用代理", "No app proxy")
        }

        var entries: [CQNetworkManagementEntry] = [
            .init(stableId: 0, section: 0, theme: theme, kind: .header, title: tr("实时连接", "LIVE CONNECTION")),
            .init(stableId: 1, section: 0, theme: theme, kind: .value, title: tr("状态", "Status"), value: status),
            .init(stableId: 2, section: 0, theme: theme, kind: .value, title: tr("当前路线", "Route"), value: route),
            .init(stableId: 3, section: 0, theme: theme, kind: .value, title: tr("已配置代理", "Configured proxy"), value: configuredRoute),
            .init(stableId: 4, section: 0, theme: theme, kind: .value, title: tr("代理探测延迟", "Proxy probe"), value: probe),
            .init(stableId: 5, section: 0, theme: theme, kind: .note, title: tr("延迟是已配置代理的检测结果，不代表直连或通话延迟。直连暂不显示延迟。", "Proxy probe time does not measure direct or call latency. Direct latency is not measured.")),
            .init(stableId: 6, section: 1, theme: theme, kind: .header, title: tr("CQ 自营服务", "CQ MANAGED SERVICE")),
            .init(stableId: 7, section: 1, theme: theme, kind: .value, title: cqManagedConnectionTitle(strings: strings), value: cqManagedConnectionSetupStatus(strings: strings)),
            .init(stableId: 8, section: 1, theme: theme, kind: .managedSwitch, title: tr("自动稳定连接", "Automatic stability")),
            .init(stableId: 9, section: 1, theme: theme, kind: .note, title: tr("稳定连接是 CQ 自带的服务项目，无法删除或编辑、分享凭据。暂未接入凭据服务；可继续手动使用自己的代理。", "CQ Stable Connection is a built-in service entry. It cannot be deleted, edited or shared. The credential service is not connected yet; you can still use your own proxy.")),
            .init(stableId: 10, section: 2, theme: theme, kind: .header, title: tr("连接设置", "CONNECTION SETTINGS")),
            .init(stableId: 11, section: 2, theme: theme, kind: .proxy, title: openedFromProxyList ? tr("返回代理列表", "Back to proxy list") : tr("代理设置", "Proxy settings"), value: "")
        ]
        if context != nil {
            entries.append(.init(stableId: 12, section: 2, theme: theme, kind: .value, title: tr("通话代理", "Call proxy"), value: callProxy))
        }
        entries.append(.init(stableId: 13, section: 2, theme: theme, kind: .note, title: tr("仅使用你信任的代理。代理服务运营者可能获取连接的 IP 地址、时间和流量信息；这不是系统 VPN。", "Only use proxies you trust. Proxy operators may see connection IP addresses, timing and traffic information. This is not a system VPN.")))
        if context != nil {
            entries.append(.init(stableId: 14, section: 3, theme: theme, kind: .header, title: tr("数据用量", "DATA USAGE")))
            entries.append(.init(stableId: 15, section: 3, theme: theme, kind: .data, title: tr("自动下载与流量", "Downloads and data"), value: ""))
        }
        let controllerState = ItemListControllerState(presentationData: ItemListPresentationData(presentationData), title: .text(cqNetworkManagementTitle(strings: strings)), leftNavigationButton: nil, rightNavigationButton: nil, backNavigationButton: ItemListBackButton(title: strings.Common_Back), animateChanges: false)
        let listState = ItemListNodeState(presentationData: ItemListPresentationData(presentationData), entries: entries, style: .blocks, animateChanges: false)
        return (controllerState, (listState, arguments))
    }

    let controller = ItemListController(presentationData: ItemListPresentationData(presentationData), updatedPresentationData: updatedPresentationData |> map(ItemListPresentationData.init(_:)), state: signal, tabBarItem: nil)
    pushControllerImpl = { [weak controller] child in
        (controller?.navigationController as? NavigationController)?.pushViewController(child)
    }
    backToProxyList = { [weak controller] in
        controller?.dismiss()
    }
    return controller
}

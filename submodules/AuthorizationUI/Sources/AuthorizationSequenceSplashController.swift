import Foundation
import UIKit
import Display
import AsyncDisplayKit
import TelegramCore
import SwiftSignalKit
import TelegramPresentationData
import AuthorizationUtils

/// CQ's independently branded welcome screen. Telegram authentication and localization
/// are delegated to the same account engine as in the upstream client.
public final class AuthorizationSequenceSplashController: ViewController {
    private var controllerNode: AuthorizationSequenceSplashControllerNode {
        return self.displayNode as! AuthorizationSequenceSplashControllerNode
    }

    private let accountManager: AccountManager<TelegramAccountManagerTypes>
    private let account: UnauthorizedAccount
    private let theme: PresentationTheme
    private let openUrl: (String) -> Void
    private let welcomeView: CQWelcomeView

    private var validLayout: ContainerViewLayout?
    private var alternativeLocalizationCode: String?
    private var isActivatingLocalization = false

    var nextPressed: ((PresentationStrings?) -> Void)?
    var proxySettingsPressed: (() -> Void)?

    private let suggestedLocalization = Promise<SuggestedLocalizationInfo?>()
    private let suggestionDisposable = MetaDisposable()
    private let activateLocalizationDisposable = MetaDisposable()

    init(accountManager: AccountManager<TelegramAccountManagerTypes>, account: UnauthorizedAccount, theme: PresentationTheme, openUrl: @escaping (String) -> Void) {
        self.accountManager = accountManager
        self.account = account
        self.theme = theme
        self.openUrl = openUrl
        self.welcomeView = CQWelcomeView(theme: theme)

        super.init(navigationBarPresentationData: nil)

        self._hasGlassStyle = true
        self.supportedOrientations = ViewControllerSupportedOrientations(regularSize: .all, compactSize: .portrait)
        self.statusBar.statusBarStyle = theme.intro.statusBarStyle.style

        self.welcomeView.primaryButton.addTarget(self, action: #selector(self.startInEnglish), for: .touchUpInside)
        self.welcomeView.alternativeButton.addTarget(self, action: #selector(self.startInSuggestedLanguage), for: .touchUpInside)
        self.welcomeView.privacyButton.addTarget(self, action: #selector(self.openCQPrivacy), for: .touchUpInside)
        self.welcomeView.telegramPrivacyButton.addTarget(self, action: #selector(self.openTelegramPrivacy), for: .touchUpInside)
        self.welcomeView.proxySettingsButton.addTarget(self, action: #selector(self.openProxySettings), for: .touchUpInside)

        self.suggestedLocalization.set(.single(nil)
        |> then(TelegramEngineUnauthorized(account: self.account).localization.currentlySuggestedLocalization(extractKeys: ["Login.ContinueWithLocalization"])))
        self.suggestionDisposable.set((self.suggestedLocalization.get()
        |> deliverOnMainQueue).start(next: { [weak self] localization in
            guard let self else {
                return
            }
            guard let localization, let available = localization.availableLocalizations.first, available.languageCode != "en" else {
                self.alternativeLocalizationCode = nil
                self.welcomeView.setAlternativeTitle(nil)
                return
            }
            var title = "Continue in " + available.localizedTitle
            for entry in localization.extractedEntries {
                if case let .string(key, value) = entry, key == "Login.ContinueWithLocalization" {
                    title = value
                    break
                }
            }
            self.alternativeLocalizationCode = available.languageCode
            self.welcomeView.setAlternativeTitle(title)
        }))
    }

    required init(coder aDecoder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    deinit {
        self.suggestionDisposable.dispose()
        self.activateLocalizationDisposable.dispose()
    }

    public override func loadDisplayNode() {
        self.displayNode = AuthorizationSequenceSplashControllerNode(theme: self.theme)
        self.displayNodeDidLoad()
    }

    // CQ uses the navigation controller's normal transition rather than the
    // upstream animated paper-plane tour's snapshot handoff.
    func animateIn() {
        self.welcomeView.playLogoIntro()
    }

    var buttonFrame: CGRect {
        return self.welcomeView.primaryButton.convert(self.welcomeView.primaryButton.bounds, to: self.displayNode.view)
    }

    var buttonTitle: String {
        return self.welcomeView.primaryButton.configuration?.title ?? ""
    }

    var animationSnapshot: UIView? {
        return nil
    }

    var textSnaphot: UIView? {
        return nil
    }

    private func introFrame(layout: ContainerViewLayout) -> CGRect {
        let (bandMinX, bandWidth) = authorizationContentBand(layout: layout)
        let top = max(0.0, layout.safeInsets.top)
        let bottom = max(0.0, layout.safeInsets.bottom)
        return CGRect(x: bandMinX, y: top, width: max(0.0, bandWidth), height: max(0.0, layout.size.height - top - bottom))
    }

    private func addWelcomeIfNeeded() {
        if self.welcomeView.superview == nil {
            if let layout = self.validLayout {
                self.welcomeView.frame = self.introFrame(layout: layout)
            } else {
                self.welcomeView.frame = self.displayNode.view.bounds
            }
            self.displayNode.view.addSubview(self.welcomeView)
        }
    }

    public override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        self.addWelcomeIfNeeded()
    }

    public override func containerLayoutUpdated(_ layout: ContainerViewLayout, transition: ContainedViewLayoutTransition) {
        super.containerLayoutUpdated(layout, transition: transition)
        self.validLayout = layout
        self.controllerNode.containerLayoutUpdated(layout, navigationBarHeight: 0.0, transition: transition)
        self.addWelcomeIfNeeded()
        // Lay out at the final size. Do not animate text bounds during rotation.
        self.welcomeView.frame = self.introFrame(layout: layout)
    }

    @objc private func startInEnglish() {
        self.activateLocalization("en")
    }

    @objc private func startInSuggestedLanguage() {
        if let code = self.alternativeLocalizationCode {
            self.activateLocalization(code)
        }
    }

    @objc private func openProxySettings() {
        self.proxySettingsPressed?()
    }

    @objc private func openCQPrivacy() {
        self.openUrl("https://github.com/1004cq/CQ/blob/master/CQ-PRIVACY.md")
    }

    @objc private func openTelegramPrivacy() {
        self.openUrl("https://telegram.org/privacy")
    }

    private func setActivatingLocalization(_ value: Bool) {
        self.isActivatingLocalization = value
        self.welcomeView.setButtonsEnabled(!value)
    }

    private func activateLocalization(_ code: String) {
        guard !self.isActivatingLocalization else {
            return
        }
        self.setActivatingLocalization(true)
        let currentCode = self.accountManager.transaction { transaction -> String in
            if let current = transaction.getSharedData(SharedDataKeys.localizationSettings)?.get(LocalizationSettings.self) {
                return current.primaryComponent.languageCode
            } else {
                return "en"
            }
        }
        let suggestedCode = self.suggestedLocalization.get()
        |> map { localization -> String? in
            return localization?.availableLocalizations.first?.languageCode
        }
        
        let _ = (combineLatest(currentCode, suggestedCode)
        |> take(1)
        |> deliverOnMainQueue).start(next: { [weak self] currentCode, suggestedCode in
            guard let strongSelf = self else {
                return
            }
            
            if let suggestedCode = suggestedCode {
                _ = TelegramEngineUnauthorized(account: strongSelf.account).localization.markSuggestedLocalizationAsSeenInteractively(languageCode: suggestedCode).start()
            }
            
            if currentCode == code {
                strongSelf.setActivatingLocalization(false)
                strongSelf.pressNext(strings: nil)
                return
            }
            
            let accountManager = strongSelf.accountManager
            
            strongSelf.activateLocalizationDisposable.set(TelegramEngineUnauthorized(account: strongSelf.account).localization.downloadAndApplyLocalization(accountManager: accountManager, languageCode: code).start(completed: {
                let _ = (accountManager.transaction { transaction -> PresentationStrings? in
                    let localizationSettings: LocalizationSettings?
                    if let current = transaction.getSharedData(SharedDataKeys.localizationSettings)?.get(LocalizationSettings.self) {
                        localizationSettings = current
                    } else {
                        localizationSettings = nil
                    }
                    let stringsValue: PresentationStrings
                    if let localizationSettings = localizationSettings {
                        stringsValue = PresentationStrings(primaryComponent: PresentationStrings.Component(languageCode: localizationSettings.primaryComponent.languageCode, localizedName: localizationSettings.primaryComponent.localizedName, pluralizationRulesCode: localizationSettings.primaryComponent.customPluralizationCode, dict: dictFromLocalization(localizationSettings.primaryComponent.localization)), secondaryComponent: localizationSettings.secondaryComponent.flatMap({ PresentationStrings.Component(languageCode: $0.languageCode, localizedName: $0.localizedName, pluralizationRulesCode: $0.customPluralizationCode, dict: dictFromLocalization($0.localization)) }), groupingSeparator: "")
                    } else {
                        stringsValue = defaultPresentationStrings
                    }
                    return stringsValue
                }
                |> deliverOnMainQueue).start(next: { strings in
                    self?.setActivatingLocalization(false)
                    self?.pressNext(strings: strings)
                })
            }))
        })
    }
    
    private func pressNext(strings: PresentationStrings?) {
        if let navigationController = self.navigationController, navigationController.viewControllers.last === self {
            self.nextPressed?(strings)
        }
    }
}

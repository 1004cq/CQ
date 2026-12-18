import Foundation
import UIKit
import TelegramPresentationData

/// A static, scrollable, independently branded introduction. The logo is bundled
/// from the same user-supplied artwork as the home-screen icon; no network image
/// or upstream Telegram presentation animation is needed.
final class CQWelcomeView: UIView {
    let primaryButton = UIButton(type: .system)
    let alternativeButton = UIButton(type: .system)
    let privacyButton = UIButton(type: .system)
    let telegramPrivacyButton = UIButton(type: .system)
    let proxySettingsButton = UIButton(type: .system)
    private let logoView = UIImageView()
    private var didPlayLogoIntro = false

    init(theme: PresentationTheme) {
        super.init(frame: .zero)

        self.backgroundColor = theme.list.plainBackgroundColor
        let isChinese = Locale.preferredLanguages.first?.lowercased().hasPrefix("zh") ?? false

        let scroll = UIScrollView()
        scroll.translatesAutoresizingMaskIntoConstraints = false
        scroll.contentInsetAdjustmentBehavior = .never
        scroll.showsVerticalScrollIndicator = true
        scroll.alwaysBounceVertical = false
        self.addSubview(scroll)

        let contentView = UIView()
        contentView.translatesAutoresizingMaskIntoConstraints = false
        scroll.addSubview(contentView)

        let logoContainer = UIView()
        logoContainer.translatesAutoresizingMaskIntoConstraints = false
        let logoView = self.logoView
        logoView.translatesAutoresizingMaskIntoConstraints = false
        logoView.contentMode = .scaleAspectFit
        logoView.clipsToBounds = true
        logoView.layer.cornerRadius = 24.0
        logoView.isAccessibilityElement = false
        if let path = Bundle.main.path(forResource: "CQWelcomeLogo", ofType: "png"),
           let image = UIImage(contentsOfFile: path) {
            logoView.image = image
        } else {
            // A text-only fallback is preferable to showing another brand.
            logoView.backgroundColor = theme.list.itemCheckColors.fillColor
            let fallback = UILabel()
            fallback.translatesAutoresizingMaskIntoConstraints = false
            fallback.text = "CQ"
            fallback.textAlignment = .center
            fallback.textColor = theme.list.itemCheckColors.foregroundColor
            fallback.font = UIFont.systemFont(ofSize: 36.0, weight: .semibold)
            fallback.isAccessibilityElement = false
            logoView.addSubview(fallback)
            NSLayoutConstraint.activate([
                fallback.leadingAnchor.constraint(equalTo: logoView.leadingAnchor),
                fallback.trailingAnchor.constraint(equalTo: logoView.trailingAnchor),
                fallback.topAnchor.constraint(equalTo: logoView.topAnchor),
                fallback.bottomAnchor.constraint(equalTo: logoView.bottomAnchor)
            ])
        }
        logoContainer.addSubview(logoView)
        NSLayoutConstraint.activate([
            logoContainer.heightAnchor.constraint(equalToConstant: 112.0),
            logoView.widthAnchor.constraint(equalToConstant: 112.0),
            logoView.heightAnchor.constraint(equalTo: logoView.widthAnchor),
            logoView.centerXAnchor.constraint(equalTo: logoContainer.centerXAnchor),
            logoView.centerYAnchor.constraint(equalTo: logoContainer.centerYAnchor)
        ])

        let title = Self.makeLabel("CQ", style: .largeTitle, color: theme.list.itemPrimaryTextColor, alignment: .center)
        title.accessibilityTraits.insert(.header)
        title.accessibilityIdentifier = "CQ.Welcome.Title"
        let disclosure = Self.makeLabel(
            isChinese ? "独立非官方 Telegram 客户端，使用 Telegram API 和 Telegram 通信服务。" :
                "An independent, unofficial client using the Telegram API and messaging service.",
            style: .headline,
            color: theme.list.itemPrimaryTextColor,
            alignment: .center
        )
        disclosure.accessibilityIdentifier = "CQ.Welcome.Disclosure"

        let notice = Self.makeLabel(
            isChinese ? "账号、云端聊天等数据由 Telegram 服务处理。你可以在 iOS 设置管理联系人、相机等权限。请在登录前阅读隐私说明。" :
                "Telegram processes account and cloud-chat data. Manage device permissions in iOS Settings. Read the privacy notices before signing in.",
            style: .subheadline,
            color: theme.list.itemSecondaryTextColor,
            alignment: .natural
        )
        notice.accessibilityIdentifier = "CQ.Welcome.PrivacyNotice"

        Self.configureLink(self.privacyButton, title: isChinese ? "CQ 隐私说明与开源代码" : "CQ privacy notice and source code", theme: theme)
        Self.configureLink(self.telegramPrivacyButton, title: isChinese ? "Telegram 隐私政策" : "Telegram privacy policy", theme: theme)
        self.privacyButton.accessibilityIdentifier = "CQ.Welcome.PrivacyLink"
        self.telegramPrivacyButton.accessibilityIdentifier = "CQ.Welcome.TelegramPrivacyLink"

        let privacyCard = UIStackView(arrangedSubviews: [notice, self.privacyButton, self.telegramPrivacyButton])
        privacyCard.axis = .vertical
        privacyCard.alignment = .fill
        privacyCard.spacing = 4.0
        privacyCard.isLayoutMarginsRelativeArrangement = true
        privacyCard.layoutMargins = UIEdgeInsets(top: 16.0, left: 16.0, bottom: 12.0, right: 16.0)
        privacyCard.layer.cornerRadius = 18.0
        privacyCard.layer.borderWidth = 1.0
        privacyCard.layer.borderColor = theme.list.itemSecondaryTextColor.withAlphaComponent(0.25).cgColor

        var primaryConfiguration = UIButton.Configuration.filled()
        primaryConfiguration.title = isChinese ? "使用英语继续" : "Continue in English"
        primaryConfiguration.baseBackgroundColor = theme.list.itemCheckColors.fillColor
        primaryConfiguration.baseForegroundColor = theme.list.itemCheckColors.foregroundColor
        primaryConfiguration.cornerStyle = .large
        primaryConfiguration.contentInsets = NSDirectionalEdgeInsets(top: 16.0, leading: 16.0, bottom: 16.0, trailing: 16.0)
        self.primaryButton.configuration = primaryConfiguration
        self.primaryButton.accessibilityIdentifier = "Auth.Welcome.StartButton"
        self.primaryButton.titleLabel?.numberOfLines = 0
        self.primaryButton.heightAnchor.constraint(greaterThanOrEqualToConstant: 54.0).isActive = true

        Self.configureLink(self.alternativeButton, title: "", theme: theme)
        self.alternativeButton.accessibilityIdentifier = "Auth.Welcome.AlternativeLanguage"
        self.alternativeButton.isHidden = true

        // Available before submitting a phone number, even when Telegram is unreachable.
        Self.configureLink(self.proxySettingsButton, title: isChinese ? "代理与稳定连接" : "Proxy & Stable Connection", theme: theme)
        self.proxySettingsButton.contentHorizontalAlignment = .center
        self.proxySettingsButton.accessibilityIdentifier = "CQ.Welcome.ProxySettings"

        let stack = UIStackView(arrangedSubviews: [
            logoContainer, title, disclosure, privacyCard, self.primaryButton, self.alternativeButton, self.proxySettingsButton
        ])
        stack.translatesAutoresizingMaskIntoConstraints = false
        stack.axis = .vertical
        stack.alignment = .fill
        stack.spacing = 14.0
        stack.setCustomSpacing(4.0, after: title)
        stack.setCustomSpacing(22.0, after: disclosure)
        stack.setCustomSpacing(22.0, after: privacyCard)
        contentView.addSubview(stack)

        // Center the layout on larger screens, while allowing all content,
        // including the privacy links and button, to scroll at large text sizes.
        let preferredWidth = stack.widthAnchor.constraint(equalTo: contentView.widthAnchor, constant: -48.0)
        preferredWidth.priority = .defaultHigh
        let preferredHeight = contentView.heightAnchor.constraint(equalTo: scroll.frameLayoutGuide.heightAnchor)
        preferredHeight.priority = .defaultLow
        NSLayoutConstraint.activate([
            scroll.topAnchor.constraint(equalTo: self.topAnchor),
            scroll.bottomAnchor.constraint(equalTo: self.bottomAnchor),
            scroll.leadingAnchor.constraint(equalTo: self.leadingAnchor),
            scroll.trailingAnchor.constraint(equalTo: self.trailingAnchor),

            contentView.topAnchor.constraint(equalTo: scroll.contentLayoutGuide.topAnchor),
            contentView.bottomAnchor.constraint(equalTo: scroll.contentLayoutGuide.bottomAnchor),
            contentView.leadingAnchor.constraint(equalTo: scroll.contentLayoutGuide.leadingAnchor),
            contentView.trailingAnchor.constraint(equalTo: scroll.contentLayoutGuide.trailingAnchor),
            contentView.widthAnchor.constraint(equalTo: scroll.frameLayoutGuide.widthAnchor),
            contentView.heightAnchor.constraint(greaterThanOrEqualTo: scroll.frameLayoutGuide.heightAnchor),
            preferredHeight,

            stack.centerXAnchor.constraint(equalTo: contentView.centerXAnchor),
            stack.centerYAnchor.constraint(equalTo: contentView.centerYAnchor),
            stack.topAnchor.constraint(greaterThanOrEqualTo: contentView.topAnchor, constant: 24.0),
            stack.bottomAnchor.constraint(lessThanOrEqualTo: contentView.bottomAnchor, constant: -24.0),
            stack.widthAnchor.constraint(lessThanOrEqualToConstant: 420.0),
            preferredWidth
        ])
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    override func didMoveToWindow() {
        super.didMoveToWindow()
        if self.window != nil {
            self.playLogoIntro()
        }
    }

    /// The original artwork stays intact. Only the image view moves and fades.
    /// Always settle at identity; respect the system Reduce Motion preference.
    func playLogoIntro() {
        guard !self.didPlayLogoIntro, self.window != nil else {
            return
        }
        self.didPlayLogoIntro = true
        guard !UIAccessibility.isReduceMotionEnabled else {
            self.logoView.transform = .identity
            self.logoView.alpha = 1.0
            return
        }

        self.logoView.alpha = 0.0
        self.logoView.transform = CGAffineTransform(translationX: 0.0, y: 10.0).scaledBy(x: 0.9, y: 0.9)
        UIView.animate(withDuration: 0.7, delay: 0.0,
                       options: [.curveEaseOut, .beginFromCurrentState, .allowUserInteraction],
                       animations: {
            self.logoView.alpha = 1.0
            self.logoView.transform = .identity
        })
    }

    private static func makeLabel(_ text: String, style: UIFont.TextStyle, color: UIColor, alignment: NSTextAlignment) -> UILabel {
        let label = UILabel()
        label.text = text
        label.font = UIFont.preferredFont(forTextStyle: style)
        label.adjustsFontForContentSizeCategory = true
        label.textColor = color
        label.textAlignment = alignment
        label.numberOfLines = 0
        label.setContentCompressionResistancePriority(.required, for: .vertical)
        return label
    }

    private static func configureLink(_ button: UIButton, title: String, theme: PresentationTheme) {
        var configuration = UIButton.Configuration.plain()
        configuration.title = title
        configuration.baseForegroundColor = theme.list.itemAccentColor
        configuration.contentInsets = NSDirectionalEdgeInsets(top: 10.0, leading: 4.0, bottom: 10.0, trailing: 4.0)
        button.configuration = configuration
        button.titleLabel?.numberOfLines = 0
        button.contentHorizontalAlignment = .leading
        button.heightAnchor.constraint(greaterThanOrEqualToConstant: 44.0).isActive = true
    }

    func setAlternativeTitle(_ title: String?) {
        var configuration = self.alternativeButton.configuration ?? .plain()
        configuration.title = title
        self.alternativeButton.configuration = configuration
        self.alternativeButton.isHidden = title == nil
    }

    func setButtonsEnabled(_ enabled: Bool) {
        self.primaryButton.isEnabled = enabled
        self.alternativeButton.isEnabled = enabled
    }
}

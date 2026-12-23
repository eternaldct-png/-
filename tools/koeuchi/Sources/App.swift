// メニューバー常駐・ショートカット・録音・貼り付け。
import AppKit
import AVFoundation
import Carbon.HIToolbox
import ServiceManagement
import UniformTypeIdentifiers

/// どのアプリを使っていても効くショートカット。Carbon の仕組みなので入力監視の権限は要らない。
final class HotKey {
    struct Choice { let title: String; let keyCode: Int; let modifiers: Int }
    static let choices = [
        Choice(title: "⌃⌥D", keyCode: kVK_ANSI_D, modifiers: controlKey | optionKey),
        Choice(title: "⌃⌥V", keyCode: kVK_ANSI_V, modifiers: controlKey | optionKey),
        Choice(title: "fn＋F5", keyCode: kVK_F5, modifiers: 0),
    ]
    var onPress: () -> Void = {}
    var onRelease: () -> Void = {}
    private var reference: EventHotKeyRef?

    init() {
        var types = [kEventHotKeyPressed, kEventHotKeyReleased].map {
            EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32($0))
        }
        InstallEventHandler(GetApplicationEventTarget(), { _, event, context in
            let key = Unmanaged<HotKey>.fromOpaque(context!).takeUnretainedValue()
            if GetEventKind(event) == UInt32(kEventHotKeyPressed) { key.onPress() } else { key.onRelease() }
            return noErr
        }, types.count, &types, Unmanaged.passUnretained(self).toOpaque(), nil)
    }

    func register(_ choice: Choice) -> Bool {
        if let reference { UnregisterEventHotKey(reference) }
        reference = nil
        let id = EventHotKeyID(signature: 0x4B4F_4555, id: 1)
        return RegisterEventHotKey(UInt32(choice.keyCode), UInt32(choice.modifiers), id,
                                   GetApplicationEventTarget(), 0, &reference) == noErr
    }
}

/// 画面下に出る小さな表示。入力中のアプリからフォーカスを奪わない。
@MainActor final class Overlay {
    private let label = NSTextField(wrappingLabelWithString: "")
    private let panel = NSPanel(contentRect: .zero, styleMask: [.borderless, .nonactivatingPanel],
                                backing: .buffered, defer: true)
    private var hideTask: Task<Void, Never>?

    init() {
        let background = NSVisualEffectView()
        background.material = .hudWindow
        background.state = .active
        background.wantsLayer = true
        background.layer?.cornerRadius = 14
        label.font = .systemFont(ofSize: 16)
        label.maximumNumberOfLines = 3
        label.lineBreakMode = .byTruncatingHead
        background.addSubview(label)
        panel.contentView = background
        panel.level = .statusBar
        panel.isOpaque = false
        panel.backgroundColor = .clear
        panel.ignoresMouseEvents = true
        panel.hidesOnDeactivate = false
        panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
    }

    func show(_ text: String, hideAfter seconds: Double? = nil) {
        hideTask?.cancel()
        // 長く話したときは、最後のほうだけを見せる
        label.stringValue = text.count > 90 ? "…" + text.suffix(90) : text
        let width: CGFloat = 560
        let height = label.sizeThatFits(NSSize(width: width - 40, height: 200)).height
        label.frame = NSRect(x: 20, y: 14, width: width - 40, height: height)
        if let screen = NSScreen.main?.visibleFrame {
            panel.setFrame(NSRect(x: screen.midX - width / 2, y: screen.minY + 60, width: width, height: height + 28),
                           display: true)
        }
        panel.orderFrontRegardless()
        guard let seconds else { return }
        hideTask = Task {
            try? await Task.sleep(for: .seconds(seconds))
            if !Task.isCancelled { panel.orderOut(nil) }
        }
    }

    func hide() { hideTask?.cancel(); panel.orderOut(nil) }
}

@MainActor final class AppDelegate: NSObject, NSApplicationDelegate, NSMenuDelegate {
    private enum State { case idle, starting, recording, finishing }
    private static let maxSeconds = 600.0

    private let statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
    private let hotKey = HotKey()
    private let overlay = Overlay()
    private var state = State.idle { didSet { updateIcon() } }
    private var format: AVAudioFormat?
    private var engine: AVAudioEngine?
    private var session: LiveSession?
    private var pressedAt = Date.distantPast
    private var releasedEarly = false
    private var limitTask: Task<Void, Never>?
    private var configurationObserver: NSObjectProtocol?
    private var lastText = ""

    private var choiceIndex: Int {
        get { min(max(UserDefaults.standard.integer(forKey: "hotKey"), 0), HotKey.choices.count - 1) }
        set { UserDefaults.standard.set(newValue, forKey: "hotKey") }
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        updateIcon()
        let menu = NSMenu()
        menu.delegate = self
        statusItem.menu = menu
        hotKey.onPress = { [weak self] in MainActor.assumeIsolated { self?.pressed() } }
        hotKey.onRelease = { [weak self] in MainActor.assumeIsolated { self?.released() } }
        registerHotKey()
        // 貼り付け（⌘V の代行）に必要な権限。無くてもコピーまでは動く
        _ = AXIsProcessTrustedWithOptions(["AXTrustedCheckOptionPrompt": true] as CFDictionary)
        Task {
            _ = await AVCaptureDevice.requestAccess(for: .audio)
            await prepare()
        }
    }

    private func prepare() async {
        overlay.show("準備しています…（初回は日本語モデルをダウンロードします）")
        do {
            format = try await Transcription.prepare()
            overlay.show("準備ができました。\(HotKey.choices[choiceIndex].title) で話せます", hideAfter: 3)
        } catch {
            overlay.show("準備に失敗しました：\(error.localizedDescription)", hideAfter: 8)
        }
    }

    private func registerHotKey() {
        let choice = HotKey.choices[choiceIndex]
        if !hotKey.register(choice) {
            overlay.show("\(choice.title) は他のアプリが使っています。メニューから変えてください", hideAfter: 6)
        }
    }

    private func updateIcon() {
        let name = switch state {
        case .idle: "mic"
        case .starting, .recording: "mic.fill"
        case .finishing: "ellipsis"
        }
        let image = NSImage(systemSymbolName: name, accessibilityDescription: "コエウチ")
        statusItem.button?.image = image
        statusItem.button?.contentTintColor = state == .recording ? .systemRed : nil
    }

    // MARK: ショートカット（1回押すと開始・もう1回で終了。押したまま話して離しても終了）

    private func pressed() {
        switch state {
        case .idle:
            pressedAt = Date()
            releasedEarly = false
            Task { await start() }
        case .recording: Task { await stop(paste: true) }
        case .starting, .finishing: break
        }
    }

    private func released() {
        guard Date().timeIntervalSince(pressedAt) > 0.6 else { return }
        if state == .recording { pressedAt = .distantFuture; Task { await stop(paste: true) } }
        if state == .starting { releasedEarly = true }
    }

    // MARK: 録音

    private func start() async {
        guard state == .idle else { return }
        state = .starting
        guard await AVCaptureDevice.requestAccess(for: .audio) else {
            return fail("マイクが許可されていません。システム設定 → プライバシーとセキュリティ → マイク で許可してください")
        }
        if format == nil { await prepare() }
        guard let format else { state = .idle; return }

        let engine = AVAudioEngine()
        let input = engine.inputNode.outputFormat(forBus: 0)
        guard AVCaptureDevice.default(for: .audio) != nil, input.sampleRate > 0, input.channelCount > 0 else {
            return fail("マイクが見つかりません。蓋を閉じているときは外付けマイクやイヤホンが必要です")
        }
        let session = LiveSession(format: format) { [weak self] text in
            Task { @MainActor in
                if self?.state == .recording { self?.overlay.show("🎙 " + text) }
            }
        }
        Self.installTap(on: engine.inputNode, format: input, session: session)
        do {
            engine.prepare()
            try engine.start()
        } catch {
            engine.inputNode.removeTap(onBus: 0)
            Task { _ = try? await session.finish() }
            return fail("録音を始められませんでした：\(error.localizedDescription)")
        }
        self.engine = engine
        self.session = session
        state = .recording
        overlay.show("🎙 話してください")
        // イヤホンの抜き差しなどで録音が切れたら、そこまでを文字にしてコピーする
        configurationObserver = NotificationCenter.default.addObserver(
            forName: .AVAudioEngineConfigurationChange, object: engine, queue: .main
        ) { [weak self] _ in
            Task { @MainActor in
                // 開始直後にも通知が来ることがあるので、本当に止まったときだけ終える
                if self?.engine?.isRunning == false { await self?.stop(paste: false) }
            }
        }
        limitTask = Task {
            try? await Task.sleep(for: .seconds(Self.maxSeconds))
            if !Task.isCancelled { await stop(paste: false) }
        }
        if releasedEarly { await stop(paste: true) }
    }

    /// 音声スレッドで呼ばれるので、MainActor の外で組み立てる
    nonisolated private static func installTap(on node: AVAudioInputNode, format: AVAudioFormat, session: LiveSession) {
        node.installTap(onBus: 0, bufferSize: 2048, format: format) { buffer, _ in session.feed(buffer) }
    }

    private func stop(paste: Bool) async {
        guard state == .recording, let session else { return }
        state = .finishing
        limitTask?.cancel()
        if let configurationObserver { NotificationCenter.default.removeObserver(configurationObserver) }
        configurationObserver = nil
        engine?.inputNode.removeTap(onBus: 0)
        engine?.stop()
        engine = nil
        self.session = nil
        do {
            let text = Replacements.apply(to: try await session.finish())
            guard !text.isEmpty else {
                return fail(session.isSilent
                    ? "マイクから音が来ていません。蓋を閉じているときは外付けマイクやイヤホンが必要です"
                    : "言葉を聞き取れませんでした")
            }
            lastText = text
            if paste, AXIsProcessTrusted() {
                await Self.pasteToFrontApp(text)
                overlay.hide()
            } else {
                Self.copy(text)
                overlay.show("コピーしました。⌘V で貼り付けられます", hideAfter: 4)
            }
            state = .idle
        } catch {
            fail("文字起こしに失敗しました：\(error.localizedDescription)")
        }
    }

    private func fail(_ message: String) {
        overlay.show(message, hideAfter: 6)
        state = .idle
    }

    // MARK: 貼り付け

    private static func copy(_ text: String) {
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(text, forType: .string)
    }

    /// クリップボード経由で貼り付け、元の中身を戻す。
    private static func pasteToFrontApp(_ text: String) async {
        let board = NSPasteboard.general
        let saved = (board.pasteboardItems ?? []).map { item in
            let copy = NSPasteboardItem()
            for type in item.types { if let data = item.data(forType: type) { copy.setData(data, forType: type) } }
            return copy
        }
        copy(text)
        let change = board.changeCount
        // ショートカットの ⌃⌥ が押されたままだと ⌘V にならないので、離すのを待つ
        for _ in 0..<40 {
            if CGEventSource.flagsState(.combinedSessionState).isDisjoint(with: [.maskControl, .maskAlternate, .maskShift]) { break }
            try? await Task.sleep(for: .milliseconds(25))
        }
        let source = CGEventSource(stateID: .combinedSessionState)
        for down in [true, false] {
            let event = CGEvent(keyboardEventSource: source, virtualKey: CGKeyCode(kVK_ANSI_V), keyDown: down)
            event?.flags = .maskCommand
            event?.post(tap: .cghidEventTap)
        }
        try? await Task.sleep(for: .milliseconds(500))
        if board.changeCount == change, !saved.isEmpty {
            board.clearContents()
            board.writeObjects(saved)
        }
    }

    // MARK: メニュー

    func menuNeedsUpdate(_ menu: NSMenu) {
        menu.removeAllItems()
        func add(_ title: String, _ action: Selector?, on: Bool = false, tag: Int = 0, to target: NSMenu? = nil) {
            let item = NSMenuItem(title: title, action: action, keyEquivalent: "")
            item.target = self
            item.state = on ? .on : .off
            item.tag = tag
            (target ?? menu).addItem(item)
        }
        add(state == .recording ? "話し終わる" : "話して入力する（\(HotKey.choices[choiceIndex].title)）", #selector(toggleFromMenu))
        add("音声・動画ファイルを文字にする…", #selector(chooseFile))
        if !lastText.isEmpty { add("直前の文字をもう一度コピー", #selector(copyLast)) }
        menu.addItem(.separator())
        let keys = NSMenu()
        for (i, choice) in HotKey.choices.enumerated() {
            add(choice.title, #selector(changeHotKey), on: i == choiceIndex, tag: i, to: keys)
        }
        let keysItem = NSMenuItem(title: "ショートカット", action: nil, keyEquivalent: "")
        keysItem.submenu = keys
        menu.addItem(keysItem)
        add("言葉の置き換えを編集…", #selector(editDictionary))
        add("ログイン時に起動", #selector(toggleLogin), on: SMAppService.mainApp.status == .enabled)
        if !AXIsProcessTrusted() { add("⚠️ 自動で貼り付けるための許可を開く…", #selector(openAccessibility)) }
        menu.addItem(.separator())
        add("コエウチを終了", #selector(quit))
    }

    @objc private func toggleFromMenu() {
        pressedAt = .distantFuture
        Task { state == .recording ? await stop(paste: true) : await start() }
    }

    @objc private func copyLast() { Self.copy(lastText) }

    @objc private func changeHotKey(_ item: NSMenuItem) { choiceIndex = item.tag; registerHotKey() }

    @objc private func editDictionary() {
        do {
            try Replacements.createIfMissing()
            NSWorkspace.shared.open(Replacements.url)
        } catch { overlay.show("置き換えの一覧を作れませんでした：\(error.localizedDescription)", hideAfter: 6) }
    }

    @objc private func toggleLogin() {
        do {
            if SMAppService.mainApp.status == .enabled { try SMAppService.mainApp.unregister() }
            else { try SMAppService.mainApp.register() }
        } catch { overlay.show("設定できませんでした：\(error.localizedDescription)", hideAfter: 6) }
    }

    @objc private func openAccessibility() {
        NSWorkspace.shared.open(URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility")!)
    }

    @objc private func quit() { NSApp.terminate(nil) }

    @objc private func chooseFile() {
        NSApp.activate()
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.audio, .movie]
        guard panel.runModal() == .OK, let url = panel.url else { return }
        overlay.show("文字にしています：\(url.lastPathComponent)")
        Task {
            do {
                let started = Date()
                let text = Replacements.apply(to: try await Transcription.transcribe(file: url))
                guard !text.isEmpty else { return overlay.show("言葉を聞き取れませんでした", hideAfter: 5) }
                lastText = text
                let output = Self.freeTextURL(for: url)
                try text.write(to: output, atomically: true, encoding: .utf8)
                NSWorkspace.shared.open(output)
                overlay.show(String(format: "できました（%.1f秒）：", Date().timeIntervalSince(started)) + output.lastPathComponent, hideAfter: 5)
            } catch {
                overlay.show("文字にできませんでした：\(error.localizedDescription)", hideAfter: 8)
            }
        }
    }

    /// 元のファイルの隣に保存する。同じ名前があれば番号を付け、上書きしない。
    private static func freeTextURL(for url: URL) -> URL {
        let base = url.deletingPathExtension().path
        var candidate = base + ".txt"
        var number = 2
        while FileManager.default.fileExists(atPath: candidate) { candidate = "\(base) \(number).txt"; number += 1 }
        return URL(fileURLWithPath: candidate)
    }
}

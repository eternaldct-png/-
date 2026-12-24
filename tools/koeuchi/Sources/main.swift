// 引数なし: メニューバーに常駐。
// --file <音声>: 文字にして標準出力へ。--live-file <音声>: マイクと同じ経路で文字にする（テスト用）。
import AppKit
import AVFoundation

let arguments = CommandLine.arguments

if arguments.count == 3, ["--file", "--live-file"].contains(arguments[1]) {
    let url = URL(fileURLWithPath: arguments[2])
    let live = arguments[1] == "--live-file"
    Task.detached {
        do {
            let raw: String
            let module = try await Transcription.makeTranscriber(live: live)
            FileHandle.standardError.write(Data("エンジン: \(type(of: module))\n".utf8))
            if live {
                let format = try await Transcription.prepare()
                let session = LiveSession(format: format) { _ in }
                let file = try AVAudioFile(forReading: url)
                while file.framePosition < file.length {
                    let buffer = AVAudioPCMBuffer(pcmFormat: file.processingFormat, frameCapacity: 2048)!
                    try file.read(into: buffer)
                    if buffer.frameLength == 0 { break }
                    session.feed(buffer)
                }
                raw = try await session.finish()
            } else {
                raw = try await Transcription.transcribe(file: url)
            }
            print(Replacements.apply(to: raw))
            exit(0)
        } catch {
            FileHandle.standardError.write(Data("失敗: \(error.localizedDescription)\n".utf8))
            exit(1)
        }
    }
    dispatchMain()
}

MainActor.assumeIsolated {
    let app = NSApplication.shared
    let delegate = AppDelegate()
    app.delegate = delegate
    app.setActivationPolicy(.accessory)
    withExtendedLifetime(delegate) { app.run() }
}

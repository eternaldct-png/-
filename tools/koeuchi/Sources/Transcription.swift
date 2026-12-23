// 音声 → 文字。macOS 26 標準の SpeechAnalyzer だけを使う（音声は外に送らない）。
import AVFoundation
import Speech

struct KoeuchiError: LocalizedError {
    let errorDescription: String?
    init(_ message: String) { errorDescription = message }
}

enum Transcription {
    static func makeTranscriber(live: Bool) async throws -> SpeechTranscriber {
        guard SpeechTranscriber.isAvailable,
              let locale = await SpeechTranscriber.supportedLocale(equivalentTo: Locale(identifier: "ja-JP"))
        else { throw KoeuchiError("このMacでは標準の日本語文字起こしが使えません") }
        return SpeechTranscriber(
            locale: locale, transcriptionOptions: [],
            reportingOptions: live ? [.volatileResults, .fastResults] : [], attributeOptions: [])
    }

    /// 日本語モデルが無ければダウンロードし（初回だけ）、マイク音声の変換先の形式を返す。
    static func prepare() async throws -> AVAudioFormat {
        let transcriber = try await makeTranscriber(live: true)
        try await installModel(for: transcriber)
        guard let format = await SpeechAnalyzer.bestAvailableAudioFormat(compatibleWith: [transcriber])
        else { throw KoeuchiError("文字起こしの準備ができませんでした") }
        return format
    }

    private static func installModel(for transcriber: SpeechTranscriber) async throws {
        if let request = try await AssetInventory.assetInstallationRequest(supporting: [transcriber]) {
            try await request.downloadAndInstall()
        }
    }

    static func transcribe(file url: URL) async throws -> String {
        let transcriber = try await makeTranscriber(live: false)
        try await installModel(for: transcriber)
        var temporary: URL?
        defer { if let temporary { try? FileManager.default.removeItem(at: temporary) } }
        let audio: AVAudioFile
        do { audio = try AVAudioFile(forReading: url) } catch {
            // 動画などは音声だけを取り出してから読む
            let extracted = try await extractAudio(from: url)
            temporary = extracted
            audio = try AVAudioFile(forReading: extracted)
        }
        let analyzer = SpeechAnalyzer(modules: [transcriber])
        let results = Task {
            var text = ""
            for try await result in transcriber.results { text += String(result.text.characters) }
            return text
        }
        do {
            if let last = try await analyzer.analyzeSequence(from: audio) {
                try await analyzer.finalizeAndFinish(through: last)
            } else {
                await analyzer.cancelAndFinishNow()
            }
        } catch {
            results.cancel()
            throw error
        }
        return try await results.value
    }

    private static func extractAudio(from url: URL) async throws -> URL {
        guard let export = AVAssetExportSession(asset: AVURLAsset(url: url), presetName: AVAssetExportPresetAppleM4A)
        else { throw KoeuchiError("音声を読み取れないファイルです") }
        let output = FileManager.default.temporaryDirectory.appendingPathComponent("koeuchi-\(UUID().uuidString).m4a")
        try await export.export(to: output, as: .m4a)
        return output
    }
}

/// 音声を少しずつ受け取りながら文字にする。feed は音声スレッドから呼ばれる。
final class LiveSession: @unchecked Sendable {
    private let target: AVAudioFormat
    private let continuation: AsyncStream<AnalyzerInput>.Continuation
    private let work: Task<String, Error>
    private var converter: AVAudioConverter?
    private var peakLevel: Float = 0
    private let lock = NSLock()

    /// 音がほぼゼロのまま（マイクが切れている、蓋を閉じているなど）
    var isSilent: Bool { lock.withLock { peakLevel < 0.0005 } }

    init(format: AVAudioFormat, onPartial: @escaping @Sendable (String) -> Void) {
        target = format
        // 認識の準備中に話した言葉もここにたまるので、出だしが欠けない
        let (stream, continuation) = AsyncStream<AnalyzerInput>.makeStream()
        self.continuation = continuation
        work = Task {
            let transcriber = try await Transcription.makeTranscriber(live: true)
            let analyzer = SpeechAnalyzer(modules: [transcriber])
            let results = Task {
                var fixed = ""
                for try await result in transcriber.results {
                    let text = String(result.text.characters)
                    if result.isFinal { fixed += text; onPartial(fixed) } else { onPartial(fixed + text) }
                }
                return fixed
            }
            do {
                if let last = try await analyzer.analyzeSequence(stream) {
                    try await analyzer.finalizeAndFinish(through: last)
                } else {
                    await analyzer.cancelAndFinishNow()
                }
            } catch {
                results.cancel()
                throw error
            }
            return try await results.value
        }
    }

    func feed(_ buffer: AVAudioPCMBuffer) {
        lock.lock()
        defer { lock.unlock() }
        if let samples = buffer.floatChannelData {
            for i in stride(from: 0, to: Int(buffer.frameLength), by: 8) {
                peakLevel = max(peakLevel, abs(samples[0][i * buffer.stride]))
            }
        }
        if converter?.inputFormat != buffer.format {
            converter = AVAudioConverter(from: buffer.format, to: target)
            converter?.primeMethod = .none
        }
        guard let converter else { return }
        let ratio = target.sampleRate / buffer.format.sampleRate
        let capacity = AVAudioFrameCount((Double(buffer.frameLength) * ratio).rounded(.up)) + 16
        guard let output = AVAudioPCMBuffer(pcmFormat: target, frameCapacity: capacity) else { return }
        var consumed = false
        var error: NSError?
        converter.convert(to: output, error: &error) { _, status in
            if consumed { status.pointee = .noDataNow; return nil }
            consumed = true
            status.pointee = .haveData
            return buffer
        }
        if error == nil, output.frameLength > 0 { continuation.yield(AnalyzerInput(buffer: output)) }
    }

    func finish() async throws -> String {
        continuation.finish()
        return try await work.value
    }
}

/// 聞き間違いの置き換え（1行に「間違い=正しい表記」）。
enum Replacements {
    static let url = FileManager.default.homeDirectoryForCurrentUser
        .appendingPathComponent("Library/Application Support/Koeuchi/dictionary.txt")

    static func createIfMissing() throws {
        guard !FileManager.default.fileExists(atPath: url.path) else { return }
        try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        try """
        # 聞き間違いの置き換え。1行に「間違い=正しい表記」。保存すると次の入力から効きます。
        # 先頭が # の行は無視します。
        エターナルディクト=ETERNAL d.c.t

        """.write(to: url, atomically: true, encoding: .utf8)
    }

    static func apply(to text: String, rules: String? = nil) -> String {
        let source = rules ?? (try? String(contentsOf: url, encoding: .utf8)) ?? ""
        var result = text
        for line in source.split(whereSeparator: \.isNewline) where !line.hasPrefix("#") {
            let pair = line.split(separator: "=", maxSplits: 1).map { $0.trimmingCharacters(in: .whitespaces) }
            if pair.count == 2, !pair[0].isEmpty { result = result.replacingOccurrences(of: pair[0], with: pair[1]) }
        }
        return result.trimmingCharacters(in: .whitespacesAndNewlines)
    }
}

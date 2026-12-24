## コエウチ — 音声入力（tools/koeuchi、代表のMacで動かす）

どのアプリでも、話した言葉をカーソル位置に入れるメニューバー常駐アプリ（Swift）。使い方は `tools/koeuchi/README.md`。

- macOS 26 の `SpeechAnalyzer` / `SpeechTranscriber` だけを使う。外部ライブラリ・APIキー・通信なし（日本語モデルの初回ダウンロードを除く）
- `SpeechTranscriber` が使えない Mac では `DictationTranscriber` に自動で切り替わる
- 会議の録音・要約は `tools/meeting_notes`（キキトメ）の役割。こちらに足さない
- `Sources/Transcription.swift` が音声→文字と置き換え、`App.swift` が常駐・ショートカット・貼り付け、`main.swift` が入口と `--file` / `--live-file`
- 配布ファイルは作らず、`install.command` が代表のMacでビルドする（未署名アプリの警告を避けるため）
- Linux ではビルドできない。変更したら GitHub Actions の `Koeuchi Build`（macOS 26）でビルドと起動を確かめる。Apple シリコンのジョブは空き不足で取り消されることがある（Intel が通ればよい）
- 文字起こし・マイク入力・自動貼り付けは Actions では試せない（仮想 Mac は日本語モデルを取得できない）。文字起こしは `install.command` が代表のMacで `selftest.sh` を実行して確かめる

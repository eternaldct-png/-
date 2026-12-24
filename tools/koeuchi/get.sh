#!/bin/bash
# 必要なファイルだけをダウンロードして install.command を動かす（リポジトリ全体は取らない）。
# 画面の表示は最後に自動でコピーされるので、うまくいかないときはそのまま貼って相談できる。
REF="${KOEUCHI_REF:-claude/sharp-franklin-g7k7mk}"
BASE="https://raw.githubusercontent.com/eternaldct-png/-/$REF/tools/koeuchi"
DIR="$(mktemp -d)"
LOG="$(mktemp)"
trap 'rm -rf "$DIR" "$LOG"' EXIT

main() {
  mkdir -p "$DIR/Sources"
  echo "ダウンロードしています…"
  for file in install.command build.sh selftest.sh Info.plist Sources/main.swift Sources/App.swift Sources/Transcription.swift; do
    curl -fsSL --retry 2 "$BASE/$file" -o "$DIR/$file" || { echo "⚠️  $file をダウンロードできませんでした。"; return 1; }
  done
  chmod +x "$DIR"/*.command "$DIR"/*.sh
  "$DIR/install.command"
}

main 2>&1 | tee "$LOG"
code=${PIPESTATUS[0]}
pbcopy < "$LOG" && echo "📋 この表示をコピーしました。Claude に ⌘V で貼ってください。"
exit "$code"

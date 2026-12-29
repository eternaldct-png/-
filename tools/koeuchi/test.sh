#!/bin/bash
# Mac で動かすテスト: ビルド → 合成音声を文字にする → 常駐アプリが落ちないか
set -euo pipefail
cd "$(dirname "$0")"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
sw_vers; xcrun --show-sdk-version
./build.sh "$WORK"
APP="$WORK/コエウチ.app/Contents/MacOS/Koeuchi"

echo "── 常駐アプリの起動"
"$APP" & PID=$!
sleep 8
kill -0 "$PID" || { echo "起動直後に落ちた"; exit 1; }
kill "$PID"

echo "── 文字起こし"
code=0
./selftest.sh "$APP" || code=$?
# GitHub の仮想 Mac は日本語モデルを取得できない（2026-12 確認）。そのときだけ未確認として通す
[ "$code" != 2 ] || { echo "::warning::日本語モデルを取得できないため、文字起こしは未確認"; code=0; }
exit "$code"

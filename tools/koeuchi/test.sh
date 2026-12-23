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

[ -z "${BUILD_ONLY:-}" ] || { echo "✅ ビルドと起動だけ確認（文字起こしは未確認）"; exit 0; }

echo "── 文字起こし"
say -v '?' | grep ja_JP || true
say -v Kyoko -o "$WORK/a.aiff" "今日は新しいアプリを作りました。明日の会議は午後三時から始まります。資料の準備をお願いします。"
afinfo "$WORK/a.aiff" | grep duration
for mode in --file --live-file; do
  echo "$mode"
  time TEXT="$("$APP" $mode "$WORK/a.aiff")"
  echo "結果: $TEXT"
  for word in アプリ 会議 資料; do
    grep -q "$word" <<<"$TEXT" || { echo "「$word」が無い"; exit 1; }
  done
done
echo "✅ すべて通過"

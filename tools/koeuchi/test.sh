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

# check <言語> <声> <文章> <含まれるべき言葉...>  モデルを取得できない環境では 2 を返す
check() {
  local locale="$1" voice="$2" sentence="$3" mode text word; shift 3
  say -v "$voice" -o "$WORK/a.aiff" "$sentence"
  for mode in --file --live-file; do
    echo "$locale $mode"
    if ! text="$(KOEUCHI_LOCALE="$locale" "$APP" $mode "$WORK/a.aiff" 2>"$WORK/err")"; then
      cat "$WORK/err"
      grep -q "asset unavailable" "$WORK/err" && return 2
      return 1
    fi
    cat "$WORK/err"; echo "結果: $text"
    for word in "$@"; do grep -qi "$word" <<<"$text" || { echo "「$word」が無い"; return 1; }; done
  done
}

echo "── 文字起こし"
code=0
check ja-JP Kyoko "今日は新しいアプリを作りました。明日の会議は午後三時から始まります。資料の準備をお願いします。" アプリ 会議 資料 || code=$?
if [ "$code" = 2 ]; then
  echo "::warning::この環境では日本語モデルを取得できない。英語で処理の流れだけ確かめる（日本語は未確認）"
  code=0
  check en-US Samantha "Hello, today we have a meeting. Please prepare the documents before the meeting starts tomorrow morning." today meeting documents tomorrow || code=$?
fi
[ "$code" = 0 ] || exit 1
echo "✅ 完了"

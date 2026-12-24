#!/bin/bash
# 合成音声を文字にして確かめる。使い方: selftest.sh <Koeuchi 本体>
# 終了コード: 0=成功 1=失敗 2=日本語モデルを取得できない
APP="$1"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
say -v Kyoko -o "$TMP/a.aiff" "今日は新しいアプリを作りました。明日の会議は午後三時から始まります。資料の準備をお願いします。" || exit 1
# --file はファイル、--live-file はマイクと同じ経路
for mode in --file --live-file; do
  start=$(perl -MTime::HiRes=time -e 'print time')
  if ! text="$("$APP" $mode "$TMP/a.aiff" 2>"$TMP/err")"; then
    cat "$TMP/err"
    grep -q "asset unavailable" "$TMP/err" && exit 2
    exit 1
  fi
  cat "$TMP/err"
  perl -MTime::HiRes=time -e 'printf "%s  %.1f秒\n", $ARGV[1], time - $ARGV[0]' "$start" "$mode"
  echo "  結果: $text"
  for word in アプリ 会議 資料; do
    grep -q "$word" <<<"$text" || { echo "  「$word」が聞き取れていません"; exit 1; }
  done
done

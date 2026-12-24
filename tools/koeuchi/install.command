#!/bin/bash
# コエウチを入れる・更新する（ダブルクリックでも動く）
set -uo pipefail
cd "$(dirname "$0")" || exit 1
stop() { echo; echo "⚠️  $1"; exit 1; }

[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 26 ] ||
  stop "macOS 26 以降が必要です（いまは $(sw_vers -productVersion)）。システム設定 → 一般 → ソフトウェアアップデート を確認してください。"
if ! xcode-select -p >/dev/null 2>&1; then
  xcode-select --install
  stop "Apple の開発ツールが必要です。開いた画面で「インストール」を押し、終わったらもう一度このコマンドを実行してください。"
fi
SDK="$(xcrun --show-sdk-version 2>/dev/null)"
[ "${SDK%%.*}" -ge 26 ] 2>/dev/null ||
  stop "Apple の開発ツールが古いです（SDK ${SDK:-不明}）。ソフトウェアアップデートで Command Line Tools を更新してください。"

echo "コエウチを作っています（1分ほど）…"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
./build.sh "$WORK" || stop "作れませんでした。上のエラーを Claude に貼ってください。"

echo "合成音声で文字起こしを試しています（初回は日本語モデルのダウンロードに数分かかることがあります）…"
./selftest.sh "$WORK/コエウチ.app/Contents/MacOS/Koeuchi" ||
  echo "⚠️  テストがうまくいきませんでした。アプリは入れますが、上の表示を Claude に貼ってください。"

DEST="$HOME/Applications"
mkdir -p "$DEST"
pkill -x Koeuchi 2>/dev/null && sleep 1
rm -rf "$DEST/コエウチ.app"
mv "$WORK/コエウチ.app" "$DEST/" || stop "$DEST に置けませんでした。"
# 作り直すと前の許可が効かなくなるので、コエウチの分だけ消して聞き直してもらう
tccutil reset Accessibility net.eternaldct.koeuchi >/dev/null 2>&1
open "$DEST/コエウチ.app"
echo "✅ 入りました。画面の案内に沿って「マイク」と「アクセシビリティ」を許可してください。"

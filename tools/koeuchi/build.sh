#!/bin/bash
# コエウチ.app を作る。使い方: build.sh <出力フォルダ>
set -euo pipefail
OUT="${1:?出力フォルダを指定してください}"
cd "$(dirname "$0")"
APP="$OUT/コエウチ.app"
mkdir -p "$APP/Contents/MacOS"
cp Info.plist "$APP/Contents/Info.plist"
xcrun swiftc -O -swift-version 5 -target "$(uname -m)-apple-macos26.0" Sources/*.swift -o "$APP/Contents/MacOS/Koeuchi"
codesign --force --sign - "$APP"

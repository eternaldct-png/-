## /motion ページ（モーション動画の作例集）

「こんな動画がつくれます」を見せるショーケース。作例を追加・編集するときも **コード変更は不要**。

**設定ファイル:** `persona/motion_config.yaml`  
**動画置き場:** `src/static/motion/`（または YouTube / 外部の https:// URL）

### 仕組み
- `video`（mp4/webm）の作例は、画面に入ったものだけ読み込んで無音ループ自動再生し、画面外に出たら止める。タップで拡大（音あり・コントロール付き）。
- `youtube` の作例はサムネイル表示 → タップで YouTube（youtube-nocookie）を埋め込み再生。
- `video` も `youtube` も空の枠は「制作中」扱いで、公開ページには出ない。`/motion?preview=1` で制作中の枠も含めて確認できる。
- `page.contact_url` に公式LINEなどのURL（https://）を入れると「相談する」ボタンが表示される。空ならボタン非表示。

### 作例を追加するときに確認すること
1. どの枠か（`id`）/ 作例名 / カテゴリ
2. 縦横比 `"16:9"` `"9:16"` `"1:1"` `"4:5"`（**必ず `""` で囲む**）
3. 尺・用途（カードに表示される）
4. 動画ファイル（短いループ）か、YouTube のURL（長尺・音あり）か
5. サムネイル画像（`poster`、推奨）
6. 使用素材・BGM・出演者・クライアントの掲載許可が取れているか

### 動画ファイルのルール（Render無料プラン対策）
- `src/static/motion/` に置くのは **1本 3MB 以下の短いループ（15秒以内・720p・音なし）** に限る。合計 50MB を超えそうなら YouTube（限定公開）か外部ストレージに移す。
  （GitHub は 100MB 超のファイルを push できない。Render の無料枠は帯域を使い切ると全サービスが停止する）
- 長尺・音ありの作品（リリックビデオ・会社紹介など）は YouTube 限定公開にして `youtube:` にURLを貼る。
- 圧縮コマンド例（ffmpeg）:
  ```bash
  # 横長 → 720p・音なし・15秒
  ffmpeg -i in.mp4 -t 15 -vf "scale=-2:720" -c:v libx264 -crf 28 -preset slow -an -movflags +faststart out.mp4
  # 縦長（9:16）の場合は scale=720:-2
  # サムネイル（1秒地点）
  ffmpeg -ss 1 -i out.mp4 -frames:v 1 -q:v 3 out.jpg
  ```

### 現在の作例（全15枠に動画あり）
- 15枠すべてに、所属キャラ5体（`tools/motion_render/chars/`）をランダムに割り当てたサンプル動画（5〜13秒・各1.3MB以下・合計約12MB）とポスター画像を `src/static/motion/<id>.mp4 / .jpg` に配置済み。
- 動画は `tools/motion_render/` のスクリプトから書き出している。文字や色を変えて作り直す手順は `tools/motion_render/README.md`。
- 店名・価格・日付・名前（「LIVER NAME」「20XX」「〇〇ライブホール」など）はサンプル表記。インフォグラフィックの数値には「※数値はイメージです」を表示している。
- `tests/test_motion_page.py` が、YAML に書いた動画・ポスターの実在と 3MB 以下であることをチェックする。

### ホームページ（eternaldct.net）への掲載
- ホームページの `motion.html`（動画制作・作例集）とトップの紹介枠に、同じ作例を載せている
  （`eternaldct-png/ETERNAL-` の `eternaldct-new-site/`。動画・ポスターは `assets/motion/` にコピーして使う。Render には依存しない）。
- 作例を追加・変更したら、このリポジトリで `python tools/motion_render/export_homepage.py <eternaldct-new-site のパス>` を実行し、
  サイト側で管理ツールからサーバーに反映する（`motion.html` の `MOTION:FILTERS` / `MOTION:CARDS` の目印の間だけ書き換わる）。
- トップの紹介枠（`index.html` の「MOTION WORKS preview」）に並べる4本は手で選んでいる。

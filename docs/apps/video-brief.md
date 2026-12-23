## /video-brief（AI動画の制作指示書メーカー）

ジャンル・案件・尺・素材を入れると、Claudeが秒割り台本・カットごとの動画生成プロンプト（英語）・用意する参照素材を書き、
チェックリスト付きのMarkdownで出す管理ツール。動画生成そのもの（Higgsfield等）と編集は人が行う。

**設定ファイル:** `persona/video_brief_config.yaml`（8ジャンルの勝ちパターン・共通ルール・権利チェック・見積もりの考え方。コード変更不要）
**コード:** `src/video_brief.py`（ロジック）、`src/video_brief_web.py`（画面・Blueprint）
**元ネタの要約:** `docs/video_production_playbook.md`

### 仕組み
- `/video-brief` — `WEB_PASSWORD` でログイン（`/goods/admin` と同じパスワード）。`ANTHROPIC_API_KEY` が必要（新しい環境変数は不要）。
- AIが書いた台本は、`video_brief.check_cuts` が機械的にチェックする:
  セリフが「尺×`chars_per_second`（8文字/秒）」を超えていないか、カットのすき間・重なり、`max_clip_seconds`（30秒）超え、
  2カット目以降の「最初の画像」指定の有無、合計の尺。
- 結果はサーバーに保存しない（画面からMarkdownで保存／コピーして案件フォルダへ）。
- 指示書のチェックリストには、`youtube:` の「【YouTube】」項目（子供向け・改変コンテンツ・BGM音量・固定コメント・終了画面など投稿時の設定）も入る。YouTubeに出さない案件では飛ばす。
- `tests/test_video_brief.py` が、8ジャンルの設定・文字数チェック・つなぎのチェック・ログイン/CSRF・下書き生成の予算チェックをチェックする。

### 下書き動画の自動生成（480p・従量課金）
- Render に `FAL_KEY`（fal.ai のAPIキー）を入れると、指示書の各カットに「🎬 下書きを作る（○秒・約○円）」ボタンが出る。
  押すと確認ダイアログ → fal.ai のキュー型API（`queue.fal.run`）に投げ、5秒おきに状態を確認して動画をプレビュー表示する。
  最初の画像URL（https://）を入れると image-to-video になる。**本番（1080p）は人が手で作る**（ここでは作らない）。
- 設定は `persona/video_brief_config.yaml` の `draft:`（モデルID・解像度・単価・為替・`monthly_budget_jpy`・秒数の範囲）。
  **モデルIDと単価は2026年10月の二次情報なので、最初に fal.ai のモデルページで確認して直す。**
- 月の上限（日本時間の月初リセット・見積もりベース）を超える依頼は API を呼ぶ前に止める。失敗した下書きは数えない。
  fal.ai の管理画面側でも上限を設定しておくこと。
- 記録は `DATABASE_URL` の `video_drafts` テーブル（未設定時は `posts/video_drafts.json`。Render無料プランでは消えるので、
  予算の集計がリセットされる → `DATABASE_URL` 必須）。
- 動画は fal.ai 側のURL（一定期間で消える）。必要なものは手元・Googleドライブに保存する。リポジトリには置かない。
- **保存した指示書の読み込み**: フォーム下の「📂 保存した指示書から下書きを作る」で、前に保存したMarkdownを選ぶ／貼ると、
  同じカット割り（カット番号・秒・プロンプト）のまま下書きボタンが出る（`/video-brief/load`、Claudeは呼ばない）。
  各カットの「- 最初の画像:」行（または追記した「- 画像URL:」行）に https:// のURLがあれば、画像URL欄に自動で入る。
  読み込みは `video_brief.parse_markdown`（`to_markdown` の書式が前提。書式を変えたら両方直す）。
- **参照画像（複数）**: 各カットの「参照画像」欄に1行1つ「URL 説明」（例: `https://… キャラ三面図`）を入れると、
  `reference_to_video_model`（Seedance 2.5 reference-to-video、`image_urls` で複数渡す）で作る。最初の画像も入れていれば @Image1 として先頭に渡し、
  プロンプトの先頭に「@Image1: 説明…」を自動で書き足す。上限は `max_reference_images`（最初の画像込み）。
  指示書では「- 参照画像: https://… 説明」の行（何行でも）から自動で入る。Googleドライブの共有リンクは直接URLに変換して送る。
- **キャラの参照画像セット**: `/video-brief/characters`（ログイン必須）で、キャラ名＋画像（1行1つ「URL 説明」・`max_reference_images` 枚まで）を
  登録・編集・削除できる。下書きの各カットに「＋ キャラの参照画像セットを追加」プルダウンが出て、選ぶと参照画像欄に追記される（重複URLは足さない）。
  指示書では「- 参照セット: キャラ名」の行で自動展開（未登録の名前は読み込み時に警告）。
  保存先は `DATABASE_URL` の `video_characters` テーブル（未設定時は `posts/video_characters.json`。Render無料プランでは消える）。
  ストアは `video_brief.JsonStore` を継承（`DraftStore` と共通）。
- **下書きをつないで1本にする**: `/video-brief/drafts`（ログイン必須）に完成した下書きが新しい順に並び、「順番」を入れて「つなぐ」で
  確認用のmp4を1本作る（生成はしないので追加費用なし・音なし・縦横比は1本目に合わせて余白でそろえる・12本まで）。
  いちばん新しい案件の各カットの最新の下書きには、カット番号が順番として最初から入る（下書きの記録に `subject` と `cut` を保存）。
  ffmpeg は `imageio-ffmpeg`（requirements.txt）同梱の実行ファイルを使う（Render にシステムの ffmpeg は不要）。
  できたファイルは一時ディレクトリ（`video_brief_concat`、2時間で削除）から `/video-brief/concat/<job>.mp4` で配信する。
  fal.ai の動画URLの期限が切れた下書きはつなげない。gunicorn の `--timeout 120` に収めるため、ffmpeg は90秒で打ち切る。
- **テロップ一覧・字幕（SRT）**: 指示書の画面と読み込み後の画面に「📝 テロップ一覧」（表）と、
  「📝 テロップ一覧（CSV）」「💬 セリフ字幕（SRT）」のダウンロードボタンが出る（ブラウザ内で作る。サーバー保存なし）。
  セリフは文の切れ目→読点→文字数の順で1枚16文字までに分け、そのカットの秒の中で文字数に比例して時間を割り振る（`video_brief.telops`）。
  画面の文字（`text_overlay`）はカットの全尺。SRTはセリフだけ。CSVは先頭BOM付き・式として実行されないよう `=` 等で始まる文言に `'` を付ける。
  読み込み時は秒割り台本の表から、セリフ（末尾の「（文字数/上限）」を除く）と画面の文字も読み戻す。

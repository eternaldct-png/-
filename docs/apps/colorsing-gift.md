## カラーシングのギフト一覧（ホームページ）

公開先: `https://eternaldct.net/colorsing/guide/gift.html`
（`eternaldct-png/ETERNAL-` リポジトリ。このリポジトリにはページも仕組みも無い）

- 正本: `colorsing-gift/gifts.csv`（ギフト）・`meta.json`（日付・履歴）・`template.html`（文章）。`gift.html` は自動生成なので直接直さない。
- 毎月の更新: アプリのギフトトレイ「NEW」タブの名前とコイン数を文字でもらい（歌の配信中の画面は撮影しない。会員共通規約で禁止）、
  `python3 colorsing-gift/build.py add "名前" コイン数 --month YYYY-MM --complete` を実行する。
  詳しい手順はそのリポジトリの `.claude/skills/gift-update/SKILL.md`。
- 代表が自分で更新するとき: Mac で `colorsing-gift/ギフトを更新する.command` をダブルクリックする。
- 公開は Mac の管理ツールの「サイトに直接反映」（FTPS）。クラウドの環境からは公開できない。
- アプリのギフト画像は載せない。名前が読み取れないギフトは推測せず代表に聞く。
- 小さいギフト（6〜15コイン）も含めて全部載せる（代表の指示 2026-12-29）。元は有志の一覧（2026-10-05追加分まで）。
- 計算ページ（ギフスコ見える君 `gift-meter.html`）は `gift.html` の表を読み込んで使う。`.gift-group tbody tr` の形を変えない。

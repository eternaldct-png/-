## /audition ページ（ライバー・配信者オーディション応募）

Googleフォームの代わりに、サイト内に応募フォームを実装したもの。`persona/goods_config.yaml` のような
設定ファイルはなく、質問項目は `src/web_app.py` の `AUDITION_HTML` に直接埋め込み。

### 仕組み
- `/audition` — 応募フォーム（基本情報・活動について・アピール・確認事項の4セクション）
- `/api/audition/submit` — POST、`DATABASE_URL`（Postgres/Supabase）の `audition_applications` テーブルに保存
  （併せて `posts/audition_applications.json` にも控えを書き出す。DBが未設定・接続不可のときはファイルのみ）
- `/audition/admin` — `WEB_PASSWORD` でログインして応募一覧を確認（`/goods/admin` と同じパスワード）。
  カード／一覧表示の切り替え、応募者検索、応募内容の編集、確認ダイアログ付きの削除ができる。
  活動名が空欄の応募は「⚠ 未記入」と強調表示され、編集画面から追記できる。
  カード左上の✓アイコンをクリックすると「確認済み」を切り替えられる（`checked` カラム。
  編集フォームの対象外なので、内容を編集しても確認済み状態は保持される）。
- `/audition/admin/slides` — 管理画面の「🖥 未確認をスライド表示」から開く。✓が付いていない応募者だけを
  応募順に、活動名・自己PR・応募動機の3項目でスライド表示する（表紙 → 応募者一覧 → 1人1枚）。
  ←→キー／スワイプで移動、Fで全画面、「PDF保存」で16:9のPDFに書き出せる。文字量に合わせて文字サイズを自動調整。
  氏名・メール等はスライドに出さない。ログイン必須（`WEB_PASSWORD`）。
- 応募があると、面談予約アプリ（`eternal-interview-booking`）と共有の `DATABASE_URL`（Postgres/Supabase）から
  `booking_line_links` テーブルの `person='admin'` で連携済みのLINEユーザーへ通知を送る
  （`kazuto-post-generator` 側にも同じ `DATABASE_URL` と `LINE_CHANNEL_ACCESS_TOKEN` の設定が必要。
  未設定なら通知は静かにスキップされ、応募自体は保存される）

### 注意
- **応募データの永続化には `DATABASE_URL` が必須**。Renderの無料プランはファイルが再デプロイ・スリープ復帰で
  消えるため、未設定だと応募が消える。`eternal-interview-booking` と同じ値を設定すればよい。
  設定した時点でファイルに残っている応募は、初回アクセス時に自動でDBへ移行される（`id` で重複スキップ）。
- `/audition/admin` の下部に保存先のステータス（DB保存中／ファイルのみ）が表示される。
  「⚠️ データベース未設定」と出ていたらRenderの環境変数を確認する。
- 管理画面のログインセッションを再起動後も保つには `FLASK_SECRET_KEY` の設定が必要
  （未設定だと起動ごとにランダム値になり、再起動のたびに再ログインが必要になる）。
- LINE通知を受け取るには、面談予約アプリの公式LINEアカウントで「連携 admin」を送っておく必要がある
  （手順: `docs/booking_line_setup.md`）。
- **受付の開始・終了は `AUDITION_STATUS`（Renderダッシュボードで `open` / `closed` を設定）で切り替える。**
  `render.yaml` では `sync: false` にしてあるため、ダッシュボードの設定はデプロイでは上書きされない
  （2026年9月に `value: closed` で固定していたことがあり、デプロイのたびに受付が自動的に閉じてしまい、
  8月31日以降の応募が保存されない事故があった。今後 `render.yaml` に `AUDITION_STATUS` の `value:` を
  直接書かないこと）。募集を開始・終了するときは必ずRenderダッシュボードの環境変数で切り替える。

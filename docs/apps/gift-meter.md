## /gift-meter ページ「ギフスコ見える君」（ギフト → ライブスコア計算）

名前は「ギフトライブスコア見える君」の略（2026-12-29 代表が決定。`title` で設定）。アドレスは告知済みなので変えない。

リスナーがギフトを選ぶと、昇格戦メーター（ライブスコア）が何K増えるかの目安を出すページ。
**ログイン不要・URLを知っていれば誰でも使える**（検索には出さない `noindex`）。

**設定ファイル:** `persona/gift_meter_config.yaml`（ギフト名・コイン数・倍率・称号の%。コード変更不要）
**コード:** `src/gift_meter_web.py`（`src/web_app.py` で登録）
**テスト:** `tests/test_gift_meter.py`

### 計算式
- コイン数 × 3 × (1 + 推しボーナス% ÷ 100)。1K = 1,000。
- 「×3」は代表の指定（2026-12-27）。ColorSing はライブスコアの計算式を公開していないため、画面には必ず「目安」と書く。
- 推しボーナスは0〜26.9%（公式FAQ）。称号のボタンは、その称号がつく下限の%（玄人5・名人10・超人15・魔人20・魔王25）。
- 計算はブラウザ側だけ。サーバーには何も保存しない（推しボーナスの選択だけ各自のブラウザに残る）。

### ギフトを追加・変更するとき
- ホームページのギフト一覧（https://eternaldct.net/colorsing/guide/gift.html ）を直したら、`gifts` と `as_of` も同じ内容にする（自動では連動しない）。
- 小さいギフト（6〜15コイン）も全部載せている（2026-12-29〜）。一覧に無いギフトは、利用者がコイン数を直接入れて計算する。
- 「コイン数から選ぶ」ボタンの分け方は `GROUPS`（`src/gift_meter_web.py`）。`ETERNAL-` の `colorsing-gift/build.py` の `GROUPS` と同じにする。

### ホームページ版（eternaldct.net/colorsing/guide/gift-meter.html）
- `python3 tools/gift_meter/export_homepage.py <colorsing/guide のパス>` で `gift-meter.html` を書き出し、Mac の管理ツールからサーバーに反映する。
- 同じフォルダの `gift.html` の表（`.gift-group`）を開くたびに読むので、ギフト一覧を直せば自動で反映される。表の作りを変えるときは注意する。
- ギフト一覧の正本は `ETERNAL-` の `colorsing-gift/`（2026-12-27 時点では `main` ではなく作業ブランチにある）。入口ボタンは `template.html` に入れてある。

### 計測（GA4 `G-4SPWG3XRX4`。ホームページ版だけ）
- `gift_meter_start`（1回の表示で最初にギフトを押した時）/ `gift_meter_add`（ギフトを押すたび。＋ボタンは数えない）/ `gift_meter_to_site`（計算ページからHP内の別ページへ移った時）。
- 付く情報: `gift_name`・`gift_coins`・`bonus_percent` / `link_url`・`link_text`。GA4の画面で見るには「カスタムディメンション」の登録が必要。
- 単独ツール（Render）にはGA4を入れない。HPへのリンクに `utm_source=gift_meter_tool` を付けて見分ける。
- 告知のリンクには `?utm_source=line&utm_medium=social&utm_campaign=gift_meter` の形で目印を付ける（HP内のリンクには付けない）。
- 案内枠（ライバー募集・LINE相談）はホームページ版だけ（`HOMEPAGE_CTA`）。募集条件を変えたら `gift.html` の案内と両方直す。LINE相談のクリックはHP共通の `line_consult_start`（`placement` = `gift-meter-line`）と `gift_meter_to_site` で数える。
- ギフトを選ぶと合計の下に「歌う側に興味がある方へ →」（`HOMEPAGE_TRAY_LINK`。ホームページ版だけ）が出る。クリックは `gift_meter_to_site` の `link_id` = `gift-meter-tray` で案内枠と分けて数える（2026-12-29 追加）。

### ホーム画面のアイコン（ホームページ版だけ）
- 元の絵は `tools/gift_meter/icon/icon.svg`（顔つきギフト「見える君」。2026-12-29 代表がA案に決定）。PNG 5枚と `gift-meter-manifest.json` は `gift-meter.html` と同じフォルダに置く（書き出しのスクリプトが一緒にコピーする）。
- ホーム画面での名前は長いと切れるので「ギフスコ」。Android でホーム画面から開いた人は `utm_source=homescreen` で数える。

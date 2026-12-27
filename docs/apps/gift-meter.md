## /gift-meter ページ（ギフト → Kメーター計算）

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
- 6〜15コインのSギフトは一覧に載せていない。利用者がコイン数を直接入れて計算する。

### ホームページ版（eternaldct.net/colorsing/guide/gift-meter.html）
- `python3 tools/gift_meter/export_homepage.py <colorsing/guide のパス>` で `gift-meter.html` を書き出し、Mac の管理ツールからサーバーに反映する。
- 同じフォルダの `gift.html` の表（`.gift-group`）を開くたびに読むので、ギフト一覧を直せば自動で反映される。表の作りを変えるときは注意する。
- ギフト一覧の正本は `ETERNAL-` の `colorsing-gift/`（2026-12-27 時点では `main` ではなく作業ブランチにある）。入口ボタンは `template.html` に入れてある。

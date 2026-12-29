# CLAUDE.md — プロジェクト概要と定型作業

## このリポジトリの概要
eternaldct-png/- は ETERNAL d.c.t の投稿自動化 & グッズ販売サイト。
- Flask アプリ（`src/web_app.py`）を Render でホスト
- 本番URL: `https://kazuto-post-generator.onrender.com`
- ホームページ: `https://eternaldct.net`（静的サイト。`eternaldct-png/ETERNAL-` リポジトリの `eternaldct-new-site/`。
  Mac の `ETERNALライバー事務所/` フォルダで管理し、管理ツールから FTPS で Xserver に反映する）

---

## アプリ別の説明（触る前に必ず読む）

詳しい仕組み・設定ファイル・注意は `docs/apps/` にある。**そのアプリの作業を始める前に、該当するファイルを全部読む。**
仕様を変えたら、ここではなく該当ファイルを直す（このファイルは毎回・全社員が読むので短く保つ）。

| 対象 | 読むファイル | 読む前でも守ること |
|---|---|---|
| `/goods` グッズ販売（商品追加・価格・管理画面） | `docs/apps/goods.md` | 商品IDは公開後に変えない |
| `/motion` 動画の作例集・ホームページへの掲載 | `docs/apps/motion.md` | 動画は1本3MB以下 |
| `/stickers` LINEスタンプメーカー | `docs/apps/stickers.md` | 有料の画像生成APIは使わない |
| `/audition` オーディション応募 | `docs/apps/audition.md` | `render.yaml` に `AUDITION_STATUS` の `value:` を書かない |
| `/waku` 枠周り記録・歌推しチェック | `docs/apps/waku.md` | 記録はサーバーに保存しない |
| `/gift-meter` ギフスコ見える君（ギフト→ライブスコア計算。リスナー向け） | `docs/apps/gift-meter.md` | 公式の計算ではなく目安と書く |
| `/leads` X営業リスト・DM下書き・自動返信 | `docs/apps/leads.md` | 知らない相手への最初のDMを自動送信しない |
| `/video-brief` AI動画の制作指示書 | `docs/apps/video-brief.md` | 下書き生成は従量課金 |
| 面談予約アプリ（`src/booking_app.py`） | `docs/apps/booking.md` | 予約は人ごとに独立・先着順 |
| AI社員ボード（社員の一覧・指示・確認の画面。`tools/staff_board`） | `docs/apps/staff-board.md` | 社員を変えたら作り直して公開する |
| リールのひな形（`tools/reel_maker`。台本と録音から動画を作る） | `docs/apps/reel-maker.md` | 録音・完成動画をリポジトリに入れない |
| カラーシングのギフト一覧（ホームページ。毎月の新ギフト更新） | `docs/apps/colorsing-gift.md` | 正本は `ETERNAL-` リポジトリ。ギフト名を推測で書かない |
| キキトメ 会議ノート（`tools/meeting_notes`） | `docs/apps/kikitome.md` | Renderにデプロイしない・元サービス名を出さない |

---

## Render 環境変数
| 変数名 | 用途 |
|---|---|
| `STRIPE_SECRET_KEY` | Stripe本番キー（`sk_live_...`） |
| `WEB_PASSWORD` | `/goods/admin` ログインパスワード |
| `FLASK_SECRET_KEY` | セッション用秘密鍵 |
| `ANTHROPIC_API_KEY` | 投稿文生成 |

---

## AI社員の動かし方（Claude Code / Codex 共通）

どちらの道具で頼んでも、同じ社員・同じ手順・同じルールで動く。**直すのは下の「正本」だけ。**

| もの | 正本（ここを直す） | Codex の入口（直接直さない） |
|---|---|---|
| ルール | `CLAUDE.md` | `AGENTS.md`（同じファイルへのリンク） |
| 手順（スキル） | `.claude/skills/<名前>/SKILL.md` | `.agents/skills`（同じフォルダへのリンク） |
| 社員 | `.claude/agents/<名前>.md` | `.codex/agents/<名前>.toml`（正本を読ませる案内だけ） |

- 社員を呼ぶ: Claude Code は Agent ツールの `subagent_type`、Codex は `spawn_agent` の `agent_type` に社員の名前を入れる。
- 社員を足す・説明を変える・消すときは、正本を直してから `python3 tools/ai_staff_sync.py` を実行する。
- Codex で作った社員を入れるとき: その `.toml` を `.codex/agents/` に置いて同じコマンドを実行する。指示文が正本に移り、両方で使えるようになる。
  Codex で作ったスキルは、フォルダごと `.claude/skills/` に置くだけでよい。
- 足す前に、同じ仕事の社員がいないか確かめる。いれば新しく作らず、その社員を直す。
- `CLAUDE.md` は 32KB 未満に保つ（Codex は超えた分を黙って読まない）。`tests/test_ai_staff.py` がチェックする。

---

## インスタ運用 AI社員チーム（.claude/agents/ig-*.md）

AI社員20人（5部署×4人）。共通の前提は `docs/instagram_team.md`。
**担当はインスタだけではない**: TikTok・YouTubeショート・X を含むアカウントの一覧は `persona/sns_accounts.yaml`（正本）。仕事の前にどのアカウント向けかを決め、その事業の目的・種類（AI活用／ドラマ／MV／募集）に合わせる。
成果物は `instagram/` 配下に置く。投稿・コメント返信・DM送信は人が行う（AI社員は下書きまで）。

**「リールを1本作って」と頼まれたら** スキル `.claude/skills/ig-reel-pipeline/SKILL.md` の流れで進める:
リサーチ → 企画 → 台本 → レビュー → 編集。受け渡しは `instagram/reels/YYYY-MM-DD_テーマ/` の `00_brief.md`〜`05_edit.md`。
レビューで要修正なら台本に、NGなら企画に差し戻す（合計2回まで。それ以上はユーザーに聞く）。

### 🔒 インスタAI社員の絶対ルール（全員がずっと守る）
1. **台本は見本をまねる**: `見本/伸びた台本.md` の話し方・長さ・流れをまねる。
   書き方の手順はスキル `.claude/skills/ig-script-writing/SKILL.md`（台本・構成・フック・レビュー担当は必ず使う）。
2. **絶対NGの企画**（企画・台本・キャプション・返信のどこにも入れない。見つけたら差し戻す）:
   - 炎上しそうなネタ（政治・宗教・事件事故・災害・ジェンダー論争・他社の不祥事など）
   - 人の悪口（個人・同業他社・他の配信者を下げる表現、名指しの比較）
   - 根拠のない数字（出典の無い「〇割の会社が」「月〇万円削減」など。実績は `business.achievements` の事実だけ）
3. **毎回チェックする数字**: 保存数・シェア数・フォロー数。
   - 分析・改善のレポートには、投稿ごとにこの3つを必ず載せる（取れなかったら「未取得」と書く。推測で埋めない）。
   - 企画・台本には、この3つのうちどれを主に狙うかを1つ書く。

### 🎙 リールの読み上げ文（ナレーション）のコツ
本人のクローン音声（Ootto）で読み間違い・抑揚の失敗が出た経験から決めたもの。台本・ナレーションを書く人は必ず守る。
- 画面の文字は漢字・数字のまま。ひらがなにするのは**読み上げ文だけ**。
- 数字はひらがなで書く（みっつ、いっぷん、いっかい、いっきょくめ）。
- 読み間違えやすい語はひらがなで書く（いれない、ひながた、よんで など）。
  失敗例：「呼んで」が「よでに」に聞こえた → 「よんで」で直った。
- 読点（、）で細かく区切りすぎない。ひらがなにした語の前後に読点を足すと、そこで言い切るような不自然な抑揚になる。
  例：「名前を、よんで、お礼を言う」は不自然 → 「名前をよんで、お礼を言う」で自然になった。読点は意味の切れ目だけに打つ。
- 声を直すときは一部だけ差し替えず、全文を同じ感情で作り直し、無音の位置（ffmpeg silencedetect）でテロップのタイミングを合わせ直す。
- 新しく読み間違い・不自然な抑揚が見つかったら、ここと週次ルーティン（`trig_01Bga8ytBdesUWxHLhnGmStx`）のプロンプトの両方に追記する。

---

## 🔒 DomoAI（画像・動画生成）のルール: リラックスモードのみ・クレジット使用禁止

代表の指示（2026-12-22）。DomoAI で画像・動画を作るときは、**すべてリラックスモードを使い、クレジットは使わない**。

- DomoAI の接続ツール（MCP）は `FAST`（クレジット消費）しか選べない（2026-12-22 確認）。
  そのため **MCP の生成ツール（`create`・`animate`・`text_to_video`・`reference_to_video`・`image_editing`・`text_to_speech` など）は実行しない**。
  使ってよいのは、残高・モデル一覧・見積もり（`plan_creation`）・状態確認など、クレジットを使わないものだけ。
- 進め方: Claude が英語の指示文・モデル・秒数・縦横比を用意する → 代表が DomoAI のサイトで **Relax** を選び、消費クレジットが0の表示を確認して生成する → 結果を見て Claude が指示文を直す。
- 動画は DomoAI 2.6 を基本にする（4〜15秒・縦型・音声つき）。
- リラックス対応モデル（第三者の記事による情報。公式では未確認なので、サイトの画面で確かめる）:
  - 対応: 動画 DomoAI 2.6 / 2.5 / 2.4.1、画像 DomoAI Image 2.5・GPT Image 2.6 / 2.5 / 2・Nano Banana 2.1 / Pro
  - 非対応: Seedance・Kling・MiniMax
  - 未確認: Video to Video（アニメ化）・Character to Video（動きの転写）・Talking Avatar（口パク）
- MCP に `RELAX` が追加されたら、消費0を見積もりで確かめたうえで、代表に確認してから使う。
- クレジットを使うのは、代表がその都度はっきり指示したときだけ。

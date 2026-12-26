# リールのひな形（tools/reel_maker）

台本（`reel.yaml`）と録音を渡すと、声・字幕・動く画面・効果音入りの縦型動画（1080×1920・30コマ）を1本作る。撮影はいらない。
投稿は人が行う。BGMは入れない（投稿画面で、商用で使える曲を足す）。

## デザイン（`design:` の1語で切り替わる）
| 名前 | 見た目 | 向く内容 |
|---|---|---|
| `tunnel` | 枠の中を奥へ進む・濃紺×黄 | 募集・ノウハウ |
| `stage` | スポットライトと声に反応する波形・黒×ピンク紫 | 歌・ライバー紹介 |
| `note` | ノートをめくる・手書き風の文字 | 副業・主婦向け |
| `window` | アプリの窓が重なる・白×青 | 中小企業のAI活用 |

同じ事業では1つに決めて使い続ける。

## 作る手順
1. 台本担当の `03_script.md` をもとに、リールのフォルダに `reel.yaml` を書く（見本: `instagram/reels/2026-12-25_事務所に入る前の4つの質問/reel.yaml`）。
2. 代表が録音する。録音できない間も、3〜4番は仮の時刻・音なしで試せる。
   ```
   python3 tools/reel_maker/reel.py voice 録音.m4a 作業フォルダ
   python3 tools/reel_maker/reel.py align reel.yaml 作業フォルダ
   ```
   `voice` は長い間を詰めて音量をそろえる。言い直しは自動では消えないので、使う区間を `--keep 1.8-3.9,9.5-12.0`（秒）で指定する。
   `align` は声と字幕の時刻合わせ（字幕は声が始まる瞬間に出る）。「録音と合わない」と出た行は、必ず聞いて確かめる。
3. `python3 tools/reel_maker/reel.py check reel.yaml 作業フォルダ` で全場面を1枚に並べて見る。「はみ出し」が出たら文字を短くする。
4. `python3 tools/reel_maker/reel.py render reel.yaml 作業フォルダ`（45秒の動画で1分半ほど。`--seconds 8` で冒頭だけ、`--design stage` で別デザイン）。
5. 代表に動画を送り、声・効果音・スマホでの見え方を確かめてもらう。

作業フォルダはリポジトリの外に置く。**録音・完成動画はリポジトリに入れない**。

## 場面の種類（`type:`）
どの場面にも `say:`（セリフ。1つ＝字幕1枚・16文字まで）が必要。`at:` は「何番目の字幕で出すか」（0から数える。0.5は途中）。

| type | 使いどころ | 必要な項目 |
|---|---|---|
| `title` | 冒頭 | `lines`、`hit`（飛び出す大きな文字）、`hit_small` |
| `choices` | 選択肢・悩み | `items`、`label`、`pick`（選ばれる番号）、`q_at` |
| `number` | 1つ目・2つ目 | `n`、`label`、`tags: [{text, at}]`（2つまで） |
| `rows` | 項目が順に並ぶ | `items: [{text, at}]`、`mark`（右の丸。初期値は？） |
| `turn` | AだけどB | `from`、`to` |
| `calendar` | 期限・日付 | `label` |
| `compare` | 元が違うと結果が違う | `badge`、`top`、`bottom`（図はイメージ。実際の金額の比率ではない） |
| `list` | 保存してもらう一覧 | `title`、`items: [[見出し, 説明]]`、`save`、`notes`。3.5秒以上見せる |
| `facts` | 自社の条件・実績 | `title`、`cards: [{name, value, at}]`、`wide` |
| `check` | 書類・確認済み | `paper`、`label` |
| `chat` | LINEで相談 | `title`、`message`、`note` |
| `point` | 言い切り | `lines`（4つまで） |
| `person` | 顔を出す | `clip`（作業フォルダからの相対パス）、`start`、`label` |

- `quiet: true` で効果音なし、`hide_caption: true` で字幕なし（一覧で使う）、`jump: true` で大きく切り替え。
- `person` の動画は音を使わない（声は録音のほう）。口の動きを合わせるには、録音した声に合わせて話した動画を使う。
- AIで作った人物を出すときは、AI生成と分かるようにし、架空の人物を所属ライバーのように見せない。

## 必要なもの
- `ffmpeg`、Node.js、Playwright、Python の `pyyaml`・`numpy`。声の時刻合わせだけ `openai-whisper`（初回にモデルを取得する）。
- 書体は初回に npm から取得する（Noto Sans JP・Klee One。どちらも商用利用できる SIL Open Font License）。
- 有料のAI・外部の生成サービスは使わない。効果音も計算で作っている。

## 守ること
- 元になった参考動画の映像・文章・音・ロゴは使わない。
- 条件・数字は `03_script.md` のチェック済みの内容だけを書く。

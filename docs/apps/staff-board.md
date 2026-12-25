# AI社員ボード

AI社員を席順に並べ、指示・確認・やり直しができる claude.ai のページ（アーティファクト）。
URL: https://claude.ai/artifact/4QqFnfWDzEAqvLUyEZM5HT （slug `1b9f42c7-d58a-4b10-abd9-9e196f6bc50a`、本人だけが見られる）

## 仕組み
- 画面: `tools/staff_board/index.html`。社員・ルール・過去の成果物は `tools/staff_board/build.py` がリポジトリの正本から作る。
- 指示すると、ページがその場でClaudeを呼ぶ（開いている人のClaudeの利用枠を使う）。Claude Code の社員（Agent）が動くわけではない。
  ファイルの読み書き・コード実行・Supermetrics などの接続は使えない。検索は `tools` に WebSearch がある社員だけ。
- 仕事は保存先（db）の `jobs/<id>`（1件の仕事）と `reels/<id>`（リール1本）に残る。編集者以上だけが読める設定。
- 「リールを1本作る」は `.claude/skills/ig-reel-pipeline/SKILL.md` と同じ順番。順番を変えたら `index.html` の `FLOW` も直す。
- 席を押すと、その担当の成果物が新しい順に開く。以前の分（`instagram/reels/` とネタ帳 `instagram/plan/ideas.md`）は `build.py` の `REEL_FILES` で担当ごとに切り分ける。
- SNSアカウントは `persona/sns_accounts.yaml` が正本。選んだアカウントの目的・ターゲット・種類の作り方が、指示と一緒に社員へ渡る。
  「まとめて」は同じ事業・種類のアカウント全部に出す指示。投稿はしない（人が行う）。
- 成果物はリポジトリに自動では入らない。残したいときは Claude Code に「ボードの〇〇を instagram/ に保存して」と頼む（`db_list` で読める）。

## 社員・ルールを変えたとき
1. `python3 tools/staff_board/build.py <一時フォルダ>`
2. できた3ファイルを、上の slug に `publish_files` で公開し直す（保存した仕事は消えない）
3. `python3 -m pytest tests/test_staff_board.py`

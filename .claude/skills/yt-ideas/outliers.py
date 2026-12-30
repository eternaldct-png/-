#!/usr/bin/env python3
"""outliers.py - 同じチャンネルの普段の再生数より、何倍伸びたかで動画を順位づけする。

  python3 .claude/skills/yt-ideas/outliers.py videos.tsv [--top 10] [--md 保存先.md]

videos.tsv は1行目が見出し、1行1動画のタブ区切り:
    channel   format   views   title   url
format は「ショート」か「長尺」（省略可）。再生数の水準が違うので、別々に普段の値（中央値）を出す。
views は 12,400 / 12.4K / 1.2万 / 3億 / 1.2万 回視聴 のどれでもよい。
同じチャンネル・同じ format の動画が3本未満なら、普段の値を出せないので外す。
Python 3 だけで動く。外部には何も送らない。
元: pedrambuilds/youtube-agent-skill（MIT。../YT-LICENSE）
"""
import argparse
import csv
import re
import statistics
import sys
import unicodedata

UNITS = {'': 1, 'K': 1e3, 'M': 1e6, 'B': 1e9, '千': 1e3, '万': 1e4, '億': 1e8}


def views(s):
    s = unicodedata.normalize('NFKC', str(s)).upper()
    s = re.sub(r'[,\s]|回視聴|回再生|回|VIEWS?', '', s)
    m = re.fullmatch(r'(\d+(?:\.\d+)?)([KMB千万億]?)', s)
    return round(float(m.group(1)) * UNITS[m.group(2)]) if m else None


def short(n):
    for unit, size in (('億', 1e8), ('万', 1e4)):
        if n >= size:
            return f'{n / size:.1f}'.removesuffix('.0') + unit
    return f'{n:,.0f}'


def load(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))
    out, skipped = [], 0
    for r in rows:
        r = {(k or '').strip().lower(): v.strip() for k, v in r.items() if isinstance(v, str)}
        v = views(r.get('views', ''))
        if not r.get('channel') or v is None:
            skipped += 1
            continue
        out.append({'channel': r['channel'], 'format': r.get('format', ''), 'views': v,
                    'title': r.get('title', ''), 'url': r.get('url', '')})
    return out, skipped


def rank(vids):
    groups = {}
    for v in vids:
        groups.setdefault((v['channel'], v['format']), []).append(v)
    ranked, thin = [], []
    for (channel, kind), vs in groups.items():
        if len(vs) < 3:
            thin.append(f'{channel}（{kind}）' if kind else channel)
            continue
        usual = statistics.median(v['views'] for v in vs) or 1
        ranked += [{**v, 'usual': usual, 'x': v['views'] / usual} for v in vs]
    return sorted(ranked, key=lambda v: v['x'], reverse=True), thin


def markdown(top):
    def cell(s):
        return re.sub(r'([|\[\]])', r'\\\1', s)

    lines = ['| 普段の何倍 | 再生数 | 普段（中央値） | チャンネル | 形式 | タイトル |', '|---|---|---|---|---|---|']
    for v in top:
        title = f'[{cell(v["title"])}]({v["url"]})' if v['url'].startswith('https://') else cell(v['title'])
        lines.append(f'| {v["x"]:.1f}倍 | {short(v["views"])} | {short(v["usual"])} | {cell(v["channel"])} '
                     f'| {cell(v["format"]) or "未記入"} | {title} |')
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser(description='普段の何倍伸びたかで動画を並べる')
    ap.add_argument('file')
    ap.add_argument('--top', type=int, default=10)
    ap.add_argument('--md', help='表を追記するファイル')
    args = ap.parse_args()
    vids, skipped = load(args.file)
    ranked, thin = rank(vids)
    if not ranked:
        sys.exit('同じチャンネル・同じ形式の動画が3本以上ありません（タブ区切りかも確認してください）')
    table = markdown(ranked[:args.top])
    print(table)
    print(f'\n対象 {len(ranked)}本'
          + (f' / 3本未満で外した: {"、".join(thin)}' if thin else '')
          + (f' / チャンネル名か再生数が読めず外した: {skipped}行' if skipped else ''))
    if args.md:
        with open(args.md, 'a', encoding='utf-8') as f:
            f.write(f'\n## 普段より伸びた動画\n\n{table}\n')
        print(f'追記しました: {args.md}')


if __name__ == '__main__':
    main()

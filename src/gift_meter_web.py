"""
ギフスコ見える君（/gift-meter。ギフト → ライブスコア計算）

リスナーがギフトを選ぶと、昇格戦メーター（ライブスコア）が何K増えるかの目安を出すページ。
計算はすべてブラウザ側で行い、サーバーには何も保存しない。ログイン不要。
ギフトの一覧・倍率は persona/gift_meter_config.yaml（docs/apps/gift-meter.md）。
"""
import json
from pathlib import Path

import yaml
from flask import Blueprint
from markupsafe import escape

CONFIG_PATH = Path(__file__).resolve().parent.parent / "persona" / "gift_meter_config.yaml"

HOMEPAGE_URL = "https://eternaldct.net/colorsing/guide/gift-meter.html"

# Renderの単独ツールからホームページへ移った人を、GA4で見分けるための目印
TOOL_UTM = "?utm_source=gift_meter_tool&utm_medium=referral&utm_campaign=gift_meter"

# ホームページの他のページと同じGA4タグ（ETERNAL- の colorsing-gift/template.html と同じ内容）
HOMEPAGE_ANALYTICS = """<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-4SPWG3XRX4"></script>
<script>
window.dataLayer = window.dataLayer || [];
function gtag(){dataLayer.push(arguments);}
gtag("js", new Date());
if(["localhost","127.0.0.1","[::1]",""].indexOf(location.hostname)>-1)window["ga-disable-G-4SPWG3XRX4"]=true;
gtag("config", "G-4SPWG3XRX4");
</script>
<script defer src="/js/analytics.js?v=91b70b15"></script>"""

# ライバー募集・LINE相談の案内（ホームページ版だけ）。条件は gift.html の案内と同じ内容にする
HOMEPAGE_CTA = """<aside class="cta" id="liver-cta">
    <h2>聴く側から、歌う側へ</h2>
    <p>ETERNALd.c.tは、ColorSingで歌うライバーを募集しています。入所金・月額費用は0円、顔出しは自由です。18歳以上の方が対象です。</p>
    <a class="cta-main" id="gift-meter-line" href="/line-consult.html">LINEでライバー相談を始める</a>
    <p class="cta-sub">友だち追加後、「ライバー相談」と1通送ってください。</p>
    <a class="cta-link" id="gift-meter-recruit" href="/colorsing/">ライバー募集の内容を見る →</a>
  </aside>"""

# ホーム画面に追加した時のアイコンと名前（ホームページ版だけ。画像は tools/gift_meter/icon/）
HOMEPAGE_ICONS = """<link rel="icon" type="image/png" sizes="32x32" href="gift-meter-icon-32.png">
<link rel="apple-touch-icon" sizes="180x180" href="gift-meter-icon-180.png">
<link rel="manifest" href="gift-meter-manifest.json">
<meta name="apple-mobile-web-app-title" content="ギフスコ">"""

# ギフトを選んだあと、画面下の合計のそばに出す小さなリンク（ホームページ版だけ）
HOMEPAGE_TRAY_LINK = '<a class="tray-link" id="gift-meter-tray" href="/colorsing/" hidden>歌う側に興味がある方へ →</a>'

bp = Blueprint("gift_meter", __name__)


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def render_page(homepage=False):
    """homepage=True はホームページに置く用（同じフォルダの gift.html から最新のギフトを読む）"""
    config = load_config()
    if homepage:
        config["gift_page"] = "gift.html"
    source_url = "gift.html" if homepage else config["source_url"] + TOOL_UTM
    # "<" を置き換えて、YAML 内の文字列で </script> が閉じられないようにする
    data = json.dumps(config, ensure_ascii=False).replace("<", "\\u003c")
    html = (
        PAGE_HTML.replace("__TITLE__", str(escape(config["title"])))
        .replace("__AS_OF__", str(escape(config["as_of"])))
        .replace("__SOURCE_URL__", str(escape(source_url)))
        .replace("__BONUS_MAX__", str(escape(config["bonus_max"])))
        .replace("__MULTIPLIER__", str(escape(config["coin_multiplier"])))
        .replace("__CTA__", HOMEPAGE_CTA if homepage else "")
        .replace("__TRAY_LINK__", HOMEPAGE_TRAY_LINK if homepage else "")
        .replace("__CONFIG_JSON__", data)
    )
    if homepage:
        html = html.replace(
            '<meta name="robots" content="noindex">',
            f'<link rel="canonical" href="{HOMEPAGE_URL}">\n{HOMEPAGE_ICONS}\n{HOMEPAGE_ANALYTICS}',
        ).replace(
            '<div class="brand">ETERNALd.c.t</div>',
            '<a class="brand" href="/">ETERNALd.c.t</a>',
        )
    return html


@bp.route("/gift-meter")
def gift_meter_index():
    return render_page(), 200, {"Content-Type": "text/html; charset=utf-8"}


PAGE_HTML = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<meta name="description" content="__TITLE__（ギフトライブスコア見える君）は、カラーシングのギフトを選ぶと、ライブスコアが何K増えるかの目安がわかるページです。">
<title>__TITLE__｜ギフトでライブスコアは何K増える？ | ETERNALd.c.t</title>
<style>
:root { --pink: #e84d92; --pink-dark: #b92f72; --pink-light: #fdf1f7; --ink: #393436; --muted: #70696c; --line: #eadfe5; }
* { box-sizing: border-box; margin: 0; padding: 0; }
[hidden] { display: none !important; }
body {
  color: var(--ink); background: #fff; line-height: 1.6; padding-bottom: 190px;
  font-family: "Zen Kaku Gothic New", "Hiragino Sans", "Noto Sans JP", "Yu Gothic UI", sans-serif;
}
button, input { font: inherit; color: inherit; }
button { cursor: pointer; }
:focus-visible { outline: 3px solid var(--pink-dark); outline-offset: 2px; }
.wrap { max-width: 640px; margin: 0 auto; padding: 0 16px; }
header { background: var(--pink-light); padding: 22px 0 18px; }
.brand { color: inherit; text-decoration: none; font-size: 12px; font-weight: 900; letter-spacing: .08em; }
h1 { font-size: 27px; line-height: 1.4; margin: 4px 0; }
header .lead { font-size: 16px; font-weight: 700; color: var(--ink); }
header p { font-size: 14px; color: var(--muted); }
h2 { font-size: 16px; margin: 22px 0 8px; }
.presets { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.presets button { min-height: 48px; border: 1px solid var(--line); border-radius: 10px; background: #fff; font-weight: 700; line-height: 1.3; }
.presets small { display: block; font-size: 12px; font-weight: 500; color: var(--muted); }
.presets button[aria-pressed="true"] { background: var(--pink-dark); border-color: var(--pink-dark); color: #fff; }
.presets button[aria-pressed="true"] small { color: #fff; }
.field { display: flex; align-items: center; gap: 8px; margin-top: 10px; font-size: 14px; }
.field input { width: 96px; text-align: right; }
input { padding: 10px 12px; border: 1px solid #b9a9b1; border-radius: 10px; background: #fff; font-size: 16px; }
.hint { font-size: 13px; color: var(--muted); margin-top: 6px; }
.search { position: sticky; top: 0; z-index: 2; background: #fff; padding: 8px 0; border-bottom: 1px solid var(--line); }
.search input { width: 100%; }
.pick p { margin: 14px 0 6px; font-size: 13px; font-weight: 700; color: var(--muted); }
.pick div { display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; }
.pick .wide { grid-template-columns: repeat(3, 1fr); }
.pick button { min-height: 52px; padding: 6px 2px; border: 1px solid var(--line); border-radius: 10px; background: #fff; font-weight: 700; line-height: 1.3; white-space: nowrap; }
.pick button:active { background: var(--pink-light); }
.pick small { display: block; font-size: 12px; font-weight: 500; color: var(--muted); }
.pick-all { margin-top: 20px; font-size: 14px; font-weight: 700; }
.picked-group { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 8px; font-weight: 700; }
.picked-group button { min-height: 44px; padding: 0 14px; border: 1px solid var(--pink-dark); border-radius: 10px; background: #fff; color: var(--pink-dark); font-size: 14px; font-weight: 700; white-space: nowrap; }
.gifts { list-style: none; }
.gifts button {
  width: 100%; min-height: 56px; padding: 8px 4px; border: 0; border-bottom: 1px solid var(--line); background: none;
  display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 10px; text-align: left;
}
@media (hover: hover) { .gifts button:hover { background: var(--pink-light); } }
.gifts button:active { background: var(--pink-light); }
.gname { font-weight: 700; overflow-wrap: anywhere; }
.gcoins { display: block; font-size: 13px; font-weight: 500; color: var(--muted); }
.gk { font-size: 19px; font-weight: 900; color: var(--pink-dark); font-variant-numeric: tabular-nums; white-space: nowrap; }
.empty { padding: 20px 0; color: var(--muted); font-size: 14px; }
.other button, .clear { min-height: 44px; padding: 0 16px; border: 1px solid var(--pink-dark); border-radius: 10px; background: #fff; color: var(--pink-dark); font-weight: 700; }
.other input { width: 120px; }
.notes { margin: 28px 0; font-size: 13px; color: var(--muted); }
.notes ul { padding-left: 1.3em; }
.notes a { color: var(--pink-dark); }
.cta { margin: 32px 0; padding: 22px 18px; border-radius: 14px; background: #3b2933; color: #fff; text-align: center; }
.cta h2 { margin: 0 0 8px; font-size: 19px; }
.cta p { font-size: 14px; text-align: left; }
.cta .cta-sub { margin-top: 8px; font-size: 13px; text-align: center; }
.cta a { color: #fff; font-weight: 900; }
.cta-main { display: block; margin-top: 14px; padding: 14px; border-radius: 10px; background: var(--pink-dark); text-decoration: none; }
.cta-link { display: inline-block; margin-top: 6px; padding: 10px; font-size: 14px; }
.cta a:focus-visible { outline-color: #fff; }
.tray { position: fixed; left: 0; right: 0; bottom: 0; z-index: 3; background: #fff; border-top: 2px solid var(--pink); padding: 10px 0 calc(10px + env(safe-area-inset-bottom)); }
.picked { list-style: none; max-height: 30vh; overflow-y: auto; }
.picked li { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 8px; font-size: 14px; padding: 2px 0; }
.picked span { overflow-wrap: anywhere; }
.qty { display: flex; align-items: center; }
.qty button { width: 44px; height: 44px; border: 1px solid var(--line); border-radius: 10px; background: #fff; font-size: 18px; font-weight: 700; }
.qty b { min-width: 2.2em; text-align: center; font-variant-numeric: tabular-nums; }
.sum { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.total { font-size: 30px; line-height: 1.3; font-weight: 900; color: var(--pink-dark); font-variant-numeric: tabular-nums; }
.clear { flex: none; white-space: nowrap; }
.total small { margin-left: 8px; padding: 2px 8px; border: 1px solid var(--pink-dark); border-radius: 6px; font-size: 13px; font-weight: 700; vertical-align: 5px; white-space: nowrap; }
.tray-link { display: inline-block; padding: 8px 0 4px; font-size: 13px; color: var(--pink-dark); }
.formula { font-size: 13px; color: var(--muted); }
</style>
</head>
<body>
<header><div class="wrap">
  <div class="brand">ETERNALd.c.t</div>
  <h1>__TITLE__</h1>
  <p class="lead">このギフトでライブスコアは何K増える？</p>
  <p>推しボーナスを選んで、ギフトを押すだけ。何個でも足せます。</p>
</div></header>

<main class="wrap">
  <h2 id="bonus-h">1. 配信者の推しボーナス</h2>
  <div class="presets" id="presets" role="group" aria-labelledby="bonus-h"></div>
  <div class="field"><label for="bonus">正確な%がわかる場合</label><input id="bonus" type="number" inputmode="decimal" min="0" max="__BONUS_MAX__" step="0.1"><span>%</span></div>
  <p class="hint">称号は配信者のプロフィールに出ます。称号のボタンは、その称号がつく最低の%で計算します。</p>

  <h2>2. ギフトを選ぶ</h2>
  <div class="search"><input id="q" type="search" placeholder="ギフト名・コイン数で探す" aria-label="ギフト名・コイン数で探す" autocomplete="off"><div class="picked-group" id="group-bar" hidden><span id="group-name"></span><button type="button" id="group-clear">コイン数を選び直す</button></div></div>
  <div class="pick" id="pick" role="group" aria-label="コイン数から選ぶ"></div>
  <p class="pick-all" id="pick-all">すべてのギフト</p>
  <ul class="gifts" id="gifts"></ul>
  <p class="empty" id="empty" hidden>見つかりません。下の「一覧にないギフト」にコイン数を入れてください。</p>

  <h2>一覧にないギフト</h2>
  <form class="field other" id="other"><label for="coins">コイン数</label><input id="coins" type="number" inputmode="numeric" min="1" max="1000000" step="1" required><button>足す</button></form>
  <p class="hint">一覧に見つからないギフトは、コイン数を入れて計算できます。</p>

  __CTA__

  <section class="notes">
    <h2>この計算について</h2>
    <ul>
      <li>コイン数 × __MULTIPLIER__ × 推しボーナス（10%なら1.1倍）で出した目安です。1K＝1,000。</li>
      <li>ColorSingは正式な計算式を公開していません。コメント・視聴・いいねなどの分は入っていないため、実際の増え方とは差が出ます。</li>
      <li>コイン数は<span id="as-of">__AS_OF__</span>時点の通常価格です。割引で送る場合は、実際に使うコイン数を入れてください。</li>
      <li>ギフトの一覧は<a href="__SOURCE_URL__">カラーシングのギフト一覧</a>をもとにしています。ColorSingの運営会社が作ったページではありません。</li>
    </ul>
  </section>
</main>

<div class="tray"><div class="wrap">
  <ul class="picked" id="picked"></ul>
  <div class="sum">
    <div aria-live="polite"><div class="total"><span id="total"></span><small>目安</small></div><div class="formula" id="formula"></div></div>
    <button class="clear" id="clear" hidden>すべて消す</button>
  </div>
  __TRAY_LINK__
</div></div>

<script>
const CONFIG = __CONFIG_JSON__;
const KEY = 'eternal-gift-meter-bonus';
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const num = n => n.toLocaleString('ja-JP');
let bonus = 0;

// 計測（GA4）。タグが入っているホームページ版だけで動く
const track = (name, params) => { if (typeof gtag === 'function') gtag('event', name, params); };
let started = false;
function trackGift(name, coins) {
  const params = { gift_name: name, gift_coins: coins, bonus_percent: bonus };
  if (!started) { started = true; track('gift_meter_start', params); }
  track('gift_meter_add', params);
}
document.addEventListener('click', e => {
  const a = e.target.closest('a[href]');
  if (a && a.hostname === location.hostname) track('gift_meter_to_site', { link_url: a.href, link_text: a.textContent.trim(), link_id: a.id });
});
const picked = new Map(); // 名前 → {coins, qty}

// 推しボーナスは0.1%単位なので、整数で計算して小数の誤差を避ける
const points = coins => coins * CONFIG.coin_multiplier * (1000 + Math.round(bonus * 10)) / 1000;
function k(coins) {
  const v = points(coins) / 1000;
  return v.toLocaleString('ja-JP', { maximumFractionDigits: v < 1 ? 3 : 2 }) + 'K';
}
// ひらがな／カタカナ・全角／半角・カンマの違いを無視して探す
const norm = s => s.normalize('NFKC').toLowerCase().replace(/[\u3041-\u3096]/g, c => String.fromCharCode(c.charCodeAt(0) + 96)).replace(/[\s,]/g, '');

function clampBonus(v) {
  v = Number(v);
  return Number.isFinite(v) ? Math.round(Math.min(CONFIG.bonus_max, Math.max(0, v)) * 10) / 10 : 0;
}
function setBonus(v, fromInput) {
  bonus = clampBonus(v);
  if (!fromInput) $('bonus').value = bonus;
  try { localStorage.setItem(KEY, bonus); } catch (e) {}
  render();
}
function add(name, coins, n = 1) {
  const item = picked.get(name) || { coins, qty: 0 };
  item.qty = Math.min(9999, item.qty + n);
  if (item.qty > 0) picked.set(name, item); else picked.delete(name);
  renderTray();
}
function renderTray() {
  const focus = document.activeElement && document.activeElement.dataset.key;
  $('picked').replaceChildren(...[...picked].map(([name, { coins, qty }]) => {
    const li = el('li'), q = el('div', 'qty');
    const btn = (sign, n, label) => {
      const b = el('button', '', sign);
      b.dataset.key = name + sign; b.setAttribute('aria-label', name + label); b.onclick = () => add(name, coins, n);
      return b;
    };
    q.append(btn('−', -1, 'を1つ減らす'), el('b', '', qty), btn('＋', 1, 'を1つ増やす'));
    li.append(el('span', '', name + '　' + k(coins * qty)), q);
    return li;
  }));
  if (focus) { const b = [...$('picked').querySelectorAll('button')].find(b => b.dataset.key === focus); if (b) b.focus(); }
  const sum = [...picked.values()].reduce((s, i) => s + i.coins * i.qty, 0);
  $('total').textContent = '+' + k(sum);
  $('formula').textContent = sum
    ? `${num(sum)}コイン × ${CONFIG.coin_multiplier} × ${(1 + bonus / 100).toFixed(3).replace(/0$/, '')}`
    : 'ギフトを押すと、ここに合計が出ます';
  $('clear').hidden = !sum;
  if ($('gift-meter-tray')) $('gift-meter-tray').hidden = !sum;
  document.body.style.paddingBottom = document.querySelector('.tray').offsetHeight + 24 + 'px';
}
function render() {
  document.querySelectorAll('#presets button').forEach(b => b.setAttribute('aria-pressed', Number(b.dataset.p) === bonus));
  rows.forEach(r => { r.k.textContent = '+' + k(r.coins); });
  renderTray();
}

$('presets').append(...CONFIG.bonus_presets.map(p => {
  const b = el('button', '', p.label);
  b.dataset.p = p.percent;
  b.append(el('small', '', p.percent ? p.percent + '%〜' : '0%'));
  b.onclick = () => setBonus(p.percent);
  return b;
}));
let rows = [];
// コイン数から選ぶボタン。分け方はギフト一覧ページ（ETERNAL- の colorsing-gift/build.py の GROUPS）と同じ
const GROUPS = [
  ['Sギフト', Array.from({ length: 15 }, (_, i) => [i + 1, i + 1])],
  ['Mギフト', [[70, 99], [100, 199], [200, 299], [300, 499], [500, 699], [700, 989]]],
  ['Lギフト', [[990, 1499], [1500, 1999], [2000, 2999], [3000, 3999], [4000, Infinity]]],
];
let group = null; // 選んでいる [下限, 上限]
const inGroup = (coins, g) => coins >= g[0] && coins <= g[1];
const groupLabel = ([lo, hi]) => lo === hi ? num(lo) : hi === Infinity ? num(lo) + '以上' : num(lo) + '〜' + num(hi);
const groupCount = g => rows.filter(r => inGroup(r.coins, g)).length;
function buildPick() {
  $('pick').replaceChildren(...GROUPS.flatMap(([title, list]) => {
    const box = el('div', list.length > 6 ? '' : 'wide');
    box.append(...list.filter(groupCount).map(g => {
      const b = el('button', '', groupLabel(g)), n = groupCount(g);
      b.type = 'button';
      b.setAttribute('aria-label', groupLabel(g) + 'コイン（' + n + '種類）');
      b.append(el('small', '', n + '種類'));
      b.onclick = () => { group = g; $('q').value = ''; filter(); toList(); };
      return b;
    }));
    return box.children.length ? [el('p', '', title + '（コイン数）'), box] : [];
  }));
}
// 検索欄を画面の一番上に合わせる（選んだギフトがすぐ下に並ぶ）
function toList() {
  const top = document.querySelector('.search').previousElementSibling;
  window.scrollTo({ top: top.getBoundingClientRect().bottom + window.scrollY, behavior: 'instant' });
}
function buildRows(gifts) {
  rows = gifts.map(g => {
  const li = el('li'), b = el('button'), name = el('span', 'gname', g.name), kEl = el('span', 'gk');
  name.append(el('span', 'gcoins', num(g.coins) + 'コイン'));
  b.append(name, kEl);
  b.onclick = () => { add(g.name, g.coins); trackGift(g.name, g.coins); };
  li.append(b);
  return { li, k: kEl, coins: g.coins, key: norm(g.name) };
});
  $('gifts').replaceChildren(...rows.map(r => r.li));
  buildPick();
}
buildRows(CONFIG.gifts);
function filter() {
  const q = norm($('q').value);
  let hit = 0;
  if (q) group = null; // 名前で探すときは、全部のギフトから探す
  rows.forEach(r => {
    const ok = group ? inGroup(r.coins, group) : r.key.includes(q) || String(r.coins) === q;
    r.li.hidden = !ok; hit += ok;
  });
  $('pick').hidden = $('pick-all').hidden = !!(q || group);
  $('group-bar').hidden = !group;
  if (group) $('group-name').textContent = groupLabel(group) + 'コイン（' + hit + '種類）';
  $('empty').hidden = hit > 0;
}
$('q').oninput = filter;
$('group-clear').onclick = () => { group = null; filter(); toList(); };
$('bonus').oninput = e => setBonus(e.target.value, true);
$('bonus').onchange = () => { $('bonus').value = bonus; };
$('other').onsubmit = e => {
  e.preventDefault();
  const c = Number($('coins').value);
  add(num(c) + 'コインのギフト', c);
  trackGift('直接入力', c);
  $('coins').value = '';
};
$('clear').onclick = () => { picked.clear(); renderTray(); };

let saved = 0;
try { saved = localStorage.getItem(KEY) || 0; } catch (e) {}
setBonus(saved);

// ホームページ版: ギフト一覧ページの表を読み、追加・値段の変更を自動で反映する（失敗したら埋め込みの一覧のまま）
if (CONFIG.gift_page) fetch(CONFIG.gift_page).then(r => r.ok ? r.text() : Promise.reject()).then(text => {
  const doc = new DOMParser().parseFromString(text, 'text/html');
  const gifts = [...doc.querySelectorAll('.gift-group tbody tr')].map(tr => ({
    name: tr.cells[0].textContent.trim(), coins: Number(tr.cells[1].textContent.replace(/[^0-9]/g, '')),
  })).filter(g => g.name && g.coins > 0);
  if (!gifts.length) return;
  buildRows(gifts); filter(); render();
  const date = doc.body.textContent.match(/(\d{4}年\d{1,2}月\d{1,2}日)時点の一覧/);
  if (date) $('as-of').textContent = date[1];
}).catch(() => {});
</script>
</body>
</html>"""

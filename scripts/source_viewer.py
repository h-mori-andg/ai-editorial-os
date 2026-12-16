#!/usr/bin/env python3
"""事実確認用HTMLを作る。画面は ①ソース一覧 → ②方針 → ③記事 の順。

使い方:
  python3 source_viewer.py <draft.md> <sources.md> <map.json> [--plan plan.md] [--top todo.md] [--fig 行=図.png ...] [-o out.html]

--fig は【図版案：…】の行に図版の画像を埋め込む（HTML単体でスマホに送っても見える）。
--md 行=別ファイル.md#見出しの語 は、その見出しの節（次の ## まで）を表としてその行の下に出す（製品一覧表の案など・原稿は変えない）。

map.json は {"段落の行番号": ["S1", "S3", ...]} の形（行番号はドラフトの1始まり）。
要素は {"id": "S12", "page": "PDF p.25（紙面24）", "kw": ["売上高", "1,000万円"]} とも書ける。1つの出典に PDF が複数あるときは "url" で開く PDF を指定する（なければ出典の1本目の URL）。
段落を押すとカードの上に「どこを見るか」（ページ・探すキーワード・そのページを開くリンク）が出る
（長いPDFだと、出典カードだけではどのページを見ればよいかわからないため）。

sources.md は次のどちらかの表を読む。
- ソース一覧（推奨）：| S1 | 資料 | URL | 発表日 | 一次/二次 | 解説 | 記事で使う数字・事実 | 原文の要所 |
- 素材パック（旧）：| A-1 | 数値／事実 | 原文 | 出典URL | 発表日 | 取得日 | 一次/二次 |
  （「出典A＝https://...」の行と、出典URL欄の「出典A」「同上（B-2）」を解決する）
"""
import argparse
import base64
import html
import json
import re
import urllib.parse
from pathlib import Path

ROW_S = re.compile(r'^\|\s*([A-Z]\d+)\s*\|(.*)\|\s*$')
ROW_A = re.compile(r'^\|\s*([A-Z]-\d+)\s*\|(.*)\|\s*$')
ALIAS = re.compile(r'(出典[A-Z0-9]+)＝(https?://\S+)')
URL = re.compile(r'https?://[^\s（）()|、，]+')
NUM = re.compile(r'[0-9０-９][0-9０-９,，.．]*')
OPT = re.compile(r'(【省略可：[^】]*】)')  # 【省略可：…】


def cells_of(rest, n):
    cells = [c.strip() for c in rest.split('|')]
    return cells + [''] * (n - len(cells))


def parse_sources(text):
    rows = {}
    for line in text.splitlines():
        m = ROW_S.match(line)
        if m:
            name, url, date, kind, note, use, quote = cells_of(m.group(2), 7)[:7]
            rows[m.group(1)] = {'name': name, 'urls': URL.findall(url), 'date': date,
                                'kind': kind, 'note': note, 'use': use, 'quote': quote,
                                'src': url + use}
    if rows:
        return rows
    aliases = dict(ALIAS.findall(text))
    for line in text.splitlines():
        m = ROW_A.match(line)
        if m:
            fact, quote, src, date, _, kind = cells_of(m.group(2), 6)[:6]
            rows[m.group(1)] = {'name': fact, 'quote': quote, 'src': src, 'date': date,
                                'kind': kind, 'note': '', 'use': ''}
    for r in rows.values():
        r['urls'] = resolve(r['src'], rows, aliases, set())
    return rows


def resolve(src, rows, aliases, seen):
    urls = URL.findall(src)
    for name, u in aliases.items():
        if name in src:
            urls.append(u)
    ref = re.search(r'同上（([A-Z]-\d+)', src)
    if ref and ref.group(1) in rows and ref.group(1) not in seen:
        seen.add(ref.group(1))
        urls += resolve(rows[ref.group(1)]['src'], rows, aliases, seen)
    return list(dict.fromkeys(urls))


def fragments(quote):
    """原文の "…" ごとにテキストフラグメントを作る（Chromeで該当箇所に飛んで色がつく）。"""
    out = []
    for q in re.findall(r'"([^"]+)"', quote):
        q = q.lstrip('.… ')
        head = ' '.join(q.split()[:6]) if q[:40].isascii() else q[:20]
        out.append('#:~:text=' + urllib.parse.quote(head))
    return out


def fragment(quote):
    f = fragments(quote)
    return f[0] if f else ''


def anchor(url, r):
    """PDFはテキストフラグメントが効かないので、p.123 のような書き方からページに飛ばす。"""
    if url.lower().endswith('.pdf'):
        pg = re.search(r'p\.(\d+)', r['src'] + r['use'])
        return url + (f'#page={pg.group(1)}' if pg else '')
    return url + fragment(r['quote'])


def mark_numbers(s):
    return NUM.sub(lambda m: f'<mark>{m.group(0)}</mark>', s)


def inline(s):
    s = html.escape(s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    return re.sub(r'`(.+?)`', r'<code>\1</code>', s)


def md_to_html(text):
    """方針メモ用の最小限のMarkdown（見出し・表・箇条書き・段落）。"""
    out, table = [], []

    def flush():
        if table:
            head, *rest = [r for r in table if not re.match(r'^\|[\s:|-]+\|$', r)]
            th = ''.join(f'<th>{inline(c.strip())}</th>' for c in head.strip('|').split('|'))
            trs = ''.join('<tr>' + ''.join(f'<td>{inline(c.strip())}</td>' for c in r.strip('|').split('|')) + '</tr>' for r in rest)
            out.append(f'<table><tr>{th}</tr>{trs}</table>')
            table.clear()

    for line in text.splitlines():
        t = line.rstrip()
        if t.startswith('|'):
            table.append(t)
            continue
        flush()
        if not t.strip():
            continue
        if t.startswith('#'):
            lv = min(len(t) - len(t.lstrip('#')) + 1, 4)
            out.append(f'<h{lv}>{inline(t.lstrip("# "))}</h{lv}>')
        elif re.match(r'^\s*([-*]|\d+\.)\s', t):
            item = re.sub(r'^\s*([-*]|\d+\.)\s', '', t)
            out.append(f'<li>{inline(item)}</li>')
        else:
            out.append(f'<p>{inline(t)}</p>')
    flush()
    return '\n'.join(out)


def source_card(rid, r):
    links = ''.join(
        f'<a href="{html.escape(anchor(u, r) if k == 0 else u)}" target="_blank" rel="noopener">{html.escape(u)}</a>'
        for k, u in enumerate(r['urls'])) or '<p class="meta">URLなし</p>'
    parts = [f'<h4>{rid}　{html.escape(r["name"])}</h4>',
             f'<p class="meta">{html.escape(r["date"])}　{html.escape(r["kind"])}</p>']
    if r['note']:
        parts.append(f'<p>{html.escape(r["note"])}</p>')
    if r['use']:
        parts.append(f'<p class="use"><b>記事で使う：</b>{mark_numbers(html.escape(r["use"]))}</p>')
    if r['quote']:
        parts.append(f'<blockquote>{mark_numbers(html.escape(r["quote"]))}</blockquote>')
    parts.append(links)
    fr = fragments(r['quote'])
    if len(fr) > 1 and r['urls'] and not r['urls'][0].lower().endswith('.pdf'):
        parts.append('<p class="meta">原文の箇所へ：' + '　'.join(
            f'<a href="{html.escape(r["urls"][0] + f)}" target="_blank" rel="noopener">{"①②③④⑤⑥⑦⑧"[k]}</a>'
            for k, f in enumerate(fr[:8])) + '</p>')
    return ''.join(parts)


def fig_img(path):
    if not path:
        return ''
    b = base64.b64encode(Path(path).read_bytes()).decode()
    return f'<img class="fig" alt="{html.escape(Path(path).stem)}" src="data:image/png;base64,{b}">'


def md_block(specs):
    out = []
    for spec in specs or []:
        path, _, key = spec.partition('#')
        text = Path(path).read_text(encoding='utf-8')
        m = re.search(r'^## [^\n]*' + re.escape(key) + r'[^\n]*\n(.*?)(?=^## |^---|\Z)', text, re.S | re.M)
        if not m:
            out.append(f'<div class="ins"><p class="meta">見つからない：{html.escape(spec)}</p></div>')
            continue
        title = text[m.start():text.index(chr(10), m.start())].lstrip('# ')
        out.append(f'<div class="ins"><p class="meta">案（{html.escape(Path(path).name)}・原稿には未反映）</p><h4>{html.escape(title)}</h4>{md_to_html(m.group(1))}</div>')
    return ''.join(out)


def build(draft_path, sources_path, map_path, plan_path=None, figs=None, mds=None, top_path=None, cuts=None):
    figs = figs or {}
    cuts = dict(cuts or {})  # --cut：行番号→{prio, chars, reason, effect}＝削除候補の印と理由
    cuts_note = md_to_html(cuts.pop('_note')) if '_note' in cuts else ''

    def cut_badge(no):
        c = cuts.get(str(no))
        if not c:
            return ''
        if c.get('short'):
            return f'<span class="cutb p{c["prio"]}">✂ 短縮候補・{c["prio"]}（約{c.get("saving", 0):,}字減）</span>'
        return f'<span class="cutb p{c["prio"]}">✂ 削除候補・{c["prio"]}（約{c["chars"]:,}字）</span>'
    mds = mds or {}
    src_text = Path(sources_path).read_text(encoding='utf-8')
    rows = parse_sources(src_text)
    raw = json.loads(Path(map_path).read_text(encoding='utf-8'))
    mapping, locs = {}, {}  # locs: {行: {S番号: {page, kw}}}
    for k, v in raw.items():
        ids = []
        for e in v:
            if isinstance(e, dict):
                ids.append(e['id'])
                locs.setdefault(k, {})[e['id']] = {'page': e.get('page', ''), 'kw': e.get('kw', []), 'url': e.get('url', '')}
            else:
                ids.append(e)
        mapping[k] = ids
    lines = Path(draft_path).read_text(encoding='utf-8').splitlines()

    body = []
    opt_list = []  # 【省略可】のある段落（行番号・書き出し・注記）
    tbl = []  # 連続する「|」行をまとめて表にする

    def flush_table():
        if not tbl:
            return
        ids = []
        for no, _ in tbl:
            for i in mapping.get(str(no), []):
                if i not in ids:
                    ids.append(i)
        rows = []
        for k, (no, t) in enumerate(tbl):
            cells = [c.strip() for c in t.strip().strip('|').split('|')]
            if all(re.fullmatch(r':?-{3,}:?', c) for c in cells):
                continue
            tag = 'th' if k == 0 else 'td'
            rids = mapping.get(str(no), [])
            rc = ''.join(f'<button class="chip{" missing" if i not in rows_src else ""}" data-id="{i}">{i}</button>' for i in rids)
            tds = ''.join(f'<{tag}>{mark_numbers(html.escape(re.sub(r"【出典：[^】]*】", "", c)))}</{tag}>' for c in cells)
            rows.append(f'<tr>{tds}<td class="rc">{rc}</td></tr>' if tag == 'td' else f'<tr>{tds}<th></th></tr>')
        chips = ''.join(f'<button class="chip{" missing" if i not in rows_src else ""}" data-id="{i}">{i}</button>' for i in ids)
        first = tbl[0][0]
        cc = f' cut p{cuts[str(first)]["prio"]}" id="L{first}" data-cut="{first}' if str(first) in cuts else ''
        body.append(f'<div class="para tbl{"" if ids else " nosrc"}{cc}"><label class="chk"><input type="checkbox" data-k="a{first}"> L{first}</label>'
                    f'{cut_badge(first)}<table>{"".join(rows)}</table><div class="chips">{chips}</div></div>')
        tbl.clear()

    rows_src = rows
    for no, line in enumerate(lines, 1):
        t = line.strip()
        if t.startswith('|'):
            tbl.append((no, t))
            continue
        flush_table()
        if not t or t == '---':
            continue
        if t.startswith('#'):
            level = min(len(t) - len(t.lstrip('#')), 3)
            body.append(f'<h{level}>{html.escape(t.lstrip("# "))}</h{level}>')
            continue
        ids = mapping.get(str(no), [])
        chips = ''.join(
            f'<button class="chip{" missing" if i not in rows else ""}" data-id="{i}">{i}</button>'
            for i in ids)
        cls = 'para' + ('' if ids else ' nosrc') + (' note' if t.startswith('【') else '')
        # 【省略可：…】は字数調整で削れる所の印＝帯と札で目立たせ、冒頭に一覧を出す
        opts = OPT.findall(t)
        if opts:
            cls += ' opt'
            opt_list.append((no, t[:24], opts))
        ptxt = ''.join(
            f'<span class="optb">✂ 省略可：{html.escape(p[5:-1])}</span>' if OPT.fullmatch(p) else mark_numbers(html.escape(p))
            for p in OPT.split(t) if p)
        if str(no) in cuts:
            cls += f' cut p{cuts[str(no)]["prio"]}'
        body.append(
            f'<div class="{cls}" data-line="{no}"{f" id=L{no}" if (opts or str(no) in cuts) else ""}{f" data-cut={no}" if str(no) in cuts else ""}>'
            f'<label class="chk"><input type="checkbox" data-k="a{no}"> L{no}</label>'
            f'{cut_badge(no)}<p>{ptxt}</p>{fig_img(figs.get(no))}{md_block(mds.get(no))}<div class="chips">{chips}</div></div>')

    flush_table()
    if top_path:  # --top：原稿タブの先頭に出す判断待ちのメモ（○×など）
        body.insert(0, '<div class="topnote">' + md_to_html(Path(top_path).read_text(encoding='utf-8')) + '</div>')
    if opt_list:
        total = sum(int(x.replace(',', '')) for _, _, os_ in opt_list for o in os_ for x in re.findall(r'約([\d,]+)字', o)[:1] if x.replace(',', '').isdigit())
        items = ''.join(f'<li><a href="#L{no}">L{no}</a> {html.escape(head)}…</li>' for no, head, _ in opt_list)
        body.insert(0, f'<div class="optsum"><b>✂ 省略可 {len(opt_list)}か所・合計 約{total:,}字</b><ul>{items}</ul></div>')
    if cuts:
        order = {'高': 0, '中': 1, '低': 2}
        groups = []
        for pr in ('高', '中', '低'):
            its = sorted(((int(k), v) for k, v in cuts.items() if v['prio'] == pr), key=lambda x: x[0])
            if its:
                red = lambda v: v.get('saving', v['chars'])
                tot = sum(red(v) for _, v in its)
                lis = ''.join(f'<li><a href="#L{no}">L{no}</a> {html.escape(v.get("title", ""))}（約{red(v):,}字減）</li>' for no, v in its)
                groups.append(f'<p><b>{pr}：{len(its)}か所・約{tot:,}字減</b></p><ul>{lis}</ul>')
        cut_top = cuts_note or ''
        body.insert(0, f'<div class="cutsum"><b>✂ 削除候補（優先度つき）</b>　段落を押すと右に理由が出ます{cut_top}{"".join(groups)}</div>')
    used = {i for ids in mapping.values() for i in ids}
    cards = ''.join(
        f'<div class="card src" id="src-{rid}"><label class="chk2"><input type="checkbox" data-k="s{rid}"> 読んだ</label>'
        f'{source_card(rid, r)}</div>'
        for rid, r in rows.items() if rid in used or ROW_S.match(f'| {rid} |'))
    core = ''
    m = re.search(r'^##[^\n]*芯[^\n]*\n(.*?)(?=^## |\Z)', src_text, re.S | re.M)
    if m:
        core = '<div class="core"><h3>この記事で必ず確かめる数字（芯）</h3>' + md_to_html(m.group(1)) + '</div>'
    plan = md_to_html(Path(plan_path).read_text(encoding='utf-8')) if plan_path else '<p class="meta">方針メモ（--plan）が指定されていません。</p>'
    data = {rid: source_card(rid, r) for rid, r in rows.items()}
    loc_html = {}
    for k, d in locs.items():
        for rid, lc in d.items():
            url = (rows.get(rid) or {}).get('urls', [''])
            url = url[0] if url else ''
            # 対応表に "url" があればそれを使う（1つの出典に PDF が複数あるとき、段落ごとに開く PDF を選べる）
            if lc.get('url'):
                url = lc['url']
            elif not url.lower().endswith('.pdf'):
                pdfs = [u for u in (rows.get(rid) or {}).get('urls', []) if u.lower().endswith('.pdf')]
                if 'PDF' in lc['page'] and len(pdfs) == 1:
                    url = pdfs[0]
            pg = re.search(r'p\.?\s*(\d+)', lc['page'])
            link = (f'<a href="{html.escape(url)}#page={pg.group(1)}" target="_blank" rel="noopener">このページを開く</a>'
                    if url.lower().endswith('.pdf') and pg else '')
            kws = ''.join(f'<code>{html.escape(w)}</code>' for w in lc['kw'])
            loc_html.setdefault(k, {})[rid] = (f'<div class="loc"><b>どこを見るか</b>　{html.escape(lc["page"])}'
                                               + (f'<br>探す語：{kws}' if kws else '') + link + '</div>')

    return (TEMPLATE.replace('{{TITLE}}', html.escape(Path(draft_path).stem))
            .replace('{{CORE}}', core).replace('{{SOURCES}}', cards)
            .replace('{{PLAN}}', plan).replace('{{BODY}}', '\n'.join(body))
            .replace('{{DATA}}', json.dumps(data, ensure_ascii=False))
            .replace('{{LOCS}}', json.dumps(loc_html, ensure_ascii=False))
            .replace('{{CUTS}}', json.dumps({k: {'h': f'<h4>✂ 削除候補・{v["prio"]}（約{v["chars"]:,}字）</h4><p><b>理由</b>　{html.escape(v["reason"])}</p>' + (f'<p><b>削った場合</b>　{html.escape(v["effect"])}</p>' if v.get('effect') else '') + (f'<p><b>短縮案</b>（{v.get("kind", "")}・約{v.get("saving", 0):,}字減）</p><div class="ins">{mark_numbers(html.escape(re.sub(r"【出典：[^】]*】", "", v["short"])))}</div>' if v.get('short') else '')} for k, v in cuts.items()}, ensure_ascii=False))
            .replace('{{KEY}}', html.escape(Path(draft_path).name)))


TEMPLATE = """<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>事実確認 {{TITLE}}</title>
<style>
:root{--bg:#fafaf7;--fg:#222;--sub:#666;--line:#ddd;--mark:#fff3a8;--chip:#e8eefc;--ok:#e6f4ea;--warn:#fde8e8;--panel:#fff;--acc:#2f5fb8;--opt:#efe8fc;--optfg:#4b2e99}
@media (prefers-color-scheme:dark){:root{--bg:#1c1c1e;--fg:#eee;--sub:#aaa;--line:#444;--mark:#5a4d00;--chip:#2c3550;--ok:#1f3a27;--warn:#4a2222;--panel:#26262a;--acc:#8fb0f0;--opt:#352b52;--optfg:#d6c8ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.8 "Hiragino Sans",sans-serif}
nav{position:sticky;top:0;z-index:2;display:flex;gap:4px;padding:8px 16px;background:var(--bg);border-bottom:1px solid var(--line)}
nav button{border:1px solid var(--line);background:var(--panel);color:var(--fg);border-radius:6px;padding:6px 14px;cursor:pointer;font-size:14px}
nav button.on{border-color:var(--acc);color:var(--acc);font-weight:bold}
nav .meta{margin-left:auto;align-self:center}
.view{display:none}.view.on{display:block}
.pad{max-width:880px;margin:0 auto;padding:16px}
.card{border:1px solid var(--line);background:var(--panel);border-radius:8px;padding:12px 14px;margin:10px 0;position:relative}
.card.done{background:var(--ok)}.card h4{margin:0 0 4px;padding-right:70px}
.chk2{position:absolute;right:12px;top:10px;font-size:12px;color:var(--sub)}
.core{border:2px solid var(--acc);border-radius:8px;padding:8px 16px;margin:8px 0 16px}
.wrap{display:grid;grid-template-columns:minmax(0,1fr) 420px;height:calc(100vh - 52px)}
main{overflow:auto;padding:16px 24px}aside{overflow:auto;border-left:1px solid var(--line);background:var(--panel);padding:16px}
.para{position:relative;padding:6px 8px 6px 64px;border-radius:6px;margin:6px 0;cursor:pointer}
.para.done{background:var(--ok)}.para.nosrc:not(.note){border-left:3px solid #e0a000;cursor:default}
.para p{margin:0}.para .ins{border:1px dashed var(--acc);border-radius:6px;padding:6px 10px;margin:8px 0;background:var(--bg)}.para .ins h4{margin:4px 0}.para img.fig{display:block;max-width:100%;margin:8px 0;border:1px solid var(--line);background:#fff}.para.tbl table{margin:0}.para.tbl td.rc{white-space:nowrap;border:0}.chk{position:absolute;left:6px;top:8px;font-size:12px;color:var(--sub)}
mark{background:var(--mark);color:inherit;padding:0 1px}
.para.opt{border-left:4px dashed var(--optfg)}.optb{display:inline-block;font-size:12px;line-height:1.5;background:var(--opt);color:var(--optfg);border-radius:4px;padding:2px 6px;margin:4px 0 0}.optsum{background:var(--opt);color:var(--optfg);border-radius:6px;padding:8px 12px;margin:0 0 12px}.topnote{border:2px solid var(--acc);border-radius:6px;padding:8px 12px;margin:0 0 12px}.topnote table{font-size:13px}.optsum ul{margin:4px 0 0;padding-left:1.2em}.optsum a{color:inherit}
.chip{border:0;background:var(--chip);color:var(--fg);border-radius:10px;padding:1px 8px;margin:4px 4px 0 0;font-size:12px;cursor:pointer}
.chip.missing{background:var(--warn)}.para.cut.p高{border-right:5px solid #d33}.para.cut.p中{border-right:5px solid #e0a000}.para.cut.p低{border-right:5px solid #9a9a9a}.cutb{display:inline-block;font-size:12px;line-height:1.5;border-radius:4px;padding:1px 6px;margin:0 0 4px;color:#fff}.cutb.p高{background:#c33}.cutb.p中{background:#b07800}.cutb.p低{background:#777}.cutsum{border:2px solid #c33;border-radius:6px;padding:8px 12px;margin:0 0 12px}.cutsum ul{margin:2px 0 6px;padding-left:1.2em}.cutsum a{color:inherit}.card.cutc{border:2px solid #c33}.para.sel{outline:2px solid var(--acc)}
.loc{background:var(--mark);border-radius:6px;padding:6px 10px;margin:0 0 8px;font-size:13px}.loc code{display:inline-block;background:var(--bg);border:1px solid var(--line);border-radius:4px;padding:0 5px;margin:2px 4px 0 0;font-size:12px;user-select:all}
blockquote{margin:8px 0;padding:8px;border-left:3px solid var(--line);font-size:13px}
.meta{color:var(--sub);font-size:12px}a{color:var(--acc)}.card a,aside a{display:block;font-size:12px;word-break:break-all;margin:4px 0}
table{border-collapse:collapse;width:100%;font-size:13px;margin:8px 0}td,th{border:1px solid var(--line);padding:4px 6px;vertical-align:top;text-align:left}
li{margin-left:1.2em}
@media (max-width:800px){.wrap{grid-template-columns:1fr;height:auto}aside{border-left:0;border-top:1px solid var(--line)}}
</style></head><body>
<nav><button data-v="v3" class="on">① 原稿</button><button data-v="v1">② ソース</button><button data-v="v2">③ 方針</button>
<span class="meta">はじめに③方針 → ①原稿をチェック → 深く読むときは②ソース／チェックとタブはこのブラウザに保存</span></nav>
<section id="v1" class="view"><div class="pad">{{CORE}}{{SOURCES}}</div></section>
<section id="v2" class="view"><div class="pad">{{PLAN}}</div></section>
<section id="v3" class="view on"><div class="wrap"><main>
<p class="meta">数字＝黄色／段落を押すと右に出典／オレンジの線＝出典の紐づけなし（問い・見立ての段落）</p>
{{BODY}}
</main><aside id="panel"><p class="meta">段落を押すと、ここに出典の解説・原文・リンクが出ます。リンクはChromeなら原文の該当箇所に飛びます（PDFはページ指定）。原文の要所に "…" が複数あるときは「原文の箇所へ：①②」でそれぞれに飛べます。</p></aside></div></section>
<script>
const DATA={{DATA}};const LOCS={{LOCS}};const CUTS={{CUTS}};const KEY='srcview:{{KEY}}';
let st={};try{st=JSON.parse(localStorage.getItem(KEY)||'{}')}catch(e){}
const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(st))}catch(e){}};
const show=(v,top)=>{const b=document.querySelector('nav button[data-v="'+v+'"]');if(!b)return;
  document.querySelectorAll('nav button,.view').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');document.getElementById(v).classList.add('on');if(top)window.scrollTo(0,0)};
document.querySelectorAll('nav button').forEach(b=>b.addEventListener('click',()=>{show(b.dataset.v,true);st._tab=b.dataset.v;save()}));
if(st._tab)show(st._tab,false);
document.querySelectorAll('input[type=checkbox]').forEach(c=>{
  const box=c.closest('.para,.card');if(st[c.dataset.k]){c.checked=true;box.classList.add('done')}
  c.addEventListener('change',()=>{st[c.dataset.k]=c.checked;box.classList.toggle('done',c.checked);save()})});
document.querySelectorAll('.para').forEach(p=>p.addEventListener('click',e=>{
  if(e.target.closest('input,label'))return;
  const ids=[...new Set([...p.querySelectorAll('.chip')].map(c=>c.dataset.id))];const ct=CUTS[p.dataset.cut];if(!ids.length&&!ct)return;
  document.querySelectorAll('.para.sel').forEach(x=>x.classList.remove('sel'));p.classList.add('sel');
  document.getElementById('panel').innerHTML=(ct?'<div class="card cutc">'+ct.h+'</div>':'')+ids.map(i=>'<div class="card">'+(((LOCS[p.dataset.line]||{})[i])||'')+(DATA[i]||'<h4>'+i+'</h4><p>ソース一覧に見つからない</p>')+'</div>').join('')}));
document.querySelectorAll('.para.cut.nosrc').forEach(p=>p.style.cursor='pointer');
</script></body></html>
"""


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('draft')
    ap.add_argument('sources')
    ap.add_argument('map')
    ap.add_argument('--plan')
    ap.add_argument('--fig', action='append', default=[], help='行番号=画像のパス（繰り返し可）')
    ap.add_argument('--md', action='append', default=[], help='行番号=別ファイル.md#見出しの語（繰り返し可）')
    ap.add_argument('--top', help='原稿タブの先頭に出すメモ（.md）')
    ap.add_argument('--cut', help='削除候補の .json（行番号→{prio:高/中/低, chars, title, reason, effect}。"_note" に一覧の前書き）')
    ap.add_argument('-o', '--out')
    a = ap.parse_args()
    mds = {}
    for f in a.md:
        k, v = f.split('=', 1)
        mds.setdefault(int(k), []).append(v)
    out = Path(a.out or Path(a.draft).with_name(Path(a.draft).stem + '-factcheck.html'))
    cuts = json.loads(Path(a.cut).read_text(encoding='utf-8')) if a.cut else {}
    out.write_text(build(a.draft, a.sources, a.map, a.plan, {int(k): v for k, v in (f.split('=', 1) for f in a.fig)}, mds, a.top, cuts), encoding='utf-8')
    print(out)

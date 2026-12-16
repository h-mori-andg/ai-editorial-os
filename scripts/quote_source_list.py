#!/usr/bin/env python3
"""v2 本文のかぎ括弧を上から順に拾い、文字起こしの原文と話者・時刻を並べる。

ユーザーが v2 を仕上げるときの聞き返し用。かぎ括弧の中はフォーマルに整えるのが既定
（意味の歪曲だけが問題）なので、「近さ」が低い引用＝大きく言い換えた／原文が
見つからない引用だけを聞き返せばよい。

使い方：
  python3 quote_source_list.py <v2.md> <transcript.txt> [--append] [--min 10]
    --append  v2 の末尾に「ここから原稿外」の印と「## 引用の原文リスト（docx 化の前に削除）」を
              書き足す（リストが既にあれば置き換える・印が既にあれば足さない）。指定しなければ標準出力に出すだけ
              md→docx 変換の道具を使うなら、印より下を切るようにしておく
文字起こしの形式：[speaker1 01:24] 本文 …（transcribe.py の出力）／[Speaker 1 00:01:24] の行の次に本文（クレンジング版）も可
"""
import argparse
import difflib
import re
import sys

HEAD = '## 引用の原文リスト（docx 化の前に削除）'
MARK = '―――― ここから原稿外（docx にしない）――――'
MARK_RE = re.compile(r'^.*ここから原稿外.*$', re.M)
REVIEW_CUT = re.compile(r'^#+[^\n]*(🔴|🔊|🟡|🟢|懸念|再チェック|reviewer|レビュー|照合結果)', re.M)
SEG = re.compile(r'^\[([^\]]+?)\s+(\d{1,2}:\d{2}(?::\d{2})?)\]\s*(.*)$')  # 話者名に空白があってもよい（[Speaker 1 00:00:00]）


def load_segments(path):
    segs = []
    for line in open(path, encoding='utf-8', errors='replace'):
        m = SEG.match(line.strip())
        if m:
            sp = m.group(1)
            if re.fullmatch(r'[Ss]peaker\s*\d+', sp):
                sp = re.sub(r'\s', '', sp).lower()  # Speaker 1 → speaker1（--names と同じ形にそろえる）
            segs.append((sp, m.group(2), m.group(3)))
        elif segs and line.strip():
            sp, t, tx = segs[-1]
            segs[-1] = (sp, t, tx + line.strip())
    return segs


def norm(s):
    return re.sub(r'[\s、。，．・「」『』（）()！？!?…ー―—-]', '', s)


def bigrams(s):
    return {s[i:i + 2] for i in range(len(s) - 1)}


def body_of(text):
    text = MARK_RE.split(text.split(HEAD)[0], maxsplit=1)[0]
    m = REVIEW_CUT.search(text)
    return text[:m.start()] if m else text


def quotes(body, min_len):
    head = ''
    for line in body.split('\n'):
        st = line.strip()
        # 見出し＝# 行、または全角スペースで始まらない短い行（媒体の納品形式は # を使わないことが多い）
        if line.startswith('#') or (st and not line.startswith('　') and len(st) <= 40
                                    and '。' not in st and not re.match(r'^\d+[.．]', st)):
            head = st.lstrip('#').strip()
            continue
        for q in re.findall(r'「([^「」]*(?:「[^「」]*」[^「」]*)*)」', line):
            if len(norm(q)) >= min_len:
                yield head, q, line


def best_match(q, segs, grams):
    nq = norm(q)
    bq = bigrams(nq)
    if not bq:
        return None
    best = (0.0, -1)
    for i in range(len(segs)):
        g = set().union(*grams[i:i + 3])  # 発言が3区切りまでまたがっても拾う
        sc = len(bq & g) / len(bq)
        if sc > best[0]:
            best = (sc, i)
    sc, i = best
    if i < 0:
        return None
    text = ''.join(x[2] for x in segs[i:i + 3])
    m = difflib.SequenceMatcher(None, text, q, autojunk=False).find_longest_match(0, len(text), 0, len(q))
    lo = max(0, m.a - 20)
    hi = min(len(text), m.a + max(len(q), 40) + 30)
    clip = ('…' if lo else '') + text[lo:hi] + ('…' if hi < len(text) else '')
    # 話者・時刻は、窓の中でいちばん引用と重なる区切りから取る（聞き手の相づちを拾わない）
    j = max(range(i, min(i + 3, len(segs))), key=lambda k: len(bq & grams[k]))
    return sc, segs[j][0], segs[j][1], clip, j


def english_before(segs, j, interp):
    """通訳の行 j の直前にある、英語の話者の原文（つながった区切りをまとめる）。なければ None"""
    def is_en(tx):
        letters = [c for c in tx if c.isalpha()]
        return bool(letters) and sum(c.isascii() for c in letters) > len(letters) * 0.6
    k = j - 1
    while k >= 0 and segs[k][0].startswith(interp):
        k -= 1
    if k < 0 or not is_en(segs[k][2]):
        return None
    out = []
    while k >= 0 and not segs[k][0].startswith(interp) and is_en(segs[k][2]) and len(out) < 4:
        out.insert(0, segs[k])
        k -= 1
    return out[0][0], out[0][1], ' '.join(x[2] for x in out)


def cell(s, n):
    s = s.replace('|', '｜').replace('\n', ' ')
    return s if len(s) <= n else s[:n] + '…'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('draft')
    ap.add_argument('transcript')
    ap.add_argument('--append', action='store_true')
    ap.add_argument('--names', default='', help='話者ラベルの置き換え 例：speaker1=山田,speaker2=佐藤')
    ap.add_argument('--interp', default='通訳', help='通訳の話者ラベル（頭が一致すれば通訳とみなす）。当たった引用には直前の英語の原文を並べる')
    ap.add_argument('--min', type=int, default=10, help='これより短い引用（用語のかぎ括弧など）は拾わない')
    a = ap.parse_args()

    segs = load_segments(a.transcript)
    rename = dict(kv.split('=', 1) for kv in a.names.split(',') if '=' in kv)
    segs = [(rename.get(sp, sp), t, tx) for sp, t, tx in segs]
    if not segs:
        sys.exit('文字起こしに [話者 MM:SS] の行がない')
    grams = [bigrams(norm(s[2])) for s in segs]
    src = open(a.draft, encoding='utf-8').read()

    rows = ['', MARK, '', HEAD, '',
            '近さ＝本文の引用の文字が原文にどれだけ含まれるか（0〜1）。**0.5未満は大きな言い換えか原文なし＝聞き返す候補**。',
            '本文の段落に書いてある話者と、文字起こしの話者が違えば「⚠️話者」。',
            '通訳の行に当たった引用は、直前の英語の原文を並べる（「訳：原文と目で比べる」）。英語から訳した引用は文字が重ならないので近さで判断しない。',
            '', '| # | 見出し | 本文の引用 | 原文（文字起こし） | 話者・時刻 | 近さ |', '|---|---|---|---|---|---|']
    names = {re.sub(r'（.*', '', sp) for sp, _, _ in segs if not sp.startswith('speaker')}
    low = n = 0
    for n, (h, q, line) in enumerate(quotes(body_of(src), a.min), 1):
        r = best_match(q, segs, grams)
        if r is None:
            rows.append(f'| {n} | {cell(h, 16)} | 「{cell(q, 60)}」 | （見つからない） | — | — |')
            low += 1
            continue
        sc, sp, t, clip, j = r
        en = english_before(segs, j, a.interp) if a.interp and sp.startswith(a.interp) else None
        if en:
            esp, et, etx = en
            clip = f'【原文（英）{esp} {et}】{cell(etx, 160)}　【通訳】{clip}'
            sp, t = esp, et
            mark = ' 訳：原文と目で比べる'
        else:
            mark = ' ⚠️' if sc < 0.5 else ''
            low += sc < 0.5
        said = {nm for nm in names if re.search(re.escape(nm) + r'(氏|さん|様|さま)', line)}
        if len(said) == 1 and re.sub(r'（.*', '', sp) not in said:
            mark += f' ⚠️話者（本文は{next(iter(said))}）'
        rows.append(f'| {n} | {cell(h, 16)} | 「{cell(q, 60)}」 | {cell(clip, 300 if en else 110)} | {sp} {t} | {sc:.2f}{mark} |')
    rows.append('')
    rows.append(f'引用 {n} 件のうち、近さ0.5未満 {low} 件。')
    out = '\n'.join(rows) + '\n'

    if a.append:
        base = re.sub(r'\n---\s*$', '', src.split('\n' + HEAD)[0].rstrip('\n')) + '\n'
        if MARK_RE.search(base):  # 印がすでにある（writer が控えを置いた等）＝印は足さずに下へ並べる
            out = out.replace('\n' + MARK + '\n', '\n', 1)
        open(a.draft, 'w', encoding='utf-8').write(base + out)
        print(f'書き足しました：{a.draft}（引用 {n} 件・要聞き返し {low} 件）')
    else:
        sys.stdout.write(out)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""draftcheck.py — ドラフトの字数・引用率・冗長重複を機械検査する

使い方:
    python3 draftcheck.py <ドラフト.md> [--target 4000] [--ref 見本.txt [--ref 見本2.txt]]

出力:
    1. 本文字数（全体・章別）と目標との差
    2. 引用本数・引用字数・引用率（全体・章別）
    3. 近接重複語（同じ語が近い範囲で繰り返されている箇所）
    4. 同義反復の疑い（隣接する文どうしが似すぎている箇所）
    5. 引用と直前の地の文の内容重複の疑い
    6. 確認リスト（相対日付・敬体/常体の混在・ダッシュ・締めの決め台詞）
       ※ 見つけて行番号を出すだけ。文は書き換えない。直すかどうかは人が決める
    7. --ref 見本 を付けたとき：見本と骨組みが同じ文（固有名詞・単語を差し替えただけの文）

注意:
    - 見出し行（#で始まる）と、付録セクション以降は本文字数に含めない
    - 付録＝「引用箇所とタイムコード対応表」「懸念事項リスト」「reviewer チェック」等
    - 「ここから原稿外」の行より下も本文に含めない
    - あくまで検出補助。最終判断は人間（またはreviewer）が行う
"""

import re
import sys

APPENDIX_PAT = r'^(.*ここから原稿外|#+\s*[\[［]?(引用箇所|懸念事項|reviewer|削除候補|タイムコード|引用の原文リスト|削除した素材))'

# 6. 確認リスト（v1 から納品稿までの間に、人が毎回直していたもの）
RELATIVE_DATE = r'今年度?|昨年度?|去年|来年度?|今期|前期|来期|今春|今夏|今秋|今冬|先月|今月|来月|先週|今週|来週|昨日|明日|先日|(?:約|およそ)?[\d０-９一二三四五六七八九十数]+年前'
CLOSING = [  # 締めの決め台詞。推敲で消した句を見つけたら足す
    'にほかならない', 'に他ならない', 'に収斂', 'を教えてくれる', 'を物語って', 'を物語る',
    'これからも続', '挑戦は続', '旅は続', '歩みは続', '始まったばかり', '幕を開け',
    'と言えるだろう', 'と言えるでしょう', 'といえるだろう', 'といえるでしょう',
    '鍵を握', '試金石', '羅針盤', '道しるべ',
]
DASH = r'——|――|―|─|—'
KEIGO_END = re.compile(r'(です|ます|でした|ました|ません|でしょう|ましょう)[。！？]?$')
JOUTAI_END = re.compile(r'(だ|である|であった|だった|た|ない|いる|ある|する|なる|れる|られる|う)[。！？]?$')


def load_body(path):
    """本文だけを取り出す（付録以降と見出し行を除外）"""
    raw = open(path, encoding='utf-8').read()
    lines = raw.split('\n')
    body_lines = []
    for line in lines:
        if re.match(APPENDIX_PAT, line):
            break
        body_lines.append(line)
    return '\n'.join(body_lines)


def norm(text):
    return re.sub(r'\s', '', text)


def split_sections(body):
    """[(見出し, 本文), ...] に分割。冒頭のリードは見出し '（リード）' とする"""
    parts = re.split(r'^##\s+(.+)$', body, flags=re.M)
    out = [('（リード）', parts[0])]
    for i in range(1, len(parts), 2):
        out.append((parts[i].strip(), parts[i + 1]))
    return out


def strip_headings(text):
    return '\n'.join(l for l in text.split('\n') if not l.startswith('#'))


def quotes_of(text):
    return re.findall(r'「[^」]*」', text)


def report_length(sections, target):
    print('=' * 60)
    print('1. 字数と引用率')
    print('=' * 60)
    total_b = total_q = total_n = 0
    for title, text in sections:
        t = strip_headings(text)
        b = norm(t)
        qs = quotes_of(t)
        qc = sum(len(norm(q)) for q in qs)
        total_b += len(b)
        total_q += qc
        total_n += len(qs)
        ratio = qc / len(b) * 100 if b else 0
        print(f'  {title[:34]:36s} {len(b):5d}字  引用{len(qs):2d}本 {ratio:5.1f}%')
    ratio = total_q / total_b * 100 if total_b else 0
    print('-' * 60)
    print(f'  合計 {total_b}字 / 引用{total_n}本 {total_q}字 = {ratio:.1f}%')
    if target:
        diff = total_b - target
        sign = '+' if diff >= 0 else ''
        pct = diff / target * 100
        print(f'  目標 {target}字 に対して {sign}{diff}字（{sign}{pct:.1f}%）')
    if ratio > 30:
        print(f'  ⚠ 引用率が30%を超えています（目標15〜30%）')
    print()


def bigrams(s):
    s = norm(s)
    return {s[i:i + 2] for i in range(len(s) - 1)}


def jaccard(a, b):
    A, B = bigrams(a), bigrams(b)
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)


def build_stopwords(body, top_n=12):
    """記事全体の頻出語＝そのテーマの中心語なので、重複検査から除外する。
    「ドローン」「機体」「点検」のような避けようのない語を自動で外すのが狙い。"""
    text = strip_headings(body)
    word_pat = re.compile(r'[一-龥]{2,}|[ァ-ヶー]{3,}')
    counts = {}
    for w in word_pat.findall(text):
        counts[w] = counts.get(w, 0) + 1
    ranked = sorted(counts.items(), key=lambda x: -x[1])
    return {w for w, c in ranked[:top_n]}


def report_repeated_words(body):
    """近接重複語：中心語を除いた語が、近い範囲で繰り返されている箇所"""
    print('=' * 60)
    print('3. 近接重複語（中心語を除く。同じ語が近い範囲で繰り返されている）')
    print('=' * 60)
    stop = build_stopwords(body)
    print(f'  ※ 除外した中心語: {"、".join(sorted(stop))}')
    text = strip_headings(body)
    paras = [p for p in text.split('\n') if norm(p)]
    word_pat = re.compile(r'[一-龥]{2,}|[ァ-ヶー]{3,}')
    hits = []
    for i, p in enumerate(paras):
        window = ' '.join(paras[max(0, i - 1):i + 2])
        counts = {}
        for w in word_pat.findall(p):
            if w in stop:
                continue
            counts[w] = counts.get(w, 0) + 1
        for w, c in counts.items():
            wide = window.count(w)
            if c >= 2 or wide >= 3:
                hits.append((i + 1, w, c, wide))
    if not hits:
        print('  検出なし')
    for idx, w, c, wide in sorted(hits, key=lambda x: (-x[3], -x[2]))[:15]:
        print(f'  段落{idx:3d}  「{w}」 段落内{c}回 / 前後3段落で{wide}回')
    print()


def report_similar_sentences(body, threshold=0.32):
    """同義反復：隣接する文どうしが似すぎている"""
    print('=' * 60)
    print(f'4. 同義反復の疑い（隣接文の類似度 >= {threshold}）')
    print('=' * 60)
    text = strip_headings(body)
    sents = [s for s in re.split(r'(?<=。)', text.replace('\n', '')) if norm(s)]
    found = False
    for a, b in zip(sents, sents[1:]):
        if len(norm(a)) < 12 or len(norm(b)) < 12:
            continue
        j = jaccard(a, b)
        if j >= threshold:
            found = True
            print(f'  類似度 {j:.2f}')
            print(f'    A: {a.strip()[:60]}')
            print(f'    B: {b.strip()[:60]}')
    if not found:
        print('  検出なし')
    print()


def report_quote_overlap(body, threshold=0.25):
    """引用と直前の地の文が同じことを言っていないか"""
    print('=' * 60)
    print(f'5. 引用と直前の地の文の重複（類似度 >= {threshold}）')
    print('=' * 60)
    text = strip_headings(body)
    paras = [p for p in text.split('\n') if norm(p)]
    found = False
    for i, p in enumerate(paras):
        qs = quotes_of(p)
        if not qs:
            continue
        before = paras[i - 1] if i else ''
        # 同じ段落内の引用より前の地の文も見る
        lead_in = p.split('「')[0]
        for src, label in ((before, '直前の段落'), (lead_in, '同じ段落の導入部')):
            if len(norm(src)) < 15:
                continue
            for q in qs:
                if len(norm(q)) < 15:
                    continue
                j = jaccard(src, q)
                if j >= threshold:
                    found = True
                    print(f'  類似度 {j:.2f}（{label}）')
                    print(f'    地の文: {src.strip()[:60]}')
                    print(f'    引用  : {q[:60]}')
    if not found:
        print('  検出なし')
    print()


def outside_quotes(line):
    return re.sub(r'「[^「」]*(?:「[^「」]*」[^「」]*)*」', '', line)


def report_checklist(body):
    """見つけて行番号を出すだけ。誤検出（話者の言葉の「今年」、意図したダッシュ）もそのまま出る"""
    print('=' * 60)
    print('6. 確認リスト（直さない。目印として見る。直すかは人が決める）')
    print('=' * 60)
    lines = body.split('\n')
    text_lines = [(i + 1, l) for i, l in enumerate(lines) if norm(l) and not l.startswith('#')]

    print('  [相対日付] 起点（いまを示す年＝今年か昨年）より前に出ている相対日付。起点のあとの「今年」「30年前」は出さない')
    n = 0
    # 起点＝いまを示す年（今年か昨年）が最初に出た（行, 位置）。「1921年の創業」のような昔の年は起点にならない
    import datetime
    now = datetime.date.today().year
    anchor = (10 ** 9, 0)
    for ln, l in text_lines:
        m = next((m for m in re.finditer(r'(20\d{2})年', l) if int(m.group(1)) >= now - 1), None)
        if m:
            anchor = (ln, m.start())
            break
    for ln, l in text_lines:
        if ln > anchor[0]:
            break
        spans = [q.span() for q in re.finditer(r'「[^「」]*(?:「[^「」]*」[^「」]*)*」', l)]
        for m in re.finditer(RELATIVE_DATE, l):
            if ln == anchor[0] and m.start() > anchor[1]:
                continue
            inq = '（引用内）' if any(a <= m.start() < b for a, b in spans) else ''
            print(f'    {ln:4d}行  「{m.group()}」{inq}  …{l[max(0, m.start() - 15):m.end() + 15]}…')
            n += 1
    if not n:
        print('    なし')

    print('  [敬体/常体の混在] 地の文の文末（かぎ括弧の外・体言止めは数えない）')
    kei, jou = [], []
    for ln, l in text_lines:
        for sent in re.split(r'(?<=[。！？])', outside_quotes(l)):
            sent = sent.strip()
            if len(sent) < 6 or not re.search(r'[。！？]$', sent) or sent.startswith(('【', '-', '*', '|')):
                continue  # 句点のない行＝タイトル・見出し・表、【】注記・箇条書きは数えない
            if KEIGO_END.search(sent):
                kei.append((ln, sent))
            elif JOUTAI_END.search(sent):
                jou.append((ln, sent))
    few, label = (kei, '敬体') if len(kei) < len(jou) else (jou, '常体')
    if few and len(few) > (len(kei) + len(jou)) * 0.1:
        # 少ないほうが1割を超える＝Q&A（地の文は常体・回答は敬体）など形式どおりの使い分けとみる
        print(f'    敬体{len(kei)}文・常体{len(jou)}文＝形式による使い分けとみて一覧は出さない（混ざっていれば読んで確認）')
    elif few:
        print(f'    敬体{len(kei)}文・常体{len(jou)}文。少ないほう（{label}）を出す')
        for ln, sent in few[:12]:
            print(f'    {ln:4d}行  …{sent[-30:]}')
        if len(few) > 12:
            print(f'    ほか{len(few) - 12}文')
    else:
        print(f'    混在なし（敬体{len(kei)}文・常体{len(jou)}文）')

    print('  [ダッシュ] 媒体の表記で使ってよいか（行頭の「——」＝Q&Aの質問の印は数えない）')
    n = 0
    for ln, l in text_lines:
        if re.search(DASH, re.sub(r'^[\s　]*(' + DASH + r')+', '', l)):
            print(f'    {ln:4d}行  …{l[:40]}…')
            n += 1
    if not n:
        print('    なし')

    print('  [締めの決め台詞] 話者の発言か事実で閉じられないか（★＝章・記事の最終段落）')
    last = set()
    prev = None
    for i, l in enumerate(lines):
        if l.startswith('#'):
            if prev is not None:
                last.add(prev)
            prev = None
        elif norm(l):
            prev = i + 1
    if prev is not None:
        last.add(prev)
    n = 0
    for ln, l in text_lines:
        for w in CLOSING:
            if w in outside_quotes(l):
                star = '★' if ln in last else '　'
                print(f'    {star}{ln:4d}行  「{w}」  …{l[-40:]}')
                n += 1
    nai = [ln for ln, l in text_lines for _ in range(outside_quotes(l).count('ではなく'))]
    if len(nai) >= 3:
        print(f'    「ではなく」が地の文に{len(nai)}回（目安は1記事2回まで）：{"・".join(map(str, nai))}行')
        n += 1
    if not n:
        print('    なし')
    print()


def skeleton(sent):
    """漢字・カタカナ・英数字の連なりを○に潰し、ひらがな・記号の並び＝文の骨組みだけを残す"""
    return re.sub(r'[一-龥々ァ-ヶーA-Za-z0-9０-９Ａ-Ｚａ-ｚ.,％%・]+', '○', norm(sent))


def report_ref(body, refs):
    """見本の文と骨組みが同じ文＝既視感の候補（writer.md A-1-1）。媒体の固定文言は誤検出として流す"""
    import difflib
    print('=' * 60)
    print('7. 見本と骨組みが同じ文（単語を差し替えただけの文。散らす候補）')
    print('=' * 60)
    ref_sents = []
    for r in refs:
        t = open(r, encoding='utf-8', errors='replace').read()
        ref_sents += [x for x in re.split(r'(?<=[。！？])|\n', t) if len(norm(x)) >= 20]
    ref_sk = [(skeleton(x), x) for x in ref_sents]
    n = 0
    for ln, l in enumerate(body.split('\n'), 1):
        if not norm(l):
            continue
        for sent in re.split(r'(?<=[。！？])', l):
            if len(norm(sent)) < 20:
                continue
            sk = skeleton(sent)
            if len(sk) < 12:
                continue
            best = max(((difflib.SequenceMatcher(None, sk, rk, autojunk=False).ratio(), rx) for rk, rx in ref_sk
                        if abs(len(rk) - len(sk)) <= len(sk) * 0.3), default=(0, ''))
            if best[0] >= 0.8:
                print(f'  {ln:4d}行  {best[0]:.2f}')
                print(f'    本文: {sent.strip()[:60]}')
                print(f'    見本: {best[1].strip()[:60]}')
                n += 1
    if not n:
        print('  なし')
    print()


def main():
    if len(sys.argv) >= 2 and sys.argv[1] in ('-h', '--help'):
        print(__doc__)
        sys.exit(0)
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    path = sys.argv[1]
    target = None
    if '--target' in sys.argv:
        target = int(sys.argv[sys.argv.index('--target') + 1])

    body = load_body(path)
    sections = split_sections(body)

    report_length(sections, target)
    print('=' * 60)
    print('2. 章別の偏り')
    print('=' * 60)
    lens = [(t, len(norm(strip_headings(x)))) for t, x in sections[1:]]
    if lens:
        avg = sum(n for _, n in lens) / len(lens)
        for t, n in lens:
            flag = '  ← 突出（圧縮の第一候補）' if n > avg * 1.25 else ''
            print(f'  {t[:34]:36s} {n:5d}字（平均比 {n / avg:.2f}）{flag}')
    print()

    report_repeated_words(body)
    report_checklist(body)
    refs = [sys.argv[i + 1] for i, x in enumerate(sys.argv) if x == '--ref' and i + 1 < len(sys.argv)]
    if refs:
        report_ref(body, refs)

    print('=' * 60)
    print('4. 機械では拾えないので、必ず読んで確認すること')
    print('=' * 60)
    print("""  以下は文字の重なりでは検出できない（実測で類似度0.09〜0.14しか出ず、
  無関係な文と区別がつかないため機械判定は断念した）。reviewer が通読して判断する。

  [ ] 同義反復：言い方を変えて同じことを2回言っていないか
      例「点検データとしては使いにくい」と「点検としては失敗となる」が並記
  [ ] 引用と地の文の重複：引用の直前に地の文で内容を先取りしていないか
      ※これは字数と引用率を同時に押し上げる最頻出パターン
  [ ] 同じ論点の引用が近接して複数ないか（1本に統合できないか）
  [ ] 説明の3連：地の文→引用→地の文で同じ概念を繰り返していないか
      例 ホバリングの説明が3段落連続""")
    print()
    print('※ 検出はあくまで候補。削除・統合の判断は文脈を読んで行うこと。')


if __name__ == '__main__':
    main()

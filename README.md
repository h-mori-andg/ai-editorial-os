# AI Editorial OS ／ AI編集部OS

**誰もが、じぶん編集部を持てる。**

> *"Your own editorial team — in Claude."*

---

## For English speakers

**AI Editorial OS** is a role-based prompt system for Claude, built by a Japanese journalist with 30+ years of experience and 500+ articles/year.

Each role (researcher, writer, reviewer, etc.) acts as a specialized Japanese editorial agent. Together they form a complete editorial team inside Claude Code — or Claude.ai.

**Two versions included:**
- `classic/CLAUDE.md` — paste into Claude.ai and start immediately, no setup needed
- `roles/` + `CLAUDE.md` — full multi-agent pipeline for Claude Code. Run `/tataki` to start the article workflow (style-spec → v1 → review → v2 → review2). `.claude/agents/` links to `roles/`, so writer / reviewer can be called by name.

> ⚠️ α release. writer / reviewer / transcriber are production-tested. Issues & PRs welcome.

---

## これは何か

取材・文字起こし・執筆・校正・公開の全工程を、**役割別AIエージェントが分担する編集環境**です。

テック・ビジネス系の編集記者として30年・年間500本以上（2025年）の記事制作から蒸留したルールを、誰でも使えるかたちで公開します。「編集部」のワークフローをClaude Code のサブエージェント機能によって記者ひとり、または小さなチームで回すことを目指します。

---

## こんな人に

| あなたは | 使い方 |
|---------|--------|
| 企業オウンドメディア担当者 | プリセットを媒体に合わせてカスタマイズ。品質を安定させながら量産できる |
| 編集者・ライター支援者 | クライアントに渡す「AIへの指示書」として。伴走の入口になる |
| 現場で書き続けるライター | ひとりで researcher → writer → reviewer を回して、プロ品質の初稿を出す |
| noteや文学フリマで表現したい人 | Classic版を Claude.ai に貼るだけで、自分の声を引き出す編集部ができる |

---

## Classic版 と Pipeline版

**Classic版** は `classic/CLAUDE.md` を Claude.ai・ChatGPT・Gemini などのチャットインターフェースに貼り付けて使うプロンプト集です。インストール不要で、今すぐ始められます。**Pipeline版** は Claude Code 上でロール別エージェントを動かすフル構成です。

| | Classic版 | Pipeline版 |
|--|----------|-----------|
| ファイル | `classic/CLAUDE.md` | `CLAUDE.md` + `roles/` |
| 使う場所 | Claude.ai（チャット） | Claude Code |
| 向いている人 | まず試したい・コードは不要 | 自動化・大量処理したい |
| セットアップ | コピペするだけ | クローンして起動 |

**迷ったら Classic版から始めてください。**

---

## ワークフロー（Pipeline版）

```
researcher（取材前の背景調査）
  ↓
planner（取材設計・質問票）
  ↓
[取材実施]
  ↓
transcriber（文字起こし・クレンジング）
  ↓
writer（本文執筆 → v1）
  ↓
reviewer（発言照合・🔴/🟡A/🟡B/🟢で分類）
  ↓
writer（修正 → v2・v1は残置）
  ↓
reviewer2（再チェック・既定で回す。v2 には書き込まず {base}-review2.md に出す）
  ↓ ★ここでユーザーに1回だけ報告 → ユーザーが v2 を直接仕上げ
editor（最終調整・納品前確認）
```

この流れは `/tataki` コマンド（`.claude/commands/tataki.md`）で起動する。

別ライン：`interviewer`（自己インタビュー・暗黙知の顕在化）
エッセイ：`interviewer`（不格好を掘る）→ `essayist`（地声で一稿→AIは構成のみ）→ `prompts/essay-review-personas.md`（2ペルソナ・クロスAIレビュー）→ `publisher`
小説：`writer`（章ごとに執筆）→ `prompts/fiction-review-personas.md`（4ペルソナ＋ジャンル軸・クロスAIレビュー）→ `publisher`
事例記事：`prompts/case-briefing-sheet.md`（提供側がライターに渡すブリーフィングシート）→ `writer`（6要素→草稿）→ `prompts/case-study-review-personas.md`（3層＋編集者の4ペルソナ・クロスAIレビュー）→ `publisher`
日次管理：`scheduler`（朝）→ 作業 → `recap`（夜）

---

## フォルダ構成

```
ai-editorial-os/
├── CLAUDE.md              ← オーケストレーター（Claude Codeが自動読み込み）
├── .claude/
│   ├── commands/tataki.md ← 記事制作の段取り（/tataki で起動）
│   └── agents/            ← roles/ へのリンク（writer・reviewer などを名前で呼べる）
├── classic/
│   └── CLAUDE.md          ← Classic版（Claude.ai用・コピペして使う）
├── docs/not-included.md  ← 社内では使っているが公開版に入れていない道具の一覧
├── roles/                 ← ロール別ルール定義
│   ├── researcher.md
│   ├── planner.md         ← 取材設計・質問票
│   ├── interviewer.md     ← 自己インタビュー（暗黙知顕在化）
│   ├── transcriber.md
│   ├── writer.md
│   ├── essayist.md        ← 悩み共有エッセイ執筆（自分メディア）
│   ├── reviewer.md
│   ├── editor.md          ← 最終調整＋オーケストレーション
│   ├── scheduler.md
│   ├── recap.md
│   ├── publisher.md       ← 次フェーズ
│   ├── performance.md     ← 次フェーズ
│   └── designer.md        ← 次フェーズ
├── prompts/               ← 各AIチャットに読み込ませるプロンプトキット
│   ├── case-briefing-sheet.md        ← 事例制作のブリーフィングシート（依頼前に提供側が埋める）
│   ├── case-study-review-personas.md ← 事例記事のクロスレビュー4ペルソナ（3層＋編集者）
│   ├── essay-review-personas.md    ← エッセイのクロスレビュー2ペルソナ
│   └── fiction-review-personas.md  ← 小説のクロスレビュー4ペルソナ＋ジャンル軸
├── presets/               ← 媒体別プリセット
│   ├── narrative-a/       ← ナラティブ・記者常体/引用敬体
│   ├── narrative-b/       ← ナラティブ・記者敬体/引用敬体
│   ├── qa/                ← Q&A対話形式
│   └── _template/         ← 自分の媒体を追加するテンプレート
└── scripts/
    ├── transcribe.py      ← 文字起こしスクリプト（AmiVoice + AWS Transcribe、末尾に🔎要確認リスト）
    ├── draftcheck.py      ← ドラフトの字数・引用率・冗長重複の機械検査
    ├── quote_attrib_check.py ← カギ括弧の発言の帰属・未解決【要確認】の検査
    ├── quote_source_list.py ← v2 のかぎ括弧ごとに文字起こしの原文・話者・時刻を並べる（引用の原文リスト）
    ├── source_viewer.py   ← 事実確認用の HTML（ソース一覧・方針・原稿を段落ごとに出典とつなぐ）
    └── docx_props.py      ← docx の作成者・コメント・日付を整える（macOS では利用者のフルネームを作成者に入れる）
```

---

## セットアップ

### Classic版（Claude.ai）

1. `classic/CLAUDE.md` を開く
2. 全文をコピー
3. Claude.ai のチャットに貼り付けて送信
4. 続けて4つの材料を渡す：①資料（会社・製品の資料、質問票）②構成案（媒体の決まり・字数・見出しの数。なければ「おまかせ」）③見本（その媒体の過去記事。なければ省いてよい。形だけ見せたいときは `presets/narrative-a/samples/sample.txt` などを渡す）④文字起こし
5. 型と文体を一言添える。例：「ナラティブ・記者は常体／引用は敬体で」「Q&A・すべて敬体で」（型はナラティブ・Q&A・講演レポート・パネルの4つ）
6. AI が足りない設定だけを聞き、構成案を出す → OK を出すと本文を一度に書く（1万字くらいまで）→ 直す所を🔴・🟡A・🟡B・🟢に分けて出す

ChatGPT や Gemini などほかのチャットでも使える。

#### 確かめたモデルと設定（2026年12月）

同じ材料（約65分のインタビューの文字起こし・本人の書面・構成案）で、本文4,000〜5,000字のナラティブ記事を書かせて比べた。

| チャット | 設定 | 結果 |
|--|--|--|
| Claude.ai | Opus 5.5・エフォート「中」 | ◎ かぎ括弧の中がいちばん正確。読み直しで、自分が足した語を🔴として拾えた |
| ChatGPT | 思考量「高」 | ○ 引用はほぼ発言どおり。ただし直しの段で Web を調べ、材料にない事実（日付など）を足すことがある |
| Gemini | 「詳細な分析」・思考レベル「標準」 | ○ 引用はおおむね発言どおり。締めの言い換えが大きい・様子の描写（「照れながら」など）を足すことがある |
| Gemini | 「日々の暮らしをサポート」・思考レベル「低」 | × かぎ括弧の中に、言っていない言葉が入った。材料にない事実（地名・人物の影響など）も足した。読み直しでは🔴0件 |

- **推奨は Claude.ai。** ほかのチャットでは、いちばん上か、それに近い設定（Gemini なら「詳細な分析」）で使う
- **軽いモデル・軽いモードでは使わない。** かぎ括弧の中に言っていない言葉が入りやすく、読み直しでも見つからない
- **どのチャットでも、かぎ括弧の中は自分で文字起こしと照らし合わせる。** 読み直しの「🔴なし」をそのまま信じない
- 直しを頼むときは「材料にない事実を足さない（Web で調べて書き足さない）」と添えると、外の情報が混ざりにくい

### Pipeline版（Claude Code）

**1. リポジトリをクローン**

```bash
git clone https://github.com/h-mori-andg/ai-editorial-os.git
cd ai-editorial-os
```

**2. Claude Code を起動**

このフォルダ内で Claude Code を起動すれば `CLAUDE.md` が自動読み込みされる。

`.claude/agents/` の各ファイルは `roles/` へのシンボリックリンク。Windows などでリンクが使えない場合は、`roles/*.md` を `.claude/agents/` にコピーして使う（ルールの正本は `roles/`）。

```bash
claude
```

**3. 環境変数を設定（文字起こしを使う場合）**

```bash
export AMIVOICE_API_KEY="your_amivoice_api_key"
export TRANSCRIBE_S3_BUCKET="your-s3-bucket-name"
export AWS_REGION="ap-northeast-1"
```

> ⚠️ **データは外部に送られます。** `transcribe.py` は外部の音声認識APIを使うため、音声を AmiVoice と AWS（S3・Transcribe）に送ります。整える工程（クレンジング）では、文字起こしと参照資料を AWS（Amazon Bedrock 経由の Claude）に送ります。取材先との契約で外部への持ち出しに条件がある素材は、使う前に確かめてください。

AmiVoice API キー取得：https://acp.amivoice.com/  
AWS S3 バケットは事前に作成しておく（AWS Transcribe の一時保存用）。  
音声と出力JSONは処理のあと（エラー時も）自動で削除しますが、強制終了や電源断のときは残ることがあります。バケットは**パブリックアクセスをブロック**し、**ライフサイクルルールで1日後に自動削除**する設定をおすすめします。  
参照資料（PDF・xlsx など）は解析ライブラリで読み込みます。**出所の分からないファイルは渡さない**でください。

**4. Python依存パッケージのインストール（文字起こしを使う場合）**

```bash
pip install -r requirements.txt
```

---

## 使い方

```
# 記事制作を通しで（いちばんよく使う）
/tataki

# リサーチ
「〇〇株式会社の取材前リサーチをして」

# 文字起こし
「audio.m4a を文字起こしして。資料は prep.md と company.pdf」

# 執筆
「文字起こしをもとにナラティブ形式で記事を書いて。プリセットは narrative-a」

# レビュー
「草稿を発言照合してレビューして」

# 最終確認
「editor で最終チェックして」
```

---

## 媒体プリセットの追加

`presets/_template/` をコピーして媒体名のフォルダを作り、`CLAUDE.md` に設定を記入する。

```bash
cp -r presets/_template presets/your-media-name
# presets/your-media-name/CLAUDE.md を編集
```

---

## 動作環境

- [Claude Code](https://docs.anthropic.com/ja/docs/claude-code/overview)（Anthropic）
- Python 3.10 以上（scripts/ を使う場合。3.9 では boto3 が脆弱な urllib3 1.26 に固定されるため）
- AmiVoice API アカウント（日本語文字起こしを使う場合）
- AWS アカウント・S3バケット（英語文字起こしを使う場合）
- ブラウザ操作の道具（任意。researcher は WebSearch／WebFetch で調べ、取れないページだけブラウザで読む）

---

## α版について

> writer / reviewer / transcriber / planner / editor による記事制作ループは実運用済み（v1→v2 ドラフト分離・🔴/🟡A/🟡B/🟢 の4段階分類運用）。scheduler / recap による日次管理も動作確認済み。interviewer は連載・エッセイ・KB執筆向けの自己インタビュー担当として新規追加。essayist は個人エッセイ（悩み共有型）の執筆担当として新規追加（クロスレビュー用の `prompts/essay-review-personas.md` を同梱）。researcher は WebSearch／WebFetch で動く（取れないページだけブラウザ操作の道具があれば使う）。
>
> 2026年12月版：CLAUDE.md を短くし、記事制作の段取りを `/tataki`（`.claude/commands/tataki.md`）に移した。reviewer2 を既定に。`.claude/agents/` に roles へのリンクを置いた。社内で使っていて公開版に入れていない道具は `docs/not-included.md` に一覧がある。
>
> Issues・PRs 歓迎です。大きなカスタマイズはフォークを推奨します。

---

## 免責事項 / Disclaimer

本プロジェクトは現状有姿（as-is）で提供されます。使用によって生じたいかなる損害・トラブル・成果物の品質についても、作者および株式会社アンジーは責任を負いません。AI の出力は必ず人間が確認・判断してください。

This project is provided "as is" without warranty of any kind. The author and ANDG Co., Ltd. are not responsible for any damages, issues, or output quality arising from the use of this software. Always review and verify AI-generated content before use.

---

## ライセンス

MIT License

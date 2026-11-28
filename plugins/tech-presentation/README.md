# tech-presentation

公開の勉強会・LT(connpass のイベントなど)向けの技術発表を支援するプラグイン。本人の過去資料の傾向に合わせて、いつ・どこで話すか、持ち時間、主題、大まかな構成、各ページの強調点、保存先を事前に聞き取り、内容をまとめたブリーフをエージェントに渡して資料を作る(Google Drive なら Google スライド、ローカルなら pptx)。発表原稿と時間配分、既存資料のレビューも扱う。

提供するもの:
- スキル: `tech-presentation-interview`([SKILL.md](skills/tech-presentation-interview/SKILL.md)): 事前の聞き取りとエージェントへの引き渡し
- スキル: `tech-presentation`([SKILL.md](skills/tech-presentation/SKILL.md)): 作成手順、原稿と時間配分、レビュー
- エージェント: `deck-builder`([deck-builder.md](agents/deck-builder.md)): ブリーフから資料を作る。Claude Codeでは名前付きエージェント、Codexでは同じ指示書を読むサブエージェントとして実行する
- スクリプト: [`deck.py`](skills/tech-presentation/scripts/deck.py)(`build`: JSON から pptx を作る / `inspect`: pptx の本文・原稿・推定時間を出す)

## 使う側に求めること

| 要件 | 内容 |
|---|---|
| Python 3 と `python-pptx` | `deck.py` に必要。`uv` があれば `uv run --with python-pptx` で実行する。無ければ仮想環境に `pip install python-pptx`(どちらも初回はパッケージの取得に通信が要る) |
| エージェントの実行 | Claude Codeでは`deck-builder`を起動する。Codexでは`tech-presentation-interview`スキルが、`deck-builder.md`を読む作成専任のサブエージェントへ引き渡す。サブエージェントを使えない環境では、同じ会話で作成する |
| 傾向プロファイル | 作業ディレクトリの `.tech-presentation/profile.md`。無ければ、元のファイルの場所を最初に聞いてコピーする。元のファイルも無ければ、過去資料のフォルダを聞いて作る |
| 作業ディレクトリへの書き込み | プロファイルのコピーとブリーフ(`.tech-presentation/briefs/`)を置く。個人情報を含むので、`.tech-presentation/.gitignore`(`*`)を作ってコミットを防ぐ |
| LibreOffice(任意) | `soffice` があれば、見た目の確認に使う。無ければ見た目は未確認として報告する |
| Google Drive と Google Slides の接続ツール(任意) | Drive のフォルダに Google スライドを直接作る場合に必要。ベース資料のコピーと、コピーの編集を行う(原本は編集しない)。無ければ pptx を作る。権限設定によっては、書き込みのたびに確認が出る |

依存するプラグインと環境変数はない。

## ローカルで試す

### Claude Code

インストールせずに試すには、このリポジトリのルートで次を実行する。起動したClaude Codeで、このプラグインのスキルとエージェントが使える。

```bash
claude --plugin-dir ./plugins/tech-presentation
```

登録済みのマーケットプレイスからインストールする場合は、Claude Code内で次を実行する。

```text
/plugin install tech-presentation --marketplace taqucinco-com/plugin-marketplace
```

### Codex

Codex CLIでこのリポジトリにあるプラグインを試すには、このリポジトリのルートでマーケットプレイスを追加し、プラグインをインストールする。

```bash
codex plugin marketplace add .
codex plugin add tech-presentation@plugin-marketplace
```

インストール後は新しいCodexセッションを開始する。たとえば資料を作る場合は、作業対象のディレクトリで次のように明示的にスキルを呼べる。

```bash
codex '$tech-presentation-interview CIを速くした話を5分のLT資料にしたい'
```

既存資料のレビューや時間調整では、次のように呼ぶ。

```bash
codex '$tech-presentation このpptxが15分に収まるかレビューして'
```

スキル名を書かなくても依頼内容がdescriptionに合えば自動で選ばれるが、動作確認では明示的に呼ぶ。聞き取りが終わると、スキルが`deck-builder.md`を読むCodexのサブエージェントへ作成を引き渡す。Codexプラグイン自体は`agents/`をカスタムエージェントとして登録しないため、`deck-builder`を直接指定するコマンドはない。

GitHub上のマーケットプレイスを使う場合は、ローカルパスの代わりにリポジトリを追加する。PRをマージした後は`--ref main`を省略できる。

```bash
codex plugin marketplace add taqucinco-com/plugin-marketplace --ref main
codex plugin add tech-presentation@plugin-marketplace
```

プラグインの閲覧・インストールはCodex CLIまたはChatGPTデスクトップアプリで行う。Codex IDE拡張ではプラグインを利用できない。

## 使い方

次のような依頼で動く。

- 「connpass のイベントで LT する資料を作りたい」
- 「CI を速くした話を 5 分の LT 資料にして」
- 「勉強会で話す内容の構成を考えて」
- 「この pptx、15 分に収まる? レビューして」

## 注意

- connpass のイベントページは自動で取得しない(connpass はスクレイピングを禁止している)。日時や会場は、ページの本文を貼り付けて伝える。
- 推定時間は日本語 1 分 300 文字の概算。本番前に声に出して計る。
- 会社指定の pptx テンプレートには、`deck.py` は対応していない。

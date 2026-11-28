# tech-presentation

社内勉強会・LT 向けの技術発表を支援するプラグイン。本人の過去資料の傾向に合わせて、まず主題を聞いて本編の構成を主題に合わせて整理し、各ページの強調点と保存場所を聞いてから、保存場所が決まったら自動で資料を作る(Google Drive なら Google スライド、ローカルなら pptx)。発表原稿と時間配分、既存資料のレビューも扱う。

提供するもの:
- スキル: `tech-presentation`([SKILL.md](skills/tech-presentation/SKILL.md))
- スクリプト: [`deck.py`](skills/tech-presentation/scripts/deck.py)(`build`: JSON から pptx を作る / `inspect`: pptx の本文・原稿・推定時間を出す)

## 使う側に求めること

| 要件 | 内容 |
|---|---|
| Python 3 と `python-pptx` | `deck.py` に必要。`uv` があれば `uv run --with python-pptx` で実行する。無ければ仮想環境に `pip install python-pptx`(どちらも初回はパッケージの取得に通信が要る) |
| 傾向プロファイル | `~/.config/tech-presentation/profile.md`(リポジトリ外)。無ければ、過去資料のフォルダを聞いてスキルが作る。個人情報を含むのでコミットしない |
| LibreOffice(任意) | `soffice` があれば、見た目の確認に使う。無ければ見た目は未確認として報告する |
| Google Drive と Google Slides の接続ツール(任意) | Drive のフォルダに Google スライドを直接作る場合に必要。ベース資料のコピーと、コピーの編集を行う(原本は編集しない)。無ければ pptx を作る。権限設定によっては、書き込みのたびに確認が出る |

依存するプラグインと環境変数はない。

## 使い方

次のような依頼で動く。

- 「CI を速くした話を 5 分の LT 資料にして」
- 「勉強会で話す内容の構成を考えて」
- 「この pptx、15 分に収まる? レビューして」

## 注意

- 推定時間は日本語 1 分 300 文字の概算。本番前に声に出して計る。
- 会社指定の pptx テンプレートには、`deck.py` は対応していない。

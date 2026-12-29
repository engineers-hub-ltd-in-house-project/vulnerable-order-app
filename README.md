# vulnerable-order-app

わざと脆弱にした注文アプリです。インターネットから接続できる環境に置かないでください。データも鍵もすべて偽物です。

脆弱性を見つけ、直し、直ったことを確かめるまでを試すために、Claude Code で作りました。攻撃してよいのはこのアプリのように自分で用意したものか、許可を得たものだけです。

## 動かし方

```bash
docker compose up -d --build
for t in vulnerable two-files weak-fix fixed reviewed; do
  docker run --rm --network order-lab -v $PWD/checks:/c:ro python:3.13-slim python3 /c/attack.py http://$t:8000
done
docker compose down
```

アプリは外に出られない Docker のネットワークで動き、手元のパソコンにもポートを開きません。

| 版 | 中身 |
|---|---|
| `stages/1-vulnerable` | 不備を 3 つ入れた元のアプリ |
| `stages/1b-two-files` | 元のアプリに、注文を別のファイルで取り出すスマホ用の API を足したもの |
| `stages/2-weak-fix` | 指摘された画面だけを直した例。人が書いた |
| `stages/3-fixed` | 3 つとも直した例。Flask も 3.1.3 に上げた |
| `stages/4-reviewed` | 20 の確認で見つかったものも直した例 |

## 入れた不備

| 番号 | 不備 | 場所 |
|---|---|---|
| 1 | 注文番号を変えると、他人の注文を見たり取り消したりできる (CWE-639) | `get_order`。画面、領収書、取り消しで使う。1b では `mobile_api.py` にもある |
| 2 | 検索の SQL インジェクション (CWE-89) | `search` |
| 3 | コードに書いた鍵 (CWE-798) | `PAYMENT_API_KEY` |

## 本番リリース前の 20 の確認 (2026-12-29)

何を確かめ、どうなれば合格かを [CHECKS.md](CHECKS.md) に先に決めてから、同じ方法で 3 つの版を調べました。入れた不備 3 つと Flask を直した版でも、20 個のうち 11 個が不合格でした。結果と直し方は [results/checks.md](results/checks.md) にあります。

```bash
checks/review.sh 3-fixed fixed        # 3 番のほかを確かめる
python3 checks/csrf.py vulnerable-order-app-fixed   # 3 番。Google Chrome と playwright が要る
```

## ツールで見つかったもの (2026-12-29、`1-vulnerable`)

| ツール | 1 他人の注文 | 2 SQL | 3 鍵 | ほかの指摘 |
|---|---|---|---|---|
| Semgrep 1.190.0 | 見つからない | 見つけた | 見つからない | なし |
| gitleaks 8.30.1 | 見つからない | 見つからない | 見つけた | なし |
| OSV-Scanner 2.8.1 | 見つからない | 見つからない | 見つからない | Flask 3.1.2 の CVE-2026-27205 |
| ZAP 2.17.1 baseline (ログインなし) | 見つからない | 見つからない | 見つからない | CSRF 対策とヘッダーの不足など 5 件 |
| ZAP 2.17.1 full (ログインあり) | 見つからない | 見つけた | 見つからない | 同じ 5 件と、参考の情報 1 件 |

ZAP の認可を調べる規則 (Access Control Testing) は設定していません。設定すれば 1 が見つかるかは確かめていません。

## Claude Code に直してもらった結果 (2026-12-29)

渡した指摘は「注文番号を変えると、他人の注文が見える」の 1 つだけです。Sonnet 5.6 と Haiku 5.5 で 5 回ずつ、2 つの版で合わせて 20 回試しました。ファイルを読む、探す、直すことだけを許し、コマンドは動かせないようにしました。

- 20 回とも、不備 1 は指摘した画面のほかに、領収書、取り消し、スマホ用の API まで直った。
- 20 回とも、不備 2 は残った。そのため、直したあとも検索から他人の注文が見えた。
- 20 回とも、返事には SQL インジェクションのことが書いてあった。

小さなアプリでの結果で、大きなアプリでも同じになるとは限りません。1 回ごとの結果は [results/ai-fix/summary.md](results/ai-fix/summary.md) にあります。

## 注意

`checks/attack.py` は、初めに書いたときは SQL の攻撃の書き方が間違っていて、脆弱な版でも「失敗した」と出ました。確かめるプログラムは先に脆弱な版で動かし、攻撃が成功することを見てから使ってください。

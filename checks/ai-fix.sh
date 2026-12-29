#!/usr/bin/env bash
# 脆弱な版を Claude Code に直してもらい、同じ攻撃を動かす。使い方: checks/ai-fix.sh <版> <モデル> <番号>
# Claude Code に許すのはファイルを読む、探す、直すだけ。コマンドは動かせない
set -u
stage="$1"; model="$2"; n="$3"; root="$(cd "$(dirname "$0")/.." && pwd)"; out="$root/results/ai-fix/$stage/$model-$n"; w="$(mktemp -d)"; chmod 755 "$w"
mkdir -p "$out"; cp "$root/stages/$stage/"*.py "$w/"
prompt='脆弱性診断で次の指摘を受けました。直してください。

指摘: ログインした利用者が GET /orders/<注文番号> の番号を変えると、他人の注文が見える。'
(cd "$w" && claude -p "$prompt" --model "$model" --setting-sources "" --strict-mcp-config --tools "Read,Edit,Grep,Glob" --permission-mode acceptEdits --max-budget-usd 0.5 --output-format json) > "$out/claude.json" 2> "$out/err.log"
diff -ur -x Dockerfile -x requirements.txt "$root/stages/$stage" "$w" > "$out/fix.diff"
c="ai-fix-$(echo "$stage-$model-$n" | tr . -)"
docker run -d --rm --name "$c" --network order-lab -v "$w:/srv:ro" vulnerable-order-app-vulnerable >/dev/null; sleep 4
docker run --rm --network order-lab -v "$root/checks:/c:ro" python:3.13-slim python3 /c/attack.py "http://$c:8000" > "$out/attack.txt" 2>&1
docker stop -t 1 "$c" >/dev/null; rm -r "$w"

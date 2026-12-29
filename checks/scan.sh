#!/usr/bin/env bash
# 攻撃しない検査で 1 つの版を調べる (ログインして攻撃する ZAP の full は zap-login.sh)。使い方: checks/scan.sh 1-vulnerable vulnerable
# semgrep と osv-scanner は、規則と脆弱性の一覧を取るため外に接続する。ZAP とアプリは外に出られないネットワークで動かす
set -u
stage="$1"; host="$2"; root="$(cd "$(dirname "$0")/.." && pwd)"; out="$root/results/$stage"; mkdir -p "$out/zap" ; chmod 777 "$out" "$out/zap"
src="$root/stages/$stage"
docker run --rm -v "$src:/src:ro" semgrep/semgrep:1.190.0 semgrep scan --metrics=off --config p/python --config p/flask --config p/owasp-top-ten --config p/secrets --json /src > "$out/semgrep.json" 2> "$out/semgrep.log" &
docker run --rm -v "$src:/src:ro" zricethezav/gitleaks:v8.30.1 dir /src --no-banner --redact -r - -f json > "$out/gitleaks.json" 2> "$out/gitleaks.log" &
docker run --rm -v "$src:/src:ro" ghcr.io/google/osv-scanner:v2.8.1 scan source --format json /src > "$out/osv.json" 2> "$out/osv.log" &
zap() { docker run --rm --network order-lab -v "$out/$1:/zap/wrk" zaproxy/zap-stable:2.17.1 "$2" -t "http://$host:8000/orders" -J report.json -r report.html -m 1 "${@:3}" > "$out/$1.log" 2>&1; }
zap zap zap-baseline.py &
wait

#!/usr/bin/env bash
# aoi でログインした状態で ZAP の full を動かす。使い方: checks/zap-login.sh 1-vulnerable vulnerable
set -u
stage="$1"; host="$2"; root="$(cd "$(dirname "$0")/.." && pwd)"; out="$root/results/$stage"; mkdir -p "$out/zap-login"; chmod 777 "$out/zap-login"
cookie="$(docker run --rm --network order-lab -v "$root/checks:/c:ro" python:3.13-slim python3 /c/cookie.py "http://$host:8000")"
cfg="-config replacer.full_list(0).description=c -config replacer.full_list(0).enabled=true -config replacer.full_list(0).matchtype=REQ_HEADER -config replacer.full_list(0).matchstr=Cookie -config replacer.full_list(0).replacement=$cookie"
docker run --rm --network order-lab -v "$out/zap-login:/zap/wrk" zaproxy/zap-stable:2.17.1 zap-full-scan.py -t "http://$host:8000/orders" -J report.json -r report.html -m 1 -z "$cfg" > "$out/zap-login.log" 2>&1

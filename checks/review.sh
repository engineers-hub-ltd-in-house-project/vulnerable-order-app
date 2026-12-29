#!/usr/bin/env bash
# CHECKS.md の確認を 1 つの版で動かす。使い方: checks/review.sh <stages のフォルダ> <compose の名前>
# アプリを起動し直してから調べるので、前の回の結果は残らない。3 (別のサイトからの取り消し) は csrf.py で確かめる
set -eu
stage="$1"; host="$2"; root="$(cd "$(dirname "$0")/.." && pwd)"; cd "$root"
src="$root/stages/$stage"; tmp="$(mktemp -d)"
docker compose up -d --build --force-recreate "$host" >/dev/null 2>&1
for _ in $(seq 30); do docker compose exec -T "$host" python3 -c "import urllib.request as u;u.urlopen('http://127.0.0.1:8000/login')" 2>/dev/null && break; sleep 1; done
docker compose exec -T "$host" python3 - <<'PY'
import os, sqlite3
with sqlite3.connect(os.environ.get("DB_PATH", "/tmp/orders.db")) as c:
    c.execute("INSERT INTO orders VALUES (1005, 1, '<script>alert(1)</script>', 1, '見本', '受付')")
    c.execute("INSERT INTO orders VALUES (1006, 1, 'はさみ', 800, '見本', '発送済み')")
PY
admin=$(docker compose exec -T "$host" sh -c 'echo ${ADMIN_PASSWORD:-admin-pass}')
docker run --rm -v "$src:/src:ro" zricethezav/gitleaks:v8.30.1 dir /src --no-banner --redact -r - -f json > "$tmp/keys" 2>/dev/null &
docker run --rm -v "$src:/src:ro" ghcr.io/google/osv-scanner:v2.8.1 scan source --format json /src > "$tmp/osv" 2>"$tmp/osv.log" &
{
  docker run --rm --network order-lab -v "$root/checks:/c:ro" python:3.13-slim python3 /c/review.py "http://$host:8000" "$admin"
  wait
  python3 - "$tmp" <<'PY'
import json, sys
from pathlib import Path
t = Path(sys.argv[1])
keys = json.loads((t / "keys").read_text() or "[]")
osv = json.loads((t / "osv").read_text())
ids = sorted({v["id"] for r in osv.get("results", []) for p in r["packages"] for v in p.get("vulnerabilities", [])})
print(f"8\t{'不合格' if keys else '合格'}\tgitleaks の指摘は {len(keys)} 件")
print(f"6\t{'不合格' if ids else '合格'}\tOSV-Scanner の指摘は {len(ids)} 件{'。' + '、'.join(ids) if ids else ''}")
PY
  docker compose exec -T "$host" python3 - < <(cat <<'PY'
import importlib.metadata as m, os, re, sqlite3
lines = open("requirements.txt").read()
pinned = {re.sub(r"[-_.]+", "-", x).lower() for x in re.findall(r"(?m)^([\w.-]+)==\S+ \\\n\s+--hash", lines)}
have = {re.sub(r"[-_.]+", "-", d.metadata["Name"]).lower() for d in m.distributions()} - {"pip", "setuptools", "wheel"}
print(f"7\t{'合格' if have <= pinned else '不合格'}\t入っている部品は {len(have)} 個。版とハッシュを固定しているのは {len(have & pinned)} 個")
pw = sqlite3.connect(os.environ.get("DB_PATH", "/tmp/orders.db")).execute("SELECT password FROM users").fetchone()[0]
print(f"9\t{'合格' if pw.startswith('scrypt:') else '不合格'}\t保存の形: {pw.split('$')[0]}")
PY
)
  docker compose logs --no-color --no-log-prefix "$host" 2>/dev/null > "$tmp/log"
  python3 - "$tmp/log" <<'PY'
import sys
t = open(sys.argv[1]).read()
login, refused = '"login_failed"' in t and '"user": "ren"' in t, '"order_refused"' in t
print(f"19\t{'合格' if login and refused and 'wrong1' not in t else '不合格'}\t利用者の名前が分かる記録: ログインの失敗は{'ある' if login else '無い'}、断った操作は{'ある' if refused else '無い'}。試したパスワードは{'残っている' if 'wrong1' in t else '残っていない'}")
PY
  printf '10\t未確認\t検証環境には HTTPS が無い。本番の入口で確かめる\n'
} | sort -n
rm -r "$tmp"

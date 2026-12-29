#!/usr/bin/env python3
"""21 番。注文を取り消してからアプリを起動し直し、取り消したことが残っているかを見る。使い方: checks/restart.py <イメージ>"""
import subprocess
import sys
import time

run = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True).stdout.strip()
QUERY = "import sqlite3;print(sqlite3.connect('/tmp/orders.db').execute('SELECT status FROM orders WHERE id=1001').fetchone()[0])"
CANCEL = "import sqlite3;c=sqlite3.connect('/tmp/orders.db');c.execute(\"UPDATE orders SET status='取り消し' WHERE id=1001\");c.commit()"

cid = run("docker", "run", "-d", "-e", "DEMO_DATA=1", "--network", "none", sys.argv[1])
try:
    time.sleep(4)
    run("docker", "exec", cid, "python3", "-c", CANCEL)
    run("docker", "restart", "-t", "2", cid)
    time.sleep(4)
    after = run("docker", "exec", cid, "python3", "-c", QUERY)
finally:
    run("docker", "stop", "-t", "2", cid)
    run("docker", "rm", cid)
ok = after == "取り消し"
print(f"21\t{'合格' if ok else '不合格'}\t注文 1001 を取り消して起動し直すと、状態は「{after}」だった")
sys.exit(not ok)

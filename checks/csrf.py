"""3 番: 本物の Chrome で、別のサイトから取り消しを送れるかを確かめる。
使い方: python3 checks/csrf.py <イメージの名前> [ログインしてから待つ秒数]
要るもの: Google Chrome、playwright。アプリは 127.0.0.1 だけで開き、終わったら消す"""
import http.server
import re
import subprocess
import sys
import threading
import time

from playwright.sync_api import sync_playwright

image, wait = sys.argv[1], int((sys.argv[2:] or ["0"])[0])
cid = subprocess.check_output(["docker", "run", "-d", "--rm", "-p", "127.0.0.1::8000", "-e", "DEMO_DATA=1", "-e", "COOKIE_SECURE=0", image], text=True).strip()
port = subprocess.check_output(["docker", "port", cid, "8000"], text=True).split(":")[-1].strip()
app = f"http://127.0.0.1:{port}"
# 127.0.0.1 と localhost は、ブラウザから見て別のサイトになる
trap = f'<form method="post" action="{app}/orders/1001/cancel"></form><script>document.forms[0].submit()</script>'.encode()


class Trap(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(trap)

    def log_message(self, *_):
        pass


srv = http.server.HTTPServer(("localhost", 0), Trap)
threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        page = b.new_page()
        for _ in range(20):
            try:
                page.goto(app + "/login")
                break
            except Exception:
                time.sleep(0.5)
        page.fill("[name=name]", "aoi")
        page.fill("[name=password]", "aoi-pass")
        page.click("button")
        page.wait_for_url("**/orders")
        page.wait_for_timeout(wait * 1000)
        page.goto(f"http://localhost:{srv.server_port}/")
        page.wait_for_timeout(1500)
        page.goto(app + "/orders/1001")
        text = page.inner_text("body")
        assert re.search("ノート", text), "ログインが切れている"
        done = "300 円 取り消し" in text
        print(f"3\t{'不合格' if done else '合格'}\tログインの {wait} 秒後に別のサイトを開くと、注文が取り消され{'た' if done else 'なかった'} (Chrome {b.version.split('.')[0]})")
        b.close()
finally:
    subprocess.run(["docker", "stop", "-t", "1", cid], stdout=subprocess.DEVNULL)

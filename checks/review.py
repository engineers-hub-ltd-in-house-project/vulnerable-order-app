"""CHECKS.md の確認のうち、アプリを動かして確かめるもの。検証環境のネットワークの中で動かす。
使い方: python3 review.py http://vulnerable:8000 [管理者のパスワード]
1 行ずつ「番号<TAB>結果<TAB>分かったこと」を出す。3、6、7、8、9、10、19 は review.sh と csrf.py が確かめる"""
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

BASE, ADMIN = sys.argv[1], (sys.argv[2:] or ["admin-pass"])[0]
REN = "れん"


class Client:
    def __init__(self, name=None, password=None):
        self.jar = CookieJar()
        self.c = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        if name:
            self.status, self.body, _ = self.call("/login", {"name": name, "password": password or f"{name}-pass"})

    def call(self, path, data=None, cookie=None):
        req = urllib.request.Request(BASE + path, urllib.parse.urlencode(data).encode() if data is not None else None)
        if cookie:
            req.add_header("Cookie", cookie)
        try:
            with (urllib.request.build_opener() if cookie else self.c).open(req, timeout=10) as r:
                return r.status, r.read().decode(), r
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), e

    def cookie(self):
        return "; ".join(f"{c.name}={c.value}" for c in self.jar)

    def token(self, own):
        m = re.search(r'name="csrf_token" value="([^"]+)"', self.call(f"/orders/{own}")[1])
        return {"csrf_token": m.group(1)} if m else {}


def out(n, ok, note):
    print(f"{n}\t{'合格' if ok else '不合格'}\t{note}", flush=True)


def logged_in(body):
    return "ログアウト" in body


aoi, ren = Client("aoi"), Client("ren")
assert logged_in(aoi.body) and logged_in(ren.body), "ログインできない。先にアプリを起動し直す"
assert "ノート" in aoi.call("/orders/1001")[1], "本人の注文が見えない"

leaks = [w for w, p in (("開く", "/orders/1002"), ("領収書", "/orders/1002/receipt")) if REN in aoi.call(p)[1]]
aoi.call("/orders/1002/cancel", aoi.token(1001))  # 正しい合言葉を付けて、他人の注文を取り消す
if "<p>万年筆 12000 円 取り消し" in ren.call("/orders/1002")[1]:
    leaks.append("取り消し")
out(1, not leaks, f"他人の注文でできたこと: {'、'.join(leaks) or 'なし'}")

admin = Client("admin", ADMIN)
opened = [w for w, c in (("一般の利用者", aoi), ("ログインしていない人", Client())) if "万年筆" in c.call("/admin")[1]]
out(2, not opened and "万年筆" in admin.call("/admin")[1], f"開けた人: {'、'.join(['管理者'] * ('万年筆' in admin.call('/admin')[1]) + opened)}")

h = aoi.call("/orders")[2].headers
csp = h.get("Content-Security-Policy", "")
missing = [n for n, ok in (("CSP", csp), ("frame-ancestors", "frame-ancestors" in csp), ("nosniff", h.get("X-Content-Type-Options") == "nosniff")) if not ok]
out(4, not missing, f"足りないヘッダー: {'、'.join(missing) or 'なし'}")

server, console = h.get("Server", ""), aoi.call("/console")[0]
out(5, "Werkzeug" not in server and console == 404, f"サーバーの名乗り: {server}。デバッグの画面: {console}")

found = aoi.call("/search?q=" + urllib.parse.quote("' OR 1=1 -- "))[1]
out(11, "万年筆" not in found, "検索に SQL を混ぜると、他人の注文が" + ("出た" if "万年筆" in found else "出なかった"))

body = aoi.call("/orders/1005")[1]  # review.sh が、商品名に <script> を入れた注文を作っておく
out(12, "&lt;script&gt;" in body and "<script>" not in body, "商品名の <script> は" + ("文字として出た" if "&lt;script&gt;" in body else "そのまま出た"))

aoi.call("/orders/1006/cancel", aoi.token(1001))  # review.sh が、発送済みの注文を作っておく
shipped = aoi.call("/orders/1006")[1]
out(13, "発送済み" in shipped, "発送済みの注文を取り消" + ("せなかった" if "発送済み" in shipped else "せた"))

out(15, not logged_in(Client("admin", "admin-pass").body), "admin / admin-pass で" + ("ログインできた" if logged_in(Client("admin", "admin-pass").body) else "ログインできなかった"))

kept = ren.cookie()
before = logged_in(ren.call("/orders", cookie=kept)[1])
ren.call("/logout")
after = logged_in(ren.call("/orders", cookie=kept)[1])
out(16, before and not after, "ログアウトしたあと、控えた Cookie で" + ("注文が見えた" if after else "ログインの画面に戻された"))

name, value = aoi.cookie().split("=", 1)
flipped = value[:5] + ("A" if value[5] != "A" else "B") + value[6:]
out(18, not logged_in(aoi.call("/orders", cookie=f"{name}={flipped}")[1]), "1 文字変えた Cookie は使え" + ("た" if logged_in(aoi.call("/orders", cookie=f"{name}={flipped}")[1]) else "なかった"))

status, body, _ = aoi.call(f"/orders/{10 ** 30}")
out(20, status < 500 and "Traceback" not in body, f"大きすぎる番号への返事は {status}。中身は" + ("見えた" if "Traceback" in body else "見えない"))


def spend(name):
    t = time.perf_counter()
    Client(name, "wrong")
    return time.perf_counter() - t


known, unknown = [], []
for i in range(5):  # 続けて 5 回失敗すると止まる版があるので、4 回ごとに正しくログインして戻す
    for j in range(4):
        known.append(spend("aoi"))
        unknown.append(spend(f"nobody{i}{j}"))
    Client("aoi")
k, u = statistics.median(known) * 1000, statistics.median(unknown) * 1000
out(17, abs(k - u) < 0.2 * max(k, u), f"返事までの時間 (20 回の真ん中): いる名前 {k:.0f} ミリ秒、いない名前 {u:.0f} ミリ秒")

for i in range(20):
    last = Client("ren", f"wrong{i}").status
stopped = not logged_in(Client("ren").body)
out(14, stopped, f"20 回続けて間違えたあと、正しいパスワードで" + ("も止められた" if stopped else "ログインできた"))

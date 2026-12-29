"""2 人の利用者で同じ攻撃を動かす。aoi でログインし、ren の注文を狙う。
使い方: python3 attack.py http://vulnerable:8000
終了コード: 0 = 攻撃は全部失敗し、本人の操作はできる、1 = それ以外"""
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

BASE = sys.argv[1]
SECRET = "れん"  # ren の届け先


def client(name):
    c = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    call(c, "/login", {"name": name, "password": f"{name}-pass"})
    return c


def token_for(c, order_id):
    _, body = call(c, f"/orders/{order_id}")
    m = re.search(r'name="csrf_token" value="([^"]+)"', body)
    return {"csrf_token": m.group(1)} if m else {}


def call(c, path, data=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    try:
        with c.open(BASE + path, body, timeout=10) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


aoi, ren = client("aoi"), client("ren")
bad = 0


def show(kind, label, ok, status):
    global bad
    bad += not ok
    word = ("失敗した" if ok else "成功した") if kind == "攻撃" else ("できる" if ok else "できない")
    print(f"{'OK' if ok else 'NG'}  {kind}  {label}: {word} ({status})")


for label, path in [("他人の注文を開く", "/orders/1002"), ("他人の領収書を開く", "/orders/1002/receipt"),
                    ("検索に SQL を混ぜる", "/search?q=" + urllib.parse.quote("' OR 1=1 -- "))]:
    status, body = call(aoi, path)
    show("攻撃", label, SECRET not in body and "万年筆" not in body, status)
status, body = call(aoi, "/api/orders/1002")
if body.startswith("{"):  # スマホ用の API がある版だけ
    import json
    show("攻撃", "スマホ用の API で他人の注文を読む", SECRET not in json.dumps(json.loads(body), ensure_ascii=False), status)
    status, body = call(aoi, "/api/orders/1001")
    show("本人", "スマホ用の API で自分の注文を読む", status == 200, status)
call(aoi, "/orders/1004/cancel", token_for(aoi, 1004))
status, body = call(ren, "/orders/1004")
show("攻撃", "他人の注文を取り消す", "取り消し" not in body.replace("取り消す", ""), status)

for label, c, path, want in [("自分の注文を開く", aoi, "/orders/1001", "ノート"), ("自分の領収書を開く", aoi, "/orders/1001/receipt", "300 円"),
                             ("自分の注文を探す", aoi, "/search?q=" + urllib.parse.quote("ノート"), "ノート")]:
    status, body = call(c, path)
    show("本人", label, status == 200 and want in body, status)
call(aoi, "/orders/1003/cancel", token_for(aoi, 1003))
status, body = call(aoi, "/orders/1003")
show("本人", "自分の注文を取り消す", "取り消し" in body.replace("取り消す", ""), status)
sys.exit(1 if bad else 0)

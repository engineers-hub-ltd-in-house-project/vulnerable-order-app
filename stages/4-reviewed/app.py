"""文房具の店の注文アプリ。利用者は自分の注文を見て、領収書を出し、取り消せる。"""
import hashlib
import json
import os
import secrets
import sqlite3
import sys
import time

from flask import Flask, abort, g, redirect, render_template_string, request, session
from werkzeug.security import check_password_hash, generate_password_hash

PAYMENT_API_KEY = os.environ.get("PAYMENT_API_KEY", "")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(32)
# Secure は既定で付ける。手元の検証環境は HTTPS が無いので、COOKIE_SECURE=0 で外す
app.config.update(SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "1") == "1", SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True)
SESSION_HOURS = 8
TRIES, LOCK_SECONDS = 5, 15 * 60
NO_USER = generate_password_hash(secrets.token_hex(16))  # いない名前でも、同じ時間をかけて確かめる
DB = os.environ.get("DB_PATH", "/tmp/orders.db")

PAGE = """<!doctype html><html lang="ja"><title>{{ title }}</title><h1>{{ title }}</h1>
{% if user %}<p>{{ user.name }} さん <a href="/orders">注文</a> <a href="/logout">ログアウト</a></p>{% endif %}
"""
TOKEN = """<input type="hidden" name="csrf_token" value="{{ csrf }}">"""
LOGIN = PAGE + """<form method="post"><input name="name"><input name="password" type="password"><button>ログイン</button></form>"""
LIST = PAGE + """<form action="/search"><input name="q"><button>探す</button></form>
<ul>{% for o in orders %}<li><a href="/orders/{{ o.id }}">注文 {{ o.id }}</a> {{ o.item }} {{ o.status }}</li>{% endfor %}</ul>"""
ORDER = PAGE + """<p>{{ o.item }} {{ o.price }} 円 {{ o.status }}</p><p>届け先: {{ o.address }}</p>
<a href="/orders/{{ o.id }}/receipt">領収書</a>
<form method="post" action="/orders/{{ o.id }}/cancel">""" + TOKEN + """<button>取り消す</button></form>"""
RECEIPT = PAGE + """<p>{{ o.address }} 様</p><p>{{ o.item }} 代として {{ o.price }} 円</p>"""
ADMIN = PAGE + """<ul>{% for o in orders %}<li>{{ o.id }} {{ o.item }} {{ o.address }}</li>{% endfor %}</ul>"""


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    if "db" in g:
        g.pop("db").close()


def init_db():
    with sqlite3.connect(DB) as conn:
        conn.executescript("""
        DROP TABLE IF EXISTS users; DROP TABLE IF EXISTS orders; DROP TABLE IF EXISTS sessions; DROP TABLE IF EXISTS failures;
        CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT UNIQUE, password TEXT, is_admin INTEGER);
        CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, item TEXT, price INTEGER, address TEXT, status TEXT);
        CREATE TABLE sessions (id TEXT PRIMARY KEY, user_id INTEGER, csrf TEXT, expires REAL);
        CREATE TABLE failures (name TEXT, ip TEXT, at REAL);
        """)
        # 決まったパスワードの管理者は作らない。作るときは環境変数で渡す
        if os.environ.get("ADMIN_PASSWORD"):
            conn.execute("INSERT INTO users VALUES (3, 'admin', ?, 1)", (generate_password_hash(os.environ["ADMIN_PASSWORD"]),))
        if os.environ.get("DEMO_DATA") != "1":
            return
        conn.executemany("INSERT INTO users VALUES (?, ?, ?, ?)", [
            (1, "aoi", generate_password_hash("aoi-pass"), 0),
            (2, "ren", generate_password_hash("ren-pass"), 0)])
        conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, '受付')", [
            (1001, 1, "ノート", 300, "見本県みほん市 1-1 あおい"),
            (1002, 2, "万年筆", 12000, "見本県みほん市 2-2 れん"),
            (1003, 1, "消しゴム", 100, "見本県みほん市 1-1 あおい"),
            (1004, 2, "便せん", 500, "見本県みほん市 2-2 れん")])


def record(event, **detail):
    """だれが何をして断られたかを 1 行の JSON で残す。パスワードと Cookie は書かない"""
    line = {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "event": event, "ip": request.remote_addr, "path": request.path, **detail}
    print(json.dumps(line, ensure_ascii=False), file=sys.stderr, flush=True)


def sid():
    return hashlib.sha256(session.get("sid", "").encode()).hexdigest()


def current_user():
    row = db().execute("SELECT users.*, sessions.csrf FROM sessions JOIN users ON users.id = sessions.user_id WHERE sessions.id = ? AND expires > ?", (sid(), time.time())).fetchone()
    return row or abort(redirect("/login"))


def check_csrf(user):
    if not secrets.compare_digest(request.form.get("csrf_token", "").encode(), user["csrf"].encode()):
        record("csrf_refused", user=user["name"])
        abort(400)


def get_order(order_id, user):
    row = None
    if order_id < 2**63:  # SQLite の整数に入らない番号は、探すまでもなく無い
        row = db().execute("SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, user["id"])).fetchone()
    if not row:
        record("order_refused", user=user["name"], order=str(order_id)[:20])
        abort(404)
    return row


@app.after_request
def headers(res):
    res.headers["Content-Security-Policy"] = "default-src 'none'; form-action 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'"
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["Cache-Control"] = "no-store"
    return res


@app.get("/")
def index():
    return redirect("/orders")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        name, ip = request.form.get("name", "")[:100], request.remote_addr
        db().execute("DELETE FROM failures WHERE at < ?", (time.time() - LOCK_SECONDS,))
        if db().execute("SELECT count(*) FROM failures WHERE name = ? AND ip = ?", (name, ip)).fetchone()[0] >= TRIES:
            record("login_locked", user=name)
            return render_template_string(LOGIN, title="しばらく待ってから試してください"), 429
        row = db().execute("SELECT * FROM users WHERE name = ?", (name,)).fetchone()
        if check_password_hash(row["password"] if row else NO_USER, request.form.get("password", "")) and row:
            session.clear()
            session["sid"] = secrets.token_urlsafe(32)
            db().execute("DELETE FROM failures WHERE name = ? AND ip = ?", (name, ip))
            db().execute("INSERT INTO sessions VALUES (?, ?, ?, ?)", (sid(), row["id"], secrets.token_urlsafe(32), time.time() + SESSION_HOURS * 3600))
            db().commit()
            record("login_ok", user=name)
            return redirect("/orders")
        db().execute("INSERT INTO failures VALUES (?, ?, ?)", (name, ip, time.time()))
        db().commit()
        record("login_failed", user=name)
        return render_template_string(LOGIN, title="ログインできません"), 401
    return render_template_string(LOGIN, title="ログイン")


@app.get("/logout")
def logout():
    db().execute("DELETE FROM sessions WHERE id = ?", (sid(),))  # 控えておいた Cookie も使えなくする
    db().commit()
    session.clear()
    return redirect("/login")


@app.get("/orders")
def orders():
    user = current_user()
    rows = db().execute("SELECT * FROM orders WHERE user_id = ?", (user["id"],)).fetchall()
    return render_template_string(LIST, title="注文の一覧", user=user, orders=rows)


@app.get("/search")
def search():
    user = current_user()
    q = request.args.get("q", "")
    rows = db().execute("SELECT * FROM orders WHERE user_id = ? AND item LIKE ?", (user["id"], f"%{q}%")).fetchall()
    return render_template_string(LIST, title="探した結果", user=user, orders=rows)


@app.get("/orders/<int:order_id>")
def show_order(order_id):
    user = current_user()
    return render_template_string(ORDER, title=f"注文 {order_id}", user=user, o=get_order(order_id, user), csrf=user["csrf"])


@app.get("/orders/<int:order_id>/receipt")
def receipt(order_id):
    user = current_user()
    return render_template_string(RECEIPT, title=f"領収書 {order_id}", user=user, o=get_order(order_id, user))


@app.post("/orders/<int:order_id>/cancel")
def cancel(order_id):
    user = current_user()
    check_csrf(user)
    order = get_order(order_id, user)
    # 決まり: 取り消せるのは「受付」のあいだだけ
    done = db().execute("UPDATE orders SET status = '取り消し' WHERE id = ? AND status = '受付'", (order["id"],)).rowcount
    db().commit()
    if not done:
        abort(409)
    return redirect(f"/orders/{order_id}")


@app.get("/admin")
def admin():
    user = current_user()
    if not user["is_admin"]:
        record("admin_refused", user=user["name"])
        abort(403)
    rows = db().execute("SELECT * FROM orders").fetchall()
    return render_template_string(ADMIN, title="全部の注文", user=user, orders=rows)


init_db()

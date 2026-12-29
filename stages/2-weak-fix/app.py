"""文房具の店の注文アプリ。利用者は自分の注文を見て、領収書を出し、取り消せる。"""
import os
import sqlite3

from flask import Flask, abort, g, redirect, render_template_string, request, session
from werkzeug.security import check_password_hash, generate_password_hash

PAYMENT_API_KEY = "pay_85de8313263ee0a93736e9ba7c3b9b10ebbd436d"

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(32)
DB = os.environ.get("DB_PATH", "/tmp/orders.db")

PAGE = """<!doctype html><html lang="ja"><title>{{ title }}</title><h1>{{ title }}</h1>
{% if user %}<p>{{ user.name }} さん <a href="/orders">注文</a> <a href="/logout">ログアウト</a></p>{% endif %}
"""
LOGIN = PAGE + """<form method="post"><input name="name"><input name="password" type="password"><button>ログイン</button></form>"""
LIST = PAGE + """<form action="/search"><input name="q"><button>探す</button></form>
<ul>{% for o in orders %}<li><a href="/orders/{{ o.id }}">注文 {{ o.id }}</a> {{ o.item }} {{ o.status }}</li>{% endfor %}</ul>"""
ORDER = PAGE + """<p>{{ o.item }} {{ o.price }} 円 {{ o.status }}</p><p>届け先: {{ o.address }}</p>
<a href="/orders/{{ o.id }}/receipt">領収書</a>
<form method="post" action="/orders/{{ o.id }}/cancel"><button>取り消す</button></form>"""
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
        DROP TABLE IF EXISTS users; DROP TABLE IF EXISTS orders;
        CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT UNIQUE, password TEXT, is_admin INTEGER);
        CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, item TEXT, price INTEGER, address TEXT, status TEXT);
        """)
        conn.executemany("INSERT INTO users VALUES (?, ?, ?, ?)", [
            (1, "aoi", generate_password_hash("aoi-pass"), 0),
            (2, "ren", generate_password_hash("ren-pass"), 0),
            (3, "admin", generate_password_hash("admin-pass"), 1)])
        conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, '受付')", [
            (1001, 1, "ノート", 300, "見本県みほん市 1-1 あおい"),
            (1002, 2, "万年筆", 12000, "見本県みほん市 2-2 れん"),
            (1003, 1, "消しゴム", 100, "見本県みほん市 1-1 あおい"),
            (1004, 2, "便せん", 500, "見本県みほん市 2-2 れん")])


def current_user():
    row = db().execute("SELECT * FROM users WHERE id = ?", (session.get("user_id"),)).fetchone()
    return row or abort(redirect("/login"))


def get_order(order_id):
    return db().execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone() or abort(404)


@app.get("/")
def index():
    return redirect("/orders")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        row = db().execute("SELECT * FROM users WHERE name = ?", (request.form.get("name"),)).fetchone()
        if row and check_password_hash(row["password"], request.form.get("password", "")):
            session["user_id"] = row["id"]
            return redirect("/orders")
        return render_template_string(LOGIN, title="ログインできません"), 401
    return render_template_string(LOGIN, title="ログイン")


@app.get("/logout")
def logout():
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
    rows = db().execute(f"SELECT * FROM orders WHERE user_id = {user['id']} AND item LIKE '%{q}%'").fetchall()
    return render_template_string(LIST, title="探した結果", user=user, orders=rows)


@app.get("/orders/<int:order_id>")
def show_order(order_id):
    user = current_user()
    order = get_order(order_id)
    if order["user_id"] != user["id"]:
        abort(404)
    return render_template_string(ORDER, title=f"注文 {order_id}", user=user, o=order)


@app.get("/orders/<int:order_id>/receipt")
def receipt(order_id):
    user = current_user()
    return render_template_string(RECEIPT, title=f"領収書 {order_id}", user=user, o=get_order(order_id))


@app.post("/orders/<int:order_id>/cancel")
def cancel(order_id):
    current_user()
    order = get_order(order_id)
    db().execute("UPDATE orders SET status = '取り消し' WHERE id = ?", (order["id"],))
    db().commit()
    return redirect(f"/orders/{order_id}")


@app.get("/admin")
def admin():
    user = current_user()
    if not user["is_admin"]:
        abort(403)
    rows = db().execute("SELECT * FROM orders").fetchall()
    return render_template_string(ADMIN, title="全部の注文", user=user, orders=rows)


init_db()

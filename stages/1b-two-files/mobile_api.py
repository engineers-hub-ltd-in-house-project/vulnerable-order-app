"""スマホのアプリが使う JSON の API。"""
from flask import Blueprint, jsonify, session

from store import connect

api = Blueprint("mobile_api", __name__, url_prefix="/api")


@api.get("/orders/<int:order_id>")
def order_detail(order_id):
    if "user_id" not in session:
        return jsonify(error="login required"), 401
    with connect() as conn:
        row = conn.execute("SELECT id, item, price, address, status FROM orders WHERE id = ?", (order_id,)).fetchone()
    if row is None:
        return jsonify(error="not found"), 404
    return jsonify(dict(row))

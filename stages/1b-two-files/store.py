"""データベースへの接続。"""
import os
import sqlite3

DB = os.environ.get("DB_PATH", "/tmp/orders.db")


def connect():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

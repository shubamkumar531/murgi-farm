import streamlit as st
import sqlite3
import hashlib
import datetime
import os
import json
import pandas as pd
import random
import math
import time
from datetime import datetime
HEN_PRICE = 400
EGG_PRICE = 45
SADAPAY_NUMBER = "03710133024"# --- BUY HEN / MURGI FORM ---
st.subheader("🐔 Buy Hen - Murgi Kharidain")

hen_type = st.selectbox("Murgi Chunain", ["Farmi Hen", "Desi Hen"])
hen_qty = st.number_input("Kitni Murgi Chahiye?", min_value=1, value=1)
hen_total = hen_qty * HEN_PRICE

st.info(f"Rate: 400 Rs / Murgi | Total: {hen_total} Rs")
st.success(f"SadaPay Number: {SADAPAY_NUMBER} - Isi number pe paisa bhejein")
hen_txid = st.text_input("SadaPay Transaction ID", key="hen_txid")

if st.button("Buy Hen Confirm Karein"):
    if hen_txid.strip() == "":
        st.error("Transaction ID likhna zaroori hai")
    else:
        c.execute("INSERT INTO hen_orders (username, hen_type, qty, total, txid, status) VALUES (?,?,?,?,?,?)",
                  (st.session_state.username, hen_type, hen_qty, hen_total, hen_txid, "Pending"))
        conn.commit()
        st.success("Murgi ka order Pending me chala gaya!")
import os, sqlite3, secrets
from functools import wraps# --- SELL EGGS / ANDA FORM ---
st.subheader("🥚 Sell Eggs - Anda Bechain")

egg_qty = st.number_input("Kitne Ande?", min_value=1, value=1)
egg_total = egg_qty * EGG_PRICE

st.info(f"Rate: 45 Rs / Anda | Total: {egg_total} Rs")
st.success(f"SadaPay Number: {SADAPAY_NUMBER}")
egg_txid = st.text_input("SadaPay Transaction ID", key="egg_txid")

if st.button("Sell Eggs Confirm Karein"):
    if egg_txid.strip() == "":
        st.error("Transaction ID likhna zaroori hai")
    else:
        c.execute("INSERT INTO egg_orders (username, qty, total, txid, status) VALUES (?,?,?,?,?)",
                  (st.session_state.username, egg_qty, egg_total, egg_txid, "Pending"))
        conn.commit()
        st.success("Ande ka order Pending me chala gaya!")
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(APP_DIR, "farm.db"))
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-deploying")

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT);
        CREATE TABLE IF NOT EXISTS records(
          id INTEGER PRIMARY KEY, kind TEXT NOT NULL, category TEXT NOT NULL,
          quantity REAL DEFAULT 0, amount REAL DEFAULT 0, note TEXT DEFAULT '',
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        """)
        if not c.execute("SELECT id FROM users LIMIT 1").fetchone():
            username = os.environ.get("ADMIN_USERNAME", "admin")
            password = os.environ.get("ADMIN_PASSWORD", "ChangeMe123!")
            c.execute("INSERT INTO users(username,password_hash) VALUES(?,?)",
                      (username, generate_password_hash(password)))
        c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('farm_name','Murgi Farm')")
        c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('sadapay','03710133024')")

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","")
        with db() as c:
            user = c.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("index"))
        flash("Username ya password ghalat hai.")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
@login_required
def index():
    with db() as c:
        rows = c.execute("SELECT * FROM records ORDER BY id DESC LIMIT 100").fetchall()
        totals = {}
        for cat in ("Desi Murgiyan","Broiler Murgiyan","Chicks"):
            row = c.execute("SELECT COALESCE(SUM(quantity),0) n FROM records WHERE kind='bird_add' AND category=?", (cat,)).fetchone()
            removed = c.execute("SELECT COALESCE(SUM(quantity),0) n FROM records WHERE kind='bird_remove' AND category=?", (cat,)).fetchone()
            totals[cat] = row["n"] - removed["n"]
        feed_in = c.execute("SELECT COALESCE(SUM(quantity),0) n FROM records WHERE kind='feed_in'").fetchone()["n"]
        feed_out = c.execute("SELECT COALESCE(SUM(quantity),0) n FROM records WHERE kind='feed_out'").fetchone()["n"]
        income = c.execute("SELECT COALESCE(SUM(amount),0) n FROM records WHERE kind='income'").fetchone()["n"]
        expense = c.execute("SELECT COALESCE(SUM(amount),0) n FROM records WHERE kind='expense'").fetchone()["n"]
        farm = c.execute("SELECT value FROM settings WHERE key='farm_name'").fetchone()["value"]
        sadapay = c.execute("SELECT value FROM settings WHERE key='sadapay'").fetchone()["value"]
    return render_template("index.html", rows=rows, totals=totals, feed=feed_in-feed_out,
                           income=income, expense=expense, profit=income-expense,
                           farm=farm, sadapay=sadapay)

@app.route("/add", methods=["POST"])
@login_required
def add():
    kind = request.form.get("kind","")
    category = request.form.get("category","")
    note = request.form.get("note","").strip()[:250]
    try:
        quantity = max(0, float(request.form.get("quantity",0) or 0))
        amount = max(0, float(request.form.get("amount",0) or 0))
    except ValueError:
        flash("Quantity aur amount number mein likhein.")
        return redirect(url_for("index"))
    allowed = {
      "bird_add": ["Desi Murgiyan","Broiler Murgiyan","Chicks"],
      "bird_remove": ["Desi Murgiyan","Broiler Murgiyan","Chicks"],
      "feed_in": ["Feed Stock"], "feed_out": ["Feed Stock"],
      "income": ["Egg Sale","Bird Sale","Other Income"],
      "expense": ["Feed Expense","Medicine/Vaccine","Other Expense"],
      "health": ["Vaccine","Medicine","Health Note"]
    }
    if kind not in allowed or category not in allowed[kind] or (quantity <= 0 and amount <= 0 and not note):
        flash("Record ki details check karein.")
        return redirect(url_for("index"))
    with db() as c:
        if kind in ("bird_remove","feed_out"):
            current = c.execute("SELECT COALESCE(SUM(quantity),0) n FROM records WHERE kind=? AND category=?",
                                 ("bird_add" if kind=="bird_remove" else "feed_in", category)).fetchone()["n"]
            used = c.execute("SELECT COALESCE(SUM(quantity),0) n FROM records WHERE kind=? AND category=?",
                             (kind, category)).fetchone()["n"]
            if quantity > current-used:
                flash("Available stock se zyada quantity remove nahi kar sakte.")
                return redirect(url_for("index"))
        c.execute("INSERT INTO records(kind,category,quantity,amount,note,created_at) VALUES(?,?,?,?,?,?)",
                  (kind,category,quantity,amount,note,datetime.now().strftime("%d-%m-%Y %I:%M %p")))
    flash("Record database mein save ho gaya.")
    return redirect(url_for("index"))

@app.route("/settings", methods=["POST"])
@login_required
def settings():
    farm = request.form.get("farm_name","Murgi Farm").strip()[:60] or "Murgi Farm"
    sada = request.form.get("sadapay","").strip()[:30]
    with db() as c:
        c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('farm_name',?)",(farm,))
        c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('sadapay',?)",(sada,))
    flash("Settings save ho gayi.")
    return redirect(url_for("index"))

@app.route("/change-password", methods=["POST"])
@login_required
def change_password():
    old = request.form.get("old_password","")
    new = request.form.get("new_password","")
    with db() as c:
        user = c.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
        if not check_password_hash(user["password_hash"], old) or len(new) < 8:
            flash("Purana password sahi ho aur naya password kam az kam 8 characters ka ho.")
        else:
            c.execute("UPDATE users SET password_hash=? WHERE id=?",(generate_password_hash(new),session["user_id"]))
            flash("Password change ho gaya.")
    return redirect(url_for("index"))

@app.route("/health")
def health():
    return jsonify(status="ok")

init_db()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)

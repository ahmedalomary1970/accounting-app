import sqlite3
from datetime import datetime
from functools import wraps
import hashlib

from flask import Flask, render_template, request, redirect, url_for, flash, session

DB = "data.db"

app = Flask(__name__)
app.secret_key = "change-this-key-please"

def connect():
    return sqlite3.connect(DB)

def hash_password(p: str) -> str:
    return hashlib.sha256(p.encode("utf-8")).hexdigest()

def init_db():
    with connect() as con:
        cur = con.cursor()

        cur.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            customer TEXT NOT NULL,
            direction TEXT NOT NULL,   -- IN / OUT
            currency TEXT NOT NULL,    -- IQD / USD
            amount REAL NOT NULL,
            note TEXT
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
        """)

        # مستخدم افتراضي admin / 1234
        cur.execute(
            "INSERT OR IGNORE INTO users (username, password_hash) VALUES (?,?)",
            ("admin", hash_password("1234"))
        )

        con.commit()

def check_login(username: str, password: str) -> bool:
    username = (username or "").strip()
    password = (password or "")
    with connect() as con:
        cur = con.cursor()
        cur.execute("SELECT password_hash FROM users WHERE username=?", (username,))
        row = cur.fetchone()
        if not row:
            return False
        return row[0] == hash_password(password)

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def list_customers():
    with connect() as con:
        cur = con.cursor()
        cur.execute("SELECT name FROM customers ORDER BY name")
        return [r[0] for r in cur.fetchall()]

def add_customer(name: str):
    name = (name or "").strip()
    if not name:
        return False, "اكتب اسم العميل"
    with connect() as con:
        try:
            con.execute("INSERT INTO customers (name) VALUES (?)", (name,))
            con.commit()
            return True, "تمت إضافة العميل ✅"
        except sqlite3.IntegrityError:
            return False, "العميل موجود مسبقًا"

def add_transaction(customer, direction, currency, amount, note):
    customer = (customer or "").strip()
    direction = (direction or "").strip().upper()
    currency = (currency or "").strip().upper()
    note = (note or "").strip()

    if not customer:
        return False, "اختر العميل"
    if direction not in ("IN", "OUT"):
        return False, "اختر نوع الحركة (داخل/صادر)"
    if currency not in ("IQD", "USD"):
        return False, "اختر العملة (دينار/دولار)"

    try:
        amount = float(amount)
    except:
        return False, "المبلغ غير صحيح"

    if amount <= 0:
        return False, "المبلغ يجب أن يكون أكبر من صفر"

    # إضافة العميل تلقائيًا إذا غير موجود
    add_customer(customer)

    with connect() as con:
        con.execute("""
        INSERT INTO transactions (date, customer, direction, currency, amount, note)
        VALUES (?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().isoformat(sep=" ", timespec="seconds"),
            customer, direction, currency, amount, note
        ))
        con.commit()

    return True, "تم حفظ الحركة ✅"

def get_report(customer, currency):
    customer = (customer or "").strip()
    currency = (currency or "ALL").strip().upper()

    with connect() as con:
        cur = con.cursor()
        if currency == "ALL":
            cur.execute("""
                SELECT date, currency, direction, amount, note
                FROM transactions
                WHERE customer=?
                ORDER BY date
            """, (customer,))
        else:
            cur.execute("""
                SELECT date, currency, direction, amount, note
                FROM transactions
                WHERE customer=? AND currency=?
                ORDER BY date
            """, (customer, currency))
        data = cur.fetchall()

    rows = []
    bal = 0.0
    for d, curc, dirc, amt, note in data:
        in_amt = amt if dirc == "IN" else ""
        out_amt = amt if dirc == "OUT" else ""
        bal = bal + amt if dirc == "IN" else bal - amt
        rows.append({
            "date": d,
            "cur": "دينار" if curc == "IQD" else "دولار",
            "in": in_amt,
            "out": out_amt,
            "bal": bal,
            "note": note or ""
        })
    return rows

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = request.form.get("username")
        p = request.form.get("password")
        if check_login(u, p):
            session["user"] = (u or "").strip()
            flash("تم تسجيل الدخول ✅", "ok")
            return redirect(url_for("index"))
        flash("اسم المستخدم أو كلمة المرور خطأ", "err")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("user", None)
    flash("تم تسجيل الخروج", "ok")
    return redirect(url_for("login"))

@app.route("/", methods=["GET", "POST"])
@login_required
def index():
    customers = list_customers()

    if request.method == "POST":
        action = request.form.get("action")

        if action == "add_customer":
            ok, msg = add_customer(request.form.get("customer_name"))
            flash(msg, "ok" if ok else "err")
            return redirect(url_for("index"))

        if action == "add_tx":
            ok, msg = add_transaction(
                request.form.get("customer"),
                request.form.get("direction"),
                request.form.get("currency"),
                request.form.get("amount"),
                request.form.get("note"),
            )
            flash(msg, "ok" if ok else "err")
            return redirect(url_for("index"))

    return render_template("index.html", customers=customers)

@app.route("/report", methods=["GET", "POST"])
@login_required
def report():
    customers = list_customers()
    selected_customer = ""
    selected_currency = "ALL"
    rows = []

    if request.method == "POST":
        selected_customer = request.form.get("customer", "").strip()
        selected_currency = request.form.get("currency", "ALL").strip().upper()
        if selected_customer:
            rows = get_report(selected_customer, selected_currency)
        else:
            flash("اختر اسم العميل", "err")

    return render_template(
        "report.html",
        customers=customers,
        selected_customer=selected_customer,
        selected_currency=selected_currency,
        rows=rows
    )

if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=True)

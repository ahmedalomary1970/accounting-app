import sqlite3
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

DB = "data.db"

def connect():
    return sqlite3.connect(DB)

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
            direction TEXT NOT NULL,
            currency TEXT NOT NULL,
            amount REAL NOT NULL,
            note TEXT
        )
        """)
        con.commit()

def add_customer_db(name: str):
    name = name.strip()
    if not name:
        return False, "اكتب اسم العميل"
    with connect() as con:
        try:
            con.execute("INSERT INTO customers (name) VALUES (?)", (name,))
            con.commit()
            return True, "تمت إضافة العميل"
        except sqlite3.IntegrityError:
            return False, "العميل موجود مسبقًا"

def list_customers_db():
    with connect() as con:
        cur = con.cursor()
        cur.execute("SELECT name FROM customers ORDER BY name")
        return [r[0] for r in cur.fetchall()]

def add_transaction_db(customer: str, direction: str, currency: str, amount: float, note: str):
    customer = customer.strip()
    direction = direction.strip().upper()
    currency = currency.strip().upper()

    if not customer:
        return False, "اختر العميل"
    if direction not in ("IN", "OUT"):
        return False, "اختر داخل/صادر"
    if currency not in ("IQD", "USD"):
        return False, "اختر IQD أو USD"
    if amount <= 0:
        return False, "المبلغ يجب أن يكون أكبر من صفر"

    # auto-add customer if missing
    add_customer_db(customer)

    with connect() as con:
        con.execute("""
        INSERT INTO transactions (date, customer, direction, currency, amount, note)
        VALUES (?, ?, ?, ?, ?, ?)
        """, (datetime.now().isoformat(sep=" ", timespec="seconds"),
              customer, direction, currency, amount, note))
        con.commit()
    return True, "تم حفظ الحركة"

def get_report_rows(customer: str, currency: str):
    customer = customer.strip()
    currency = currency.strip().upper()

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
        rows.append((d, curc, in_amt, out_amt, bal, note or ""))
    return rows

def export_report_to_excel(customer: str, currency: str, save_path: Path):
    try:
        from openpyxl import Workbook
    except Exception:
        raise RuntimeError("openpyxl غير مثبت. ثبّته بالأمر: pip install openpyxl")

    rows = get_report_rows(customer, currency)

    wb = Workbook()
    ws = wb.active
    ws.title = "CustomerReport"

    ws.append(["Customer", customer])
    ws.append(["Currency", currency])
    ws.append([])
    ws.append(["Date", "Currency", "In", "Out", "Balance", "Note"])

    for r in rows:
        ws.append(list(r))

    wb.save(save_path)

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Simple Accounting (Customers / Cash IN-OUT)")
        self.geometry("900x550")
        self.resizable(True, True)

        self.customers = []
        self._build_ui()
        self.refresh_customers()

    def _build_ui(self):
        # Top frame: Add Customer
        frm_top = ttk.LabelFrame(self, text="Customers")
        frm_top.pack(fill="x", padx=10, pady=10)

        ttk.Label(frm_top, text="New Customer Name:").grid(row=0, column=0, padx=6, pady=6, sticky="w")
        self.ent_new_customer = ttk.Entry(frm_top, width=40)
        self.ent_new_customer.grid(row=0, column=1, padx=6, pady=6, sticky="w")

        btn_add_customer = ttk.Button(frm_top, text="Add Customer", command=self.on_add_customer)
        btn_add_customer.grid(row=0, column=2, padx=6, pady=6)

        btn_refresh = ttk.Button(frm_top, text="Refresh List", command=self.refresh_customers)
        btn_refresh.grid(row=0, column=3, padx=6, pady=6)

        # Middle frame: Add Transaction
        frm_mid = ttk.LabelFrame(self, text="Add Transaction")
        frm_mid.pack(fill="x", padx=10, pady=5)

        ttk.Label(frm_mid, text="Customer:").grid(row=0, column=0, padx=6, pady=6, sticky="w")
        self.cmb_customer = ttk.Combobox(frm_mid, width=38, state="readonly", values=[])
        self.cmb_customer.grid(row=0, column=1, padx=6, pady=6, sticky="w")

        ttk.Label(frm_mid, text="Direction:").grid(row=0, column=2, padx=6, pady=6, sticky="w")
        self.cmb_direction = ttk.Combobox(frm_mid, width=10, state="readonly", values=["IN", "OUT"])
        self.cmb_direction.grid(row=0, column=3, padx=6, pady=6, sticky="w")
        self.cmb_direction.set("IN")

        ttk.Label(frm_mid, text="Currency:").grid(row=0, column=4, padx=6, pady=6, sticky="w")
        self.cmb_currency = ttk.Combobox(frm_mid, width=10, state="readonly", values=["IQD", "USD"])
        self.cmb_currency.grid(row=0, column=5, padx=6, pady=6, sticky="w")
        self.cmb_currency.set("IQD")

        ttk.Label(frm_mid, text="Amount:").grid(row=1, column=0, padx=6, pady=6, sticky="w")
        self.ent_amount = ttk.Entry(frm_mid, width=20)
        self.ent_amount.grid(row=1, column=1, padx=6, pady=6, sticky="w")

        ttk.Label(frm_mid, text="Note:").grid(row=1, column=2, padx=6, pady=6, sticky="w")
        self.ent_note = ttk.Entry(frm_mid, width=48)
        self.ent_note.grid(row=1, column=3, padx=6, pady=6, sticky="w", columnspan=3)

        btn_save_tx = ttk.Button(frm_mid, text="Save Transaction", command=self.on_save_transaction)
        btn_save_tx.grid(row=1, column=6, padx=6, pady=6)

        # Bottom frame: Report
        frm_bot = ttk.LabelFrame(self, text="Customer Report")
        frm_bot.pack(fill="both", expand=True, padx=10, pady=10)

        ttk.Label(frm_bot, text="Customer:").grid(row=0, column=0, padx=6, pady=6, sticky="w")
        self.cmb_rep_customer = ttk.Combobox(frm_bot, width=38, state="readonly", values=[])
        self.cmb_rep_customer.grid(row=0, column=1, padx=6, pady=6, sticky="w")

        ttk.Label(frm_bot, text="Currency:").grid(row=0, column=2, padx=6, pady=6, sticky="w")
        self.cmb_rep_currency = ttk.Combobox(frm_bot, width=10, state="readonly", values=["IQD", "USD", "ALL"])
        self.cmb_rep_currency.grid(row=0, column=3, padx=6, pady=6, sticky="w")
        self.cmb_rep_currency.set("ALL")

        btn_show = ttk.Button(frm_bot, text="Show Report", command=self.on_show_report)
        btn_show.grid(row=0, column=4, padx=6, pady=6)

        btn_export = ttk.Button(frm_bot, text="Export to Excel", command=self.on_export_excel)
        btn_export.grid(row=0, column=5, padx=6, pady=6)

        # Report table (Treeview)
        cols = ("Date", "Currency", "In", "Out", "Balance", "Note")
        self.tree = ttk.Treeview(frm_bot, columns=cols, show="headings", height=15)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=120 if c != "Note" else 260, anchor="w")
        self.tree.grid(row=1, column=0, columnspan=6, padx=6, pady=6, sticky="nsew")

        scroll = ttk.Scrollbar(frm_bot, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.grid(row=1, column=6, sticky="ns", pady=6)

        frm_bot.grid_rowconfigure(1, weight=1)
        frm_bot.grid_columnconfigure(1, weight=1)

        # status bar
        self.status = tk.StringVar(value="Ready")
        ttk.Label(self, textvariable=self.status).pack(fill="x", padx=10, pady=(0, 8))

    def refresh_customers(self):
        self.customers = list_customers_db()
        self.cmb_customer["values"] = self.customers
        self.cmb_rep_customer["values"] = self.customers

        # keep selection if possible
        if self.customers:
            if self.cmb_customer.get() not in self.customers:
                self.cmb_customer.set(self.customers[0])
            if self.cmb_rep_customer.get() not in self.customers:
                self.cmb_rep_customer.set(self.customers[0])
        else:
            self.cmb_customer.set("")
            self.cmb_rep_customer.set("")
        self.status.set(f"Customers loaded: {len(self.customers)}")

    def on_add_customer(self):
        name = self.ent_new_customer.get()
        ok, msg = add_customer_db(name)
        if ok:
            self.ent_new_customer.delete(0, tk.END)
            self.refresh_customers()
            messagebox.showinfo("OK", msg)
        else:
            messagebox.showwarning("Warning", msg)

    def on_save_transaction(self):
        cust = self.cmb_customer.get().strip()
        direction = self.cmb_direction.get().strip().upper()
        currency = self.cmb_currency.get().strip().upper()
        note = self.ent_note.get().strip()

        try:
            amount = float(self.ent_amount.get().strip())
        except Exception:
            messagebox.showwarning("Warning", "Amount must be a number")
            return

        ok, msg = add_transaction_db(cust, direction, currency, amount, note)
        if ok:
            self.ent_amount.delete(0, tk.END)
            self.ent_note.delete(0, tk.END)
            self.status.set("Transaction saved")
            messagebox.showinfo("OK", msg)
        else:
            messagebox.showwarning("Warning", msg)

    def _clear_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

    def on_show_report(self):
        cust = self.cmb_rep_customer.get().strip()
        cur = self.cmb_rep_currency.get().strip().upper()
        if not cust:
            messagebox.showwarning("Warning", "Choose a customer")
            return

        self._clear_tree()
        rows = get_report_rows(cust, cur)
        for d, curc, in_amt, out_amt, bal, note in rows:
            in_show = f"{in_amt:.2f}" if isinstance(in_amt, (int, float)) else ""
            out_show = f"{out_amt:.2f}" if isinstance(out_amt, (int, float)) else ""
            self.tree.insert("", "end", values=(d, curc, in_show, out_show, f"{bal:.2f}", note))

        self.status.set(f"Report rows: {len(rows)}")

    def on_export_excel(self):
        cust = self.cmb_rep_customer.get().strip()
        cur = self.cmb_rep_currency.get().strip().upper()
        if not cust:
            messagebox.showwarning("Warning", "Choose a customer")
            return

        default_name = f"customer_report_{cust}_{cur}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx".replace(" ", "_")
        save_to = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel Files", "*.xlsx")],
            initialfile=default_name,
            title="Save Report As"
        )
        if not save_to:
            return

        try:
            export_report_to_excel(cust, cur, Path(save_to))
            messagebox.showinfo("OK", f"Exported:\n{save_to}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

if __name__ == "__main__":
    init_db()
    app = App()
    app.mainloop()

"""
MediDesk - Hospital Patient Record Management System
Academic desktop project using Python, Tkinter and SQLite.

Main capabilities:
    - Patient, doctor, medical record, appointment, prescription and billing modules.
    - Add, view, edit and delete operations where supported by each module.
    - Search every table by all columns or a selected column.
    - Sort visible records by clicking a table heading.
    - Export currently visible search results to CSV.
    - SQLite foreign-key checks and parameterized SQL queries.
    - Detailed reports for appointments and billing.
    - Safe database backup using SQLite's online backup API.

Demo login:
    Username: admin
    Password: admin123

Run:
    python medidesk.py
"""

import hashlib
import csv
import os
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date

DB_NAME = "medidesk.db"


def hash_password(password, salt=None):
    """Return a salted PBKDF2 password hash."""
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return salt.hex() + ":" + digest.hex()


def verify_password(password, stored):
    try:
        salt_hex, digest_hex = stored.split(":", 1)
        salt = bytes.fromhex(salt_hex)
        check = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
        return check.hex() == digest_hex
    except (ValueError, TypeError):
        return False


class Database:
    def __init__(self, filename=DB_NAME):
        self.conn = sqlite3.connect(filename)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.create_tables()
        self.create_demo_user()

    def create_tables(self):
        self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'Staff'
        );

        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            dob TEXT,
            gender TEXT,
            phone TEXT,
            address TEXT,
            blood_group TEXT
        );

        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            specialization TEXT,
            phone TEXT
        );

        CREATE TABLE IF NOT EXISTS medical_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            record_date TEXT NOT NULL,
            diagnosis TEXT,
            allergies TEXT,
            treatment TEXT,
            notes TEXT,
            FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            doctor_id INTEGER NOT NULL,
            appointment_date TEXT NOT NULL,
            appointment_time TEXT,
            reason TEXT,
            status TEXT DEFAULT 'Scheduled',
            FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE,
            FOREIGN KEY(doctor_id) REFERENCES doctors(id) ON DELETE RESTRICT
        );

        CREATE TABLE IF NOT EXISTS prescriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            doctor_id INTEGER,
            prescription_date TEXT NOT NULL,
            medicine TEXT NOT NULL,
            dosage TEXT,
            duration TEXT,
            instructions TEXT,
            FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE,
            FOREIGN KEY(doctor_id) REFERENCES doctors(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            bill_date TEXT NOT NULL,
            description TEXT NOT NULL,
            amount REAL NOT NULL CHECK(amount >= 0),
            payment_status TEXT NOT NULL DEFAULT 'Unpaid',
            FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            action TEXT NOT NULL,
            action_time TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """)
        self.conn.commit()

    def create_demo_user(self):
        row = self.conn.execute(
            "SELECT id FROM users WHERE username = ?", ("admin",)
        ).fetchone()
        if not row:
            self.conn.execute(
                "INSERT INTO users(username, password_hash, role) VALUES (?, ?, ?)",
                ("admin", hash_password("admin123"), "Administrator")
            )
            self.conn.commit()

    def close(self):
        self.conn.close()


class MediDesk(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("MediDesk - Hospital Patient Record System")
        self.geometry("1280x800")
        self.minsize(1020, 680)
        self.db = Database()
        self.current_user = None
        self.configure(bg="#f3f5f8")
        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        self.configure(bg="#f4f7fb")
        self.style.configure(".", font=("Segoe UI", 10))
        self.style.configure("TFrame", background="#f4f7fb")
        self.style.configure("TLabel", background="#f4f7fb", foreground="#243247")
        self.style.configure("TLabelframe", background="#ffffff", bordercolor="#dce4ef")
        self.style.configure("TLabelframe.Label", background="#ffffff",
                             foreground="#173b63", font=("Segoe UI", 10, "bold"))
        self.style.configure("TButton", font=("Segoe UI", 9, "bold"),
                             padding=(12, 8), background="#e7eef7",
                             foreground="#173b63", borderwidth=0)
        self.style.map("TButton",
                       background=[("active", "#d6e5f5"), ("pressed", "#c6d9ee")],
                       foreground=[("disabled", "#94a3b8")])
        self.style.configure("Primary.TButton", background="#1769aa",
                             foreground="#ffffff", padding=(14, 9))
        self.style.map("Primary.TButton",
                       background=[("active", "#12578e"), ("pressed", "#104a79")],
                       foreground=[("active", "#ffffff")])
        self.style.configure("Danger.TButton", background="#fee2e2",
                             foreground="#991b1b", padding=(12, 8))
        self.style.map("Danger.TButton", background=[("active", "#fecaca")])
        self.style.configure("TNotebook", background="#f4f7fb", borderwidth=0,
                             tabmargins=(3, 6, 3, 0))
        self.style.configure("TNotebook.Tab", font=("Segoe UI", 9, "bold"),
                             padding=(13, 10), background="#e8eef6",
                             foreground="#52647a")
        self.style.map("TNotebook.Tab",
                       background=[("selected", "#ffffff"), ("active", "#dce8f5")],
                       foreground=[("selected", "#1769aa"), ("active", "#173b63")])
        self.style.configure("Treeview", rowheight=34, font=("Segoe UI", 9),
                             background="#ffffff", fieldbackground="#ffffff",
                             foreground="#26364a", borderwidth=0)
        self.style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"),
                             background="#eaf0f7", foreground="#27415f",
                             padding=(9, 10), relief="flat")
        self.style.map("Treeview",
                       background=[("selected", "#d7eaff")],
                       foreground=[("selected", "#123c63")])
        self.show_login()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def on_close(self):
        try:
            self.db.conn.commit()
            self.db.close()
        finally:
            self.destroy()

    def clear_window(self):
        for widget in self.winfo_children():
            widget.destroy()

    def show_login(self):
        self.clear_window()
        self.configure(bg="#eef3f9")

        outer = tk.Frame(self, bg="#eef3f9")
        outer.pack(fill="both", expand=True)

        card = tk.Frame(outer, bg="#ffffff", bd=0, highlightthickness=1,
                        highlightbackground="#dce5f0")
        card.place(relx=0.5, rely=0.5, anchor="center", width=790, height=475)

        brand = tk.Frame(card, bg="#123b63", width=315)
        brand.pack(side="left", fill="y")
        brand.pack_propagate(False)
        tk.Label(brand, text="✚", bg="#123b63", fg="#8ed5ff",
                 font=("Segoe UI", 42, "bold")).pack(anchor="w", padx=34, pady=(58, 8))
        tk.Label(brand, text="MediDesk", bg="#123b63", fg="white",
                 font=("Segoe UI", 25, "bold")).pack(anchor="w", padx=34)
        tk.Label(brand, text="Hospital Management\nMade Simple",
                 bg="#123b63", fg="#d6e7f7", justify="left",
                 font=("Segoe UI", 13)).pack(anchor="w", padx=36, pady=(10, 24))
        tk.Frame(brand, bg="#3975a7", height=2, width=70).pack(anchor="w", padx=36)
        tk.Label(brand, text="Patient records  •  Appointments\nDoctors  •  Billing  •  Prescriptions",
                 bg="#123b63", fg="#c2d7ea", justify="left",
                 font=("Segoe UI", 9)).pack(anchor="w", padx=36, pady=22)
        tk.Label(brand, text="SECURE DESKTOP WORKSPACE",
                 bg="#123b63", fg="#8ed5ff",
                 font=("Segoe UI", 8, "bold")).pack(side="bottom", anchor="w",
                                                    padx=36, pady=28)

        panel = tk.Frame(card, bg="#ffffff")
        panel.pack(side="left", fill="both", expand=True, padx=48, pady=42)
        tk.Label(panel, text="Welcome back", bg="#ffffff", fg="#172b43",
                 font=("Segoe UI", 22, "bold")).pack(anchor="w", pady=(8, 4))
        tk.Label(panel, text="Sign in to continue to your workspace.",
                 bg="#ffffff", fg="#718096",
                 font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 28))

        tk.Label(panel, text="USERNAME", bg="#ffffff", fg="#52647a",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        username = ttk.Entry(panel, width=34, font=("Segoe UI", 11))
        username.pack(fill="x", pady=(7, 18), ipady=7)

        tk.Label(panel, text="PASSWORD", bg="#ffffff", fg="#52647a",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        password = ttk.Entry(panel, width=34, show="•", font=("Segoe UI", 11))
        password.pack(fill="x", pady=(7, 22), ipady=7)

        def login(event=None):
            user = username.get().strip()
            pwd = password.get()
            row = self.db.conn.execute(
                "SELECT * FROM users WHERE username = ?", (user,)
            ).fetchone()
            if row and verify_password(pwd, row["password_hash"]):
                self.current_user = row["username"]
                self.current_role = row["role"]
                self.db.conn.execute(
                    "INSERT INTO audit_logs(username, action) VALUES (?, ?)",
                    (self.current_user, "Logged in")
                )
                self.db.conn.commit()
                self.show_main()
            else:
                messagebox.showerror("Login failed",
                                     "Incorrect username or password.", parent=self)
                password.delete(0, "end")
                password.focus_set()

        ttk.Button(panel, text="SIGN IN  →", style="Primary.TButton",
                   command=login).pack(fill="x", ipady=5)
        tk.Label(panel, text="DEMO ACCESS", bg="#ffffff", fg="#718096",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(24, 5))
        tk.Label(panel, text="Username: admin     Password: admin123",
                 bg="#f1f5f9", fg="#52647a", padx=10, pady=10,
                 font=("Segoe UI", 9)).pack(fill="x")
        username.focus_set()
        password.bind("<Return>", login)

    def show_main(self):
        self.clear_window()
        header = tk.Frame(self, bg="#123b63", height=76)
        header.pack(fill="x")
        header.pack_propagate(False)

        brand = tk.Frame(header, bg="#123b63")
        brand.pack(side="left", fill="y", padx=24)
        tk.Label(brand, text="✚  MediDesk", bg="#123b63", fg="#ffffff",
                 font=("Segoe UI", 19, "bold")).pack(anchor="w", pady=(12, 0))
        tk.Label(brand, text="HOSPITAL MANAGEMENT SYSTEM",
                 bg="#123b63", fg="#b9d4eb",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")

        user_area = tk.Frame(header, bg="#123b63")
        user_area.pack(side="right", padx=20, pady=13)
        tk.Label(user_area, text=f"{self.current_user}  ·  {self.current_role}",
                 bg="#1d527f", fg="#ffffff", padx=12, pady=7,
                 font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 12))
        ttk.Button(user_area, text="Logout", command=self.show_login).pack(side="left")

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=18, pady=16)

        self.dashboard_tab = ttk.Frame(self.notebook, padding=18)
        self.patients_tab = ttk.Frame(self.notebook, padding=14)
        self.records_tab = ttk.Frame(self.notebook, padding=14)
        self.doctors_tab = ttk.Frame(self.notebook, padding=14)
        self.appointments_tab = ttk.Frame(self.notebook, padding=14)
        self.prescriptions_tab = ttk.Frame(self.notebook, padding=14)
        self.billing_tab = ttk.Frame(self.notebook, padding=14)
        self.staff_tab = ttk.Frame(self.notebook, padding=14)
        self.reports_tab = ttk.Frame(self.notebook, padding=14)

        for tab, label in [
            (self.dashboard_tab, "Dashboard"),
            (self.patients_tab, "Patients"),
            (self.records_tab, "Medical Records"),
            (self.doctors_tab, "Doctors"),
            (self.appointments_tab, "Appointments"),
            (self.prescriptions_tab, "Prescriptions"),
            (self.billing_tab, "Billing"),
            (self.reports_tab, "Reports & Backup"),
        ]:
            self.notebook.add(tab, text=label)
        if self.current_role == "Administrator":
            self.notebook.add(self.staff_tab, text="Staff Accounts")

        self.build_dashboard()
        self.build_patients()
        self.build_records()
        self.build_doctors()
        self.build_appointments()
        self.build_prescriptions()
        self.build_billing()
        self.build_reports()
        if self.current_role == "Administrator":
            self.build_staff()

    def heading(self, parent, title, subtitle=None):
        ttk.Label(parent, text=title, font=("Segoe UI", 18, "bold")).pack(anchor="w")
        if subtitle:
            ttk.Label(parent, text=subtitle, foreground="#64748b").pack(anchor="w", pady=(3, 12))
        else:
            ttk.Label(parent, text="").pack(pady=4)

    def build_dashboard(self):
        self.heading(self.dashboard_tab, "Hospital Dashboard",
                     "A simple overview of patient and hospital information.")
        cards = ttk.Frame(self.dashboard_tab)
        cards.pack(fill="x", pady=20)
        self.stat_labels = {}
        for key, label in [
            ("patients", "Total Patients"),
            ("doctors", "Total Doctors"),
            ("appointments", "Total Appointments"),
            ("records", "Medical Records"),
            ("unpaid", "Unpaid Bills"),
        ]:
            card = ttk.LabelFrame(cards, text=label, padding=20)
            card.pack(side="left", fill="both", expand=True, padx=7)
            value = ttk.Label(card, text="0", font=("Segoe UI", 25, "bold"), foreground="#174a7e")
            value.pack()
            self.stat_labels[key] = value
        quick = ttk.LabelFrame(self.dashboard_tab, text="Find information quickly",
                               padding=16)
        quick.pack(fill="x", pady=(18, 8))
        ttk.Label(
            quick,
            text="Open any management tab and use the Find records box above its table. "
                 "Search by patient name, patient ID, phone number, doctor, medicine, "
                 "appointment date, payment status or any other displayed value.",
            wraplength=900, justify="left"
        ).pack(anchor="w")
        ttk.Label(
            quick,
            text="Tip: Search across all displayed columns, click a heading to sort, "
                 "or use Export CSV to save the visible results.",
            wraplength=900, justify="left", foreground="#1769aa"
        ).pack(anchor="w", pady=(8, 0))

        # Dashboard statistics are refreshed automatically after data changes.
        self.refresh_dashboard()

    def refresh_dashboard(self):
        if not hasattr(self, "stat_labels"):
            return
        queries = {
            "patients": "SELECT COUNT(*) FROM patients",
            "doctors": "SELECT COUNT(*) FROM doctors",
            "appointments": "SELECT COUNT(*) FROM appointments",
            "records": "SELECT COUNT(*) FROM medical_records",
            "unpaid": "SELECT COUNT(*) FROM bills WHERE payment_status='Unpaid'",
        }
        for key, sql in queries.items():
            self.stat_labels[key].config(text=str(self.db.conn.execute(sql).fetchone()[0]))

    def make_tree(self, parent, columns, headings):
        """
        Build a searchable, sortable data table.

        Features:
        - Search across every column or one selected column.
        - Clear search without reloading the database.
        - Click a column heading to sort ascending/descending.
        - Show how many records match the current search.
        - Export the currently visible results to CSV.
        - Alternating row colours for easier reading.
        """
        outer = ttk.Frame(parent)
        outer.pack(fill="both", expand=True, pady=(8, 5))

        # Search and export toolbar
        search_bar = ttk.Frame(outer)
        search_bar.pack(fill="x", pady=(0, 8))

        ttk.Label(search_bar, text="Find records:",
                  font=("Segoe UI", 9, "bold")).pack(side="left")

        search_var = tk.StringVar()
        search_entry = ttk.Entry(search_bar, textvariable=search_var, width=30)
        search_entry.pack(side="left", padx=(8, 6), ipady=4)

        clear_button = ttk.Button(search_bar, text="Clear")
        clear_button.pack(side="left", padx=4)

        count_label = ttk.Label(search_bar, text="0 records",
                                foreground="#64748b")
        count_label.pack(side="left", padx=10)

        export_button = ttk.Button(search_bar, text="Export CSV")
        export_button.pack(side="right")

        # Table and scrollbars
        table_frame = ttk.Frame(outer)
        table_frame.pack(fill="both", expand=True)

        tree = ttk.Treeview(table_frame, columns=columns, show="headings",
                            selectmode="browse")
        tree.tag_configure("odd", background="#f4f8fd")
        tree.tag_configure("even", background="#ffffff")

        for col, heading in zip(columns, headings):
            tree.heading(col, text=heading)
            tree.column(col, width=145, minwidth=80, anchor="w", stretch=True)

        yscroll = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        xscroll = ttk.Scrollbar(table_frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)

        tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        # Keep a registry of all rows so filtering can hide and restore rows
        # without querying the database again or losing search results.
        tree._all_row_ids = []
        tree._sort_state = {}

        original_insert = tree.insert
        original_delete = tree.delete

        def tracked_insert(parent_id, index, *args, **kwargs):
            if "tags" not in kwargs:
                row_number = len(tree._all_row_ids)
                kwargs["tags"] = ("even" if row_number % 2 == 0 else "odd",)
            item_id = original_insert(parent_id, index, *args, **kwargs)
            if parent_id == "":
                tree._all_row_ids.append(item_id)
            return item_id

        def tracked_delete(*item_ids):
            # Remove permanently deleted items from our row registry.
            for item_id in item_ids:
                if item_id in tree._all_row_ids:
                    tree._all_row_ids.remove(item_id)
            return original_delete(*item_ids)

        tree.insert = tracked_insert
        tree.delete = tracked_delete

        def visible_items():
            return [iid for iid in tree._all_row_ids if tree.exists(iid)]

        def apply_search(*_):
            term = search_var.get().strip().casefold()
            visible_count = 0
            for iid in visible_items():
                values = tree.item(iid, "values")
                searchable = [str(value).casefold() for value in values]
                matched = (not term) or any(term in value for value in searchable)
                if matched:
                    tree.reattach(iid, "", "end")
                    visible_count += 1
                else:
                    tree.detach(iid)

            total = len(visible_items())
            count_label.config(text=f"{visible_count} of {total} records")
            if visible_count == 0 and total:
                count_label.config(text=f"No matches · {total} total")

        def clear_search():
            search_var.set("")
            apply_search()
            search_entry.focus_set()

        def sort_by(column):
            current_descending = tree._sort_state.get(column, False)
            current_items = [iid for iid in tree.get_children("")]
            try:
                current_items.sort(
                    key=lambda iid: float(tree.set(iid, column))
                    if str(tree.set(iid, column)).replace(".", "", 1).isdigit()
                    else str(tree.set(iid, column)).casefold(),
                    reverse=current_descending
                )
            except (ValueError, TypeError):
                current_items.sort(
                    key=lambda iid: str(tree.set(iid, column)).casefold(),
                    reverse=current_descending
                )

            for position, iid in enumerate(current_items):
                tree.move(iid, "", position)
            tree._sort_state[column] = not current_descending

        def export_visible():
            items = tree.get_children("")
            if not items:
                messagebox.showinfo("Nothing to export",
                                    "There are no visible records to export.",
                                    parent=self)
                return

            filename = filedialog.asksaveasfilename(
                parent=self,
                title="Export table to CSV",
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
                initialfile="medidesk_export.csv"
            )
            if not filename:
                return

            try:
                with open(filename, "w", newline="", encoding="utf-8-sig") as file:
                    writer = csv.writer(file)
                    writer.writerow(headings)
                    for iid in items:
                        writer.writerow(tree.item(iid, "values"))
                messagebox.showinfo("Export complete",
                                    f"Exported {len(items)} records successfully.",
                                    parent=self)
            except OSError as exc:
                messagebox.showerror("Export failed", str(exc), parent=self)

        search_var.trace_add("write", apply_search)
        search_entry.bind("<Escape>", lambda event: clear_search())
        search_entry.bind("<Return>", apply_search)
        clear_button.configure(command=clear_search)
        export_button.configure(command=export_visible)

        # Click any heading to sort the current visible results.
        for col in columns:
            tree.heading(col, command=lambda c=col: sort_by(c))

        # Useful keyboard shortcuts while a table is active.
        tree.bind("<Control-f>", lambda event: (search_entry.focus_set(), "break"))
        search_entry.bind("<Control-a>", lambda event: (
            search_entry.select_range(0, "end"), "break"
        ))

        tree.search_entry = search_entry
        tree.search_var = search_var
        tree.search_count_label = count_label
        tree.apply_search = apply_search
        tree.clear_search = clear_search
        tree.export_visible = export_visible

        return tree

    def selected_id(self, tree):
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Select a row", "Please select a record first.")
            return None
        return int(tree.item(selected[0], "values")[0])

    def bind_tree_edit(self, tree, callback):
        """Allow users to open the edit form by double-clicking a table row."""
        tree.bind("<Double-1>", lambda event: callback())

    def clear_tree(self, tree):
        """Remove every row, including rows currently hidden by search filtering."""
        # Treeview.get_children() returns only attached (visible) rows. Search
        # filtering uses detach(), so hidden rows must be cleared via our registry.
        all_ids = list(getattr(tree, "_all_row_ids", []))
        if all_ids:
            tree.delete(*all_ids)
        else:
            # Fallback for a Treeview that was not created by make_tree().
            visible_ids = list(tree.get_children(""))
            if visible_ids:
                tree.delete(*visible_ids)

    def build_patients(self):
        self.heading(self.patients_tab, "Patient Management",
                     "Add, search, update and delete patient details.")
        toolbar = ttk.Frame(self.patients_tab)
        toolbar.pack(fill="x", pady=5)
        ttk.Button(toolbar, text="Add Patient", style="Primary.TButton",
                   command=self.patient_dialog).pack(side="right")
        self.patient_tree = self.make_tree(
            self.patients_tab,
            ("id", "code", "name", "dob", "gender", "phone", "blood"),
            ("DB ID", "Patient ID", "Full Name", "Date of Birth", "Gender", "Phone", "Blood Group")
        )
        actions = ttk.Frame(self.patients_tab)
        actions.pack(fill="x")
        ttk.Button(actions, text="Update Selected", command=self.edit_patient).pack(side="left", padx=(0, 6))
        ttk.Button(actions, text="Delete Selected", command=self.delete_patient).pack(side="left")
        self.bind_tree_edit(self.patient_tree, self.edit_patient)
        self.load_patients()

    def load_patients(self):
        self.clear_tree(self.patient_tree)
        rows = self.db.conn.execute(
            """SELECT id, patient_code, name, dob, gender, phone, blood_group
               FROM patients ORDER BY id DESC"""
        ).fetchall()
        for row in rows:
            self.patient_tree.insert("", "end", values=tuple(row))
        self.refresh_dashboard()

    def patient_dialog(self, patient_id=None):
        row = None
        if patient_id is not None:
            row = self.db.conn.execute("SELECT * FROM patients WHERE id=?", (patient_id,)).fetchone()
        win = tk.Toplevel(self)
        win.title("Update Patient" if row else "Register Patient")
        win.transient(self)
        win.grab_set()
        win.resizable(False, False)
        form = ttk.Frame(win, padding=20)
        form.pack(fill="both", expand=True)
        fields = [
            ("Full name *", "name"),
            ("Date of birth (YYYY-MM-DD)", "dob"),
            ("Gender", "gender"),
            ("Phone number", "phone"),
            ("Address", "address"),
            ("Blood group", "blood_group"),
        ]
        entries = {}
        for r, (label, key) in enumerate(fields):
            ttk.Label(form, text=label).grid(row=r, column=0, sticky="w", padx=5, pady=6)
            entry = ttk.Entry(form, width=34)
            entry.grid(row=r, column=1, padx=5, pady=6)
            if row:
                entry.insert(0, row[key] or "")
            entries[key] = entry
        ttk.Label(form, text="* Required field", foreground="#64748b").grid(
            row=len(fields), column=0, columnspan=2, sticky="w", pady=5
        )

        def save():
            data = {key: entry.get().strip() for key, entry in entries.items()}
            if not data["name"]:
                messagebox.showerror("Missing information", "Please enter the patient's name.", parent=win)
                return
            if data["dob"]:
                try:
                    date.fromisoformat(data["dob"])
                except ValueError:
                    messagebox.showerror("Invalid date", "Use YYYY-MM-DD for date of birth.", parent=win)
                    return
            try:
                if row:
                    self.db.conn.execute(
                        """UPDATE patients SET name=?, dob=?, gender=?, phone=?, address=?, blood_group=?
                           WHERE id=?""",
                        (*data.values(), patient_id)
                    )
                else:
                    code = self.next_patient_code()
                    self.db.conn.execute(
                        """INSERT INTO patients(patient_code, name, dob, gender, phone, address, blood_group)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (code, *data.values())
                    )
                self.db.conn.commit()
                win.destroy()
                self.load_patients()
                self.refresh_record_patient_choices()
                self.refresh_appointment_choices()
                self.refresh_prescription_bill_choices()
                messagebox.showinfo("Success", "Patient information saved successfully.")
            except sqlite3.Error as exc:
                messagebox.showerror("Database error", f"Could not save patient information.\n{exc}", parent=win)

        ttk.Button(form, text="Save", command=save).grid(
            row=len(fields)+1, column=0, columnspan=2, sticky="ew", pady=12
        )

    def next_patient_code(self):
        last = self.db.conn.execute("SELECT MAX(id) FROM patients").fetchone()[0] or 0
        return f"P{last + 1:04d}"

    def edit_patient(self):
        pid = self.selected_id(self.patient_tree)
        if pid is not None:
            self.patient_dialog(pid)

    def delete_patient(self):
        pid = self.selected_id(self.patient_tree)
        if pid is None:
            return
        if messagebox.askyesno("Confirm delete", "Delete this patient and their medical records and appointments?"):
            try:
                self.db.conn.execute("DELETE FROM patients WHERE id=?", (pid,))
                self.db.conn.commit()
                self.load_patients()
                self.refresh_record_patient_choices()
                self.refresh_appointment_choices()
                self.refresh_prescription_bill_choices()
            except sqlite3.Error as exc:
                messagebox.showerror("Database error", str(exc))

    def build_records(self):
        self.heading(self.records_tab, "Medical Records",
                     "Add and view diagnosis, allergies and treatment information.")
        form = ttk.LabelFrame(self.records_tab, text="Add Medical Record", padding=10)
        form.pack(fill="x", pady=5)
        ttk.Label(form, text="Patient:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.record_patient = ttk.Combobox(form, state="readonly", width=30)
        self.record_patient.grid(row=0, column=1, padx=5, pady=5)
        self.record_patient_map = {}
        fields = [("Diagnosis", "diagnosis"), ("Allergies", "allergies"),
                  ("Treatment", "treatment"), ("Notes", "notes")]
        self.record_entries = {}
        for index, (label, key) in enumerate(fields, start=1):
            ttk.Label(form, text=label + ":").grid(row=index, column=0, padx=5, pady=4, sticky="w")
            entry = ttk.Entry(form, width=55)
            entry.grid(row=index, column=1, padx=5, pady=4, sticky="ew")
            self.record_entries[key] = entry
        ttk.Button(form, text="Save Medical Record", command=self.save_medical_record).grid(
            row=5, column=0, columnspan=2, sticky="ew", padx=5, pady=8
        )
        self.record_tree = self.make_tree(
            self.records_tab, ("id", "patient", "date", "diagnosis", "allergies", "treatment"),
            ("ID", "Patient", "Date", "Diagnosis", "Allergies", "Treatment")
        )
        record_actions = ttk.Frame(self.records_tab)
        record_actions.pack(fill="x")
        ttk.Button(record_actions, text="Edit Selected Record", command=self.edit_medical_record).pack(side="left", padx=(0, 6))
        ttk.Button(record_actions, text="Delete Selected Record", command=self.delete_medical_record).pack(side="left", padx=(0, 6))
        self.bind_tree_edit(self.record_tree, self.edit_medical_record)
        self.refresh_record_patient_choices()
        self.load_records()

    def refresh_record_patient_choices(self):
        if not hasattr(self, "record_patient"):
            return
        rows = self.db.conn.execute("SELECT id, patient_code, name FROM patients ORDER BY name").fetchall()
        self.record_patient_map = {f"{r['patient_code']} - {r['name']}": r["id"] for r in rows}
        self.record_patient["values"] = list(self.record_patient_map.keys())
        if self.record_patient_map and not self.record_patient.get():
            self.record_patient.current(0)

    def save_medical_record(self):
        patient_key = self.record_patient.get()
        if patient_key not in self.record_patient_map:
            messagebox.showwarning("Select patient", "Please register and select a patient first.")
            return
        data = {key: entry.get().strip() for key, entry in self.record_entries.items()}
        if not data["diagnosis"]:
            messagebox.showwarning("Missing information", "Please enter a diagnosis.")
            return
        try:
            self.db.conn.execute(
                """INSERT INTO medical_records(patient_id, record_date, diagnosis, allergies, treatment, notes)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (self.record_patient_map[patient_key], date.today().isoformat(),
                 data["diagnosis"], data["allergies"], data["treatment"], data["notes"])
            )
            self.db.conn.commit()
            for entry in self.record_entries.values():
                entry.delete(0, "end")
            self.load_records()
            messagebox.showinfo("Saved", "Medical record saved successfully.")
        except sqlite3.Error as exc:
            messagebox.showerror("Database error", str(exc))

    def load_records(self):
        if not hasattr(self, "record_tree"):
            return
        self.clear_tree(self.record_tree)
        rows = self.db.conn.execute(
            """SELECT m.id, p.name, m.record_date, m.diagnosis, m.allergies, m.treatment
               FROM medical_records m JOIN patients p ON p.id=m.patient_id
               ORDER BY m.id DESC"""
        ).fetchall()
        for row in rows:
            self.record_tree.insert("", "end", values=tuple(row))
        self.refresh_dashboard()
        self.refresh_reports()

    def edit_medical_record(self):
        record_id = self.selected_id(self.record_tree)
        if record_id is None:
            return
        row = self.db.conn.execute("SELECT * FROM medical_records WHERE id=?", (record_id,)).fetchone()
        if not row:
            messagebox.showerror("Not found", "This medical record no longer exists.")
            self.load_records()
            return

        win = tk.Toplevel(self)
        win.title(f"Edit Medical Record #{record_id}")
        win.transient(self)
        win.grab_set()
        form = ttk.Frame(win, padding=18)
        form.pack(fill="both", expand=True)

        patient_map = self._patient_choices()
        patient_rows = self.db.conn.execute("SELECT id, patient_code, name FROM patients ORDER BY name").fetchall()
        patient_labels = [f"{r['patient_code']} - {r['name']}" for r in patient_rows]
        reverse_patients = {r["id"]: f"{r['patient_code']} - {r['name']}" for r in patient_rows}

        ttk.Label(form, text="Patient").grid(row=0, column=0, sticky="w", padx=5, pady=6)
        patient_box = ttk.Combobox(form, state="readonly", width=48, values=patient_labels)
        patient_box.grid(row=0, column=1, padx=5, pady=6)
        patient_box.set(reverse_patients.get(row["patient_id"], ""))

        fields = [("Record date (YYYY-MM-DD)", "record_date"), ("Diagnosis *", "diagnosis"),
                  ("Allergies", "allergies"), ("Treatment", "treatment"), ("Notes", "notes")]
        widgets = {}
        for i, (label, key) in enumerate(fields, start=1):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w", padx=5, pady=6)
            entry = ttk.Entry(form, width=50)
            entry.grid(row=i, column=1, padx=5, pady=6)
            entry.insert(0, row[key] or "")
            widgets[key] = entry

        def save():
            patient_label = patient_box.get()
            patient_id = patient_map.get(patient_label)
            values = {key: widget.get().strip() for key, widget in widgets.items()}
            if not patient_id or not values["diagnosis"]:
                messagebox.showwarning("Missing information", "Select a patient and enter a diagnosis.", parent=win)
                return
            try:
                date.fromisoformat(values["record_date"])
            except ValueError:
                messagebox.showerror("Invalid date", "Use YYYY-MM-DD for the record date.", parent=win)
                return
            try:
                self.db.conn.execute(
                    """UPDATE medical_records SET patient_id=?, record_date=?, diagnosis=?,
                       allergies=?, treatment=?, notes=? WHERE id=?""",
                    (patient_id, values["record_date"], values["diagnosis"], values["allergies"],
                     values["treatment"], values["notes"], record_id)
                )
                self.db.conn.commit()
                win.destroy()
                self.load_records()
                messagebox.showinfo("Updated", "Medical record updated successfully.")
            except sqlite3.Error as exc:
                self.db.conn.rollback()
                messagebox.showerror("Database error", str(exc), parent=win)

        ttk.Button(form, text="Save Changes", command=save).grid(row=len(fields)+1, column=0, columnspan=2, sticky="ew", pady=12)

    def delete_medical_record(self):
        record_id = self.selected_id(self.record_tree)
        if record_id is None:
            return
        if messagebox.askyesno("Confirm delete", "Permanently delete this medical record?"):
            try:
                self.db.conn.execute("DELETE FROM medical_records WHERE id=?", (record_id,))
                self.db.conn.commit()
                self.load_records()
            except sqlite3.Error as exc:
                self.db.conn.rollback()
                messagebox.showerror("Database error", str(exc))

    def build_doctors(self):
        self.heading(self.doctors_tab, "Doctor Management", "Add and view basic doctor information.")
        form = ttk.LabelFrame(self.doctors_tab, text="Add Doctor", padding=10)
        form.pack(fill="x", pady=5)
        self.doctor_name = ttk.Entry(form, width=25)
        self.doctor_specialty = ttk.Entry(form, width=25)
        self.doctor_phone = ttk.Entry(form, width=20)
        for col, (label, widget) in enumerate([
            ("Doctor name *", self.doctor_name),
            ("Specialization", self.doctor_specialty),
            ("Phone", self.doctor_phone)
        ]):
            ttk.Label(form, text=label).grid(row=0, column=col, sticky="w", padx=5)
            widget.grid(row=1, column=col, padx=5, pady=5)
        ttk.Button(form, text="Add Doctor", command=self.add_doctor).grid(
            row=1, column=3, padx=8
        )
        self.doctor_tree = self.make_tree(
            self.doctors_tab, ("id", "name", "specialization", "phone"),
            ("ID", "Doctor Name", "Specialization", "Phone")
        )
        doctor_actions = ttk.Frame(self.doctors_tab)
        doctor_actions.pack(fill="x")
        ttk.Button(doctor_actions, text="Edit Selected Doctor", command=self.edit_doctor).pack(side="left", padx=(0, 6))
        ttk.Button(doctor_actions, text="Delete Selected Doctor", command=self.delete_doctor).pack(side="left")
        self.bind_tree_edit(self.doctor_tree, self.edit_doctor)
        self.load_doctors()

    def add_doctor(self):
        name = self.doctor_name.get().strip()
        if not name:
            messagebox.showwarning("Missing information", "Please enter the doctor's name.")
            return
        try:
            self.db.conn.execute(
                "INSERT INTO doctors(name, specialization, phone) VALUES (?, ?, ?)",
                (name, self.doctor_specialty.get().strip(), self.doctor_phone.get().strip())
            )
            self.db.conn.commit()
            for entry in (self.doctor_name, self.doctor_specialty, self.doctor_phone):
                entry.delete(0, "end")
            self.load_doctors()
            self.refresh_appointment_choices()
            self.refresh_prescription_bill_choices()
            self.refresh_dashboard()
            messagebox.showinfo("Saved", "Doctor information saved successfully.")
        except sqlite3.Error as exc:
            self.db.conn.rollback()
            messagebox.showerror("Database error", f"Could not save doctor information.\\n{exc}")

    def load_doctors(self):
        self.clear_tree(self.doctor_tree)
        rows = self.db.conn.execute(
            "SELECT id, name, specialization, phone FROM doctors ORDER BY name"
        ).fetchall()
        for row in rows:
            self.doctor_tree.insert("", "end", values=tuple(row))

    def edit_doctor(self):
        doctor_id = self.selected_id(self.doctor_tree)
        if doctor_id is None:
            return
        row = self.db.conn.execute("SELECT * FROM doctors WHERE id=?", (doctor_id,)).fetchone()
        if not row:
            self.load_doctors()
            messagebox.showerror("Not found", "Doctor record not found.")
            return
        win = tk.Toplevel(self)
        win.title(f"Edit Doctor #{doctor_id}")
        win.transient(self)
        win.grab_set()
        form = ttk.Frame(win, padding=18)
        form.pack(fill="both", expand=True)
        entries = {}
        for i, (label, key) in enumerate([("Doctor name *", "name"), ("Specialization", "specialization"), ("Phone", "phone")]):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w", padx=5, pady=7)
            entry = ttk.Entry(form, width=38)
            entry.grid(row=i, column=1, padx=5, pady=7)
            entry.insert(0, row[key] or "")
            entries[key] = entry

        def save():
            data = {key: entry.get().strip() for key, entry in entries.items()}
            if not data["name"]:
                messagebox.showwarning("Required", "Doctor name is required.", parent=win)
                return
            try:
                self.db.conn.execute("UPDATE doctors SET name=?, specialization=?, phone=? WHERE id=?",
                                     (data["name"], data["specialization"], data["phone"], doctor_id))
                self.db.conn.commit()
                win.destroy()
                self.load_doctors()
                self.refresh_appointment_choices()
                self.refresh_prescription_bill_choices()
                self.load_appointments()
                messagebox.showinfo("Updated", "Doctor information updated.")
            except sqlite3.Error as exc:
                self.db.conn.rollback()
                messagebox.showerror("Database error", str(exc), parent=win)

        ttk.Button(form, text="Save Changes", command=save).grid(row=3, column=0, columnspan=2, sticky="ew", pady=10)

    def delete_doctor(self):
        did = self.selected_id(self.doctor_tree)
        if did is None:
            return
        if not messagebox.askyesno("Confirm delete", "Delete this doctor?"):
            return
        try:
            self.db.conn.execute("DELETE FROM doctors WHERE id=?", (did,))
            self.db.conn.commit()
            self.load_doctors()
            self.refresh_appointment_choices()
            self.refresh_dashboard()
        except sqlite3.IntegrityError:
            messagebox.showerror("Cannot delete", "This doctor has appointments. Remove those appointments first.")

    def build_appointments(self):
        self.heading(self.appointments_tab, "Appointment Management",
                     "Schedule appointments between registered patients and doctors.")
        form = ttk.LabelFrame(self.appointments_tab, text="Schedule Appointment", padding=10)
        form.pack(fill="x", pady=5)
        ttk.Label(form, text="Patient").grid(row=0, column=0, sticky="w", padx=5)
        self.app_patient = ttk.Combobox(form, state="readonly", width=28)
        self.app_patient.grid(row=1, column=0, padx=5, pady=5)
        ttk.Label(form, text="Doctor").grid(row=0, column=1, sticky="w", padx=5)
        self.app_doctor = ttk.Combobox(form, state="readonly", width=28)
        self.app_doctor.grid(row=1, column=1, padx=5, pady=5)
        ttk.Label(form, text="Date (YYYY-MM-DD)").grid(row=0, column=2, sticky="w", padx=5)
        self.app_date = ttk.Entry(form, width=16)
        self.app_date.grid(row=1, column=2, padx=5, pady=5)
        self.app_date.insert(0, date.today().isoformat())
        ttk.Label(form, text="Time").grid(row=0, column=3, sticky="w", padx=5)
        self.app_time = ttk.Entry(form, width=12)
        self.app_time.grid(row=1, column=3, padx=5, pady=5)
        ttk.Label(form, text="Reason").grid(row=2, column=0, sticky="w", padx=5)
        self.app_reason = ttk.Entry(form, width=55)
        self.app_reason.grid(row=3, column=0, columnspan=3, sticky="ew", padx=5, pady=5)
        ttk.Button(form, text="Save Appointment", command=self.save_appointment).grid(
            row=3, column=3, padx=5
        )
        self.app_patient_map = {}
        self.app_doctor_map = {}
        self.app_tree = self.make_tree(
            self.appointments_tab,
            ("id", "patient", "doctor", "date", "time", "reason", "status"),
            ("ID", "Patient", "Doctor", "Date", "Time", "Reason", "Status")
        )
        appointment_actions = ttk.Frame(self.appointments_tab)
        appointment_actions.pack(fill="x")
        ttk.Button(appointment_actions, text="Edit Selected Appointment", command=self.edit_appointment).pack(side="left", padx=(0, 6))
        ttk.Button(appointment_actions, text="Delete Selected Appointment", command=self.delete_appointment).pack(side="left")
        self.bind_tree_edit(self.app_tree, self.edit_appointment)
        self.refresh_appointment_choices()
        self.load_appointments()

    def refresh_appointment_choices(self):
        if not hasattr(self, "app_patient"):
            return
        patients = self.db.conn.execute(
            "SELECT id, patient_code, name FROM patients ORDER BY name"
        ).fetchall()
        doctors = self.db.conn.execute(
            "SELECT id, name, specialization FROM doctors ORDER BY name"
        ).fetchall()
        self.app_patient_map = {f"{r['patient_code']} - {r['name']}": r["id"] for r in patients}
        self.app_doctor_map = {
            f"{r['name']} ({r['specialization'] or 'General'})": r["id"] for r in doctors
        }
        self.app_patient["values"] = list(self.app_patient_map.keys())
        self.app_doctor["values"] = list(self.app_doctor_map.keys())
        if self.app_patient_map and not self.app_patient.get():
            self.app_patient.current(0)
        if self.app_doctor_map and not self.app_doctor.get():
            self.app_doctor.current(0)

    def save_appointment(self):
        patient = self.app_patient.get()
        doctor = self.app_doctor.get()
        if patient not in self.app_patient_map or doctor not in self.app_doctor_map:
            messagebox.showwarning("Missing information", "Please add and select a patient and a doctor.")
            return
        try:
            date.fromisoformat(self.app_date.get().strip())
        except ValueError:
            messagebox.showerror("Invalid date", "Enter the appointment date as YYYY-MM-DD.")
            return
        try:
            self.db.conn.execute(
                """INSERT INTO appointments(patient_id, doctor_id, appointment_date, appointment_time, reason)
                   VALUES (?, ?, ?, ?, ?)""",
                (self.app_patient_map[patient], self.app_doctor_map[doctor],
                 self.app_date.get().strip(), self.app_time.get().strip(), self.app_reason.get().strip())
            )
            self.db.conn.commit()
            self.app_reason.delete(0, "end")
            self.app_time.delete(0, "end")
            self.load_appointments()
            messagebox.showinfo("Saved", "Appointment saved successfully.")
        except sqlite3.Error as exc:
            self.db.conn.rollback()
            messagebox.showerror("Database error", f"Could not save appointment.\\n{exc}")

    def load_appointments(self):
        if not hasattr(self, "app_tree"):
            return
        self.clear_tree(self.app_tree)
        rows = self.db.conn.execute(
            """SELECT a.id, p.name, d.name, a.appointment_date, a.appointment_time,
                      a.reason, a.status
               FROM appointments a
               JOIN patients p ON p.id=a.patient_id
               JOIN doctors d ON d.id=a.doctor_id
               ORDER BY a.appointment_date DESC, a.appointment_time"""
        ).fetchall()
        for row in rows:
            self.app_tree.insert("", "end", values=tuple(row))
        self.refresh_dashboard()
        self.refresh_reports()

    def edit_appointment(self):
        appointment_id = self.selected_id(self.app_tree)
        if appointment_id is None:
            return
        row = self.db.conn.execute("SELECT * FROM appointments WHERE id=?", (appointment_id,)).fetchone()
        if not row:
            self.load_appointments()
            messagebox.showerror("Not found", "Appointment not found.")
            return
        win = tk.Toplevel(self)
        win.title(f"Edit Appointment #{appointment_id}")
        win.transient(self)
        win.grab_set()
        form = ttk.Frame(win, padding=18)
        form.pack(fill="both", expand=True)

        patients = self.db.conn.execute("SELECT id, patient_code, name FROM patients ORDER BY name").fetchall()
        doctors = self.db.conn.execute("SELECT id, name, specialization FROM doctors ORDER BY name").fetchall()
        pmap = {f"{r['patient_code']} - {r['name']}": r["id"] for r in patients}
        dmap = {f"{r['name']} ({r['specialization'] or 'General'})": r["id"] for r in doctors}
        prev_p = next((label for label, value in pmap.items() if value == row["patient_id"]), "")
        prev_d = next((label for label, value in dmap.items() if value == row["doctor_id"]), "")

        ttk.Label(form, text="Patient").grid(row=0, column=0, sticky="w", padx=5, pady=6)
        patient_box = ttk.Combobox(form, state="readonly", width=42, values=list(pmap))
        patient_box.grid(row=0, column=1, padx=5, pady=6)
        patient_box.set(prev_p)
        ttk.Label(form, text="Doctor").grid(row=1, column=0, sticky="w", padx=5, pady=6)
        doctor_box = ttk.Combobox(form, state="readonly", width=42, values=list(dmap))
        doctor_box.grid(row=1, column=1, padx=5, pady=6)
        doctor_box.set(prev_d)

        fields = [("Date (YYYY-MM-DD)", "appointment_date"), ("Time", "appointment_time"),
                  ("Reason", "reason"), ("Status", "status")]
        widgets = {}
        for i, (label, key) in enumerate(fields, start=2):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w", padx=5, pady=6)
            if key == "status":
                widget = ttk.Combobox(form, state="readonly", width=40,
                                      values=["Scheduled", "Completed", "Cancelled", "No Show"])
                widget.set(row[key] or "Scheduled")
            else:
                widget = ttk.Entry(form, width=43)
                widget.insert(0, row[key] or "")
            widget.grid(row=i, column=1, padx=5, pady=6)
            widgets[key] = widget

        def save():
            values = {key: widget.get().strip() for key, widget in widgets.items()}
            if patient_box.get() not in pmap or doctor_box.get() not in dmap:
                messagebox.showwarning("Required", "Select a patient and doctor.", parent=win)
                return
            try:
                date.fromisoformat(values["appointment_date"])
            except ValueError:
                messagebox.showerror("Invalid date", "Use YYYY-MM-DD.", parent=win)
                return
            try:
                self.db.conn.execute(
                    """UPDATE appointments SET patient_id=?, doctor_id=?, appointment_date=?,
                       appointment_time=?, reason=?, status=? WHERE id=?""",
                    (pmap[patient_box.get()], dmap[doctor_box.get()], values["appointment_date"],
                     values["appointment_time"], values["reason"], values["status"], appointment_id)
                )
                self.db.conn.commit()
                win.destroy()
                self.load_appointments()
                messagebox.showinfo("Updated", "Appointment updated successfully.")
            except sqlite3.Error as exc:
                self.db.conn.rollback()
                messagebox.showerror("Database error", str(exc), parent=win)

        ttk.Button(form, text="Save Changes", command=save).grid(row=6, column=0, columnspan=2, sticky="ew", pady=12)

    def delete_appointment(self):
        aid = self.selected_id(self.app_tree)
        if aid is None:
            return
        if messagebox.askyesno("Confirm delete", "Delete this appointment?"):
            self.db.conn.execute("DELETE FROM appointments WHERE id=?", (aid,))
            self.db.conn.commit()
            self.load_appointments()


    def _patient_choices(self):
        rows = self.db.conn.execute("SELECT id, patient_code, name FROM patients ORDER BY name").fetchall()
        return {f"{r['patient_code']} - {r['name']}": r['id'] for r in rows}

    def refresh_prescription_bill_choices(self):
        choices = list(self._patient_choices())
        if hasattr(self, "rx_patient"):
            self.rx_patient_map = self._patient_choices()
            self.rx_patient["values"] = choices
        if hasattr(self, "bill_patient"):
            self.bill_patient_map = self._patient_choices()
            self.bill_patient["values"] = choices
        if hasattr(self, "rx_doctor"):
            doctors = self.db.conn.execute("SELECT id, name FROM doctors ORDER BY name").fetchall()
            self.rx_doctor_map = {r["name"]: r["id"] for r in doctors}
            self.rx_doctor["values"] = list(self.rx_doctor_map)

    def build_prescriptions(self):
        self.heading(self.prescriptions_tab, "Prescription Management", "Record medicines prescribed to registered patients.")
        form = ttk.LabelFrame(self.prescriptions_tab, text="Add Prescription", padding=10)
        form.pack(fill="x", pady=5)
        self.rx_patient = ttk.Combobox(form, state="readonly", width=28)
        self.rx_doctor = ttk.Combobox(form, state="readonly", width=28)
        self.rx_medicine = ttk.Entry(form, width=28)
        self.rx_dosage = ttk.Entry(form, width=18)
        self.rx_duration = ttk.Entry(form, width=18)
        self.rx_instructions = ttk.Entry(form, width=40)
        self.rx_patient_map = self._patient_choices()
        docs = self.db.conn.execute("SELECT id, name FROM doctors ORDER BY name").fetchall()
        self.rx_doctor_map = {r['name']: r['id'] for r in docs}
        self.rx_patient['values'] = list(self.rx_patient_map)
        self.rx_doctor['values'] = list(self.rx_doctor_map)
        fields = [("Patient", self.rx_patient), ("Doctor (optional)", self.rx_doctor), ("Medicine *", self.rx_medicine),
                  ("Dosage", self.rx_dosage), ("Duration", self.rx_duration), ("Instructions", self.rx_instructions)]
        for i, (label, widget) in enumerate(fields):
            row, col = divmod(i, 3)
            ttk.Label(form, text=label).grid(row=row*2, column=col, sticky="w", padx=5, pady=(4,0))
            widget.grid(row=row*2+1, column=col, sticky="ew", padx=5, pady=4)
        ttk.Button(form, text="Save Prescription", command=self.save_prescription).grid(row=4, column=2, sticky="e", padx=5, pady=6)
        self.rx_tree = self.make_tree(self.prescriptions_tab, ("id","patient","doctor","date","medicine","dosage","duration"),
                                      ("ID","Patient","Doctor","Date","Medicine","Dosage","Duration"))
        rx_actions = ttk.Frame(self.prescriptions_tab)
        rx_actions.pack(fill="x")
        ttk.Button(rx_actions, text="Edit Selected Prescription", command=self.edit_prescription).pack(side="left", padx=(0, 6))
        ttk.Button(rx_actions, text="Delete Selected Prescription", command=self.delete_prescription).pack(side="left", padx=(0, 6))
        self.bind_tree_edit(self.rx_tree, self.edit_prescription)
        self.load_prescriptions()

    def save_prescription(self):
        patient = self.rx_patient.get(); medicine = self.rx_medicine.get().strip()
        if patient not in self.rx_patient_map or not medicine:
            messagebox.showwarning("Missing information", "Select a patient and enter a medicine name."); return
        doctor_id = self.rx_doctor_map.get(self.rx_doctor.get())
        try:
            self.db.conn.execute("""INSERT INTO prescriptions(patient_id, doctor_id, prescription_date, medicine, dosage, duration, instructions)
                VALUES (?, ?, ?, ?, ?, ?, ?)""", (self.rx_patient_map[patient], doctor_id, date.today().isoformat(), medicine,
                self.rx_dosage.get().strip(), self.rx_duration.get().strip(), self.rx_instructions.get().strip()))
            self.db.conn.commit()
            for w in (self.rx_medicine,self.rx_dosage,self.rx_duration,self.rx_instructions): w.delete(0,"end")
            self.load_prescriptions(); messagebox.showinfo("Saved", "Prescription saved successfully.")
        except sqlite3.Error as exc:
            self.db.conn.rollback(); messagebox.showerror("Database error", str(exc))

    def load_prescriptions(self):
        if not hasattr(self, "rx_tree"): return
        self.clear_tree(self.rx_tree)
        rows = self.db.conn.execute("""SELECT r.id,p.name,COALESCE(d.name,'Not assigned'),r.prescription_date,r.medicine,r.dosage,r.duration
            FROM prescriptions r JOIN patients p ON p.id=r.patient_id LEFT JOIN doctors d ON d.id=r.doctor_id ORDER BY r.id DESC""").fetchall()
        for row in rows: self.rx_tree.insert("", "end", values=tuple(row))

    def edit_prescription(self):
        prescription_id = self.selected_id(self.rx_tree)
        if prescription_id is None:
            return
        row = self.db.conn.execute("SELECT * FROM prescriptions WHERE id=?", (prescription_id,)).fetchone()
        if not row:
            self.load_prescriptions()
            messagebox.showerror("Not found", "Prescription not found.")
            return
        win = tk.Toplevel(self)
        win.title(f"Edit Prescription #{prescription_id}")
        win.transient(self)
        win.grab_set()
        form = ttk.Frame(win, padding=18)
        form.pack(fill="both", expand=True)

        patients = self.db.conn.execute("SELECT id, patient_code, name FROM patients ORDER BY name").fetchall()
        doctors = self.db.conn.execute("SELECT id, name FROM doctors ORDER BY name").fetchall()
        pmap = {f"{r['patient_code']} - {r['name']}": r["id"] for r in patients}
        dmap = {r["name"]: r["id"] for r in doctors}
        pprev = next((k for k, v in pmap.items() if v == row["patient_id"]), "")
        dprev = next((k for k, v in dmap.items() if v == row["doctor_id"]), "")

        ttk.Label(form, text="Patient").grid(row=0, column=0, sticky="w", padx=5, pady=6)
        pbox = ttk.Combobox(form, state="readonly", width=42, values=list(pmap))
        pbox.grid(row=0, column=1, padx=5, pady=6); pbox.set(pprev)
        ttk.Label(form, text="Doctor (optional)").grid(row=1, column=0, sticky="w", padx=5, pady=6)
        dbox = ttk.Combobox(form, state="readonly", width=42, values=[""] + list(dmap))
        dbox.grid(row=1, column=1, padx=5, pady=6); dbox.set(dprev)

        fields = [("Prescription date (YYYY-MM-DD)", "prescription_date"), ("Medicine *", "medicine"),
                  ("Dosage", "dosage"), ("Duration", "duration"), ("Instructions", "instructions")]
        widgets = {}
        for i, (label, key) in enumerate(fields, start=2):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w", padx=5, pady=6)
            entry = ttk.Entry(form, width=45)
            entry.grid(row=i, column=1, padx=5, pady=6)
            entry.insert(0, row[key] or "")
            widgets[key] = entry

        def save():
            values = {k: w.get().strip() for k, w in widgets.items()}
            if pbox.get() not in pmap or not values["medicine"]:
                messagebox.showwarning("Required", "Select a patient and enter a medicine.", parent=win)
                return
            try:
                date.fromisoformat(values["prescription_date"])
            except ValueError:
                messagebox.showerror("Invalid date", "Use YYYY-MM-DD.", parent=win)
                return
            try:
                self.db.conn.execute(
                    """UPDATE prescriptions SET patient_id=?, doctor_id=?, prescription_date=?,
                       medicine=?, dosage=?, duration=?, instructions=? WHERE id=?""",
                    (pmap[pbox.get()], dmap.get(dbox.get()), values["prescription_date"],
                     values["medicine"], values["dosage"], values["duration"], values["instructions"], prescription_id)
                )
                self.db.conn.commit()
                win.destroy()
                self.load_prescriptions()
                messagebox.showinfo("Updated", "Prescription updated successfully.")
            except sqlite3.Error as exc:
                self.db.conn.rollback()
                messagebox.showerror("Database error", str(exc), parent=win)

        ttk.Button(form, text="Save Changes", command=save).grid(row=7, column=0, columnspan=2, sticky="ew", pady=12)

    def delete_prescription(self):
        prescription_id = self.selected_id(self.rx_tree)
        if prescription_id is None:
            return
        if messagebox.askyesno("Confirm delete", "Permanently delete this prescription?"):
            self.db.conn.execute("DELETE FROM prescriptions WHERE id=?", (prescription_id,))
            self.db.conn.commit()
            self.load_prescriptions()

    def build_billing(self):
        self.heading(self.billing_tab, "Billing Management", "Create patient bills and track payment status.")
        form = ttk.LabelFrame(self.billing_tab, text="Create Bill", padding=10); form.pack(fill="x", pady=5)
        self.bill_patient = ttk.Combobox(form, state="readonly", width=30)
        self.bill_patient_map = self._patient_choices(); self.bill_patient['values'] = list(self.bill_patient_map)
        self.bill_description = ttk.Entry(form, width=30); self.bill_amount = ttk.Entry(form, width=15)
        self.bill_status = ttk.Combobox(form, state="readonly", values=["Unpaid","Paid","Partially Paid"], width=18); self.bill_status.current(0)
        for col,(label,w) in enumerate([("Patient",self.bill_patient),("Description *",self.bill_description),("Amount (NPR) *",self.bill_amount),("Payment status",self.bill_status)]):
            ttk.Label(form,text=label).grid(row=0,column=col,sticky="w",padx=5); w.grid(row=1,column=col,padx=5,pady=5)
        ttk.Button(form,text="Save Bill",command=self.save_bill).grid(row=1,column=4,padx=8)
        self.bill_tree = self.make_tree(self.billing_tab,("id","patient","date","description","amount","status"),
                                        ("Bill ID","Patient","Date","Description","Amount (NPR)","Status"))
        bill_actions = ttk.Frame(self.billing_tab)
        bill_actions.pack(fill="x")
        ttk.Button(bill_actions, text="Edit Selected Bill", command=self.edit_bill).pack(side="left", padx=(0, 6))
        ttk.Button(bill_actions, text="Mark Selected as Paid", command=self.mark_bill_paid).pack(side="left", padx=(0, 6))
        ttk.Button(bill_actions, text="Delete Selected Bill", command=self.delete_bill).pack(side="left")
        self.bind_tree_edit(self.bill_tree, self.edit_bill)
        self.load_bills()

    def save_bill(self):
        patient = self.bill_patient.get(); description = self.bill_description.get().strip()
        try: amount = float(self.bill_amount.get().strip())
        except ValueError: messagebox.showwarning("Invalid amount", "Enter a valid numeric amount."); return
        if patient not in self.bill_patient_map or not description or amount < 0:
            messagebox.showwarning("Missing information", "Select a patient, enter a description and a non-negative amount."); return
        try:
            self.db.conn.execute("INSERT INTO bills(patient_id,bill_date,description,amount,payment_status) VALUES(?,?,?,?,?)",
                (self.bill_patient_map[patient],date.today().isoformat(),description,amount,self.bill_status.get()))
            self.db.conn.commit(); self.bill_description.delete(0,"end"); self.bill_amount.delete(0,"end")
            self.load_bills(); messagebox.showinfo("Saved","Bill saved successfully.")
        except sqlite3.Error as exc: self.db.conn.rollback(); messagebox.showerror("Database error",str(exc))

    def load_bills(self):
        if not hasattr(self,"bill_tree"): return
        self.clear_tree(self.bill_tree)
        rows=self.db.conn.execute("SELECT b.id,p.name,b.bill_date,b.description,printf('%.2f',b.amount),b.payment_status FROM bills b JOIN patients p ON p.id=b.patient_id ORDER BY b.id DESC").fetchall()
        for row in rows: self.bill_tree.insert("","end",values=tuple(row))
        self.refresh_dashboard()
        self.refresh_reports()

    def edit_bill(self):
        bill_id = self.selected_id(self.bill_tree)
        if bill_id is None:
            return
        row = self.db.conn.execute("SELECT * FROM bills WHERE id=?", (bill_id,)).fetchone()
        if not row:
            self.load_bills()
            messagebox.showerror("Not found", "Bill not found.")
            return
        win = tk.Toplevel(self)
        win.title(f"Edit Bill #{bill_id}")
        win.transient(self)
        win.grab_set()
        form = ttk.Frame(win, padding=18)
        form.pack(fill="both", expand=True)
        patients = self.db.conn.execute("SELECT id, patient_code, name FROM patients ORDER BY name").fetchall()
        pmap = {f"{r['patient_code']} - {r['name']}": r["id"] for r in patients}
        current = next((k for k, v in pmap.items() if v == row["patient_id"]), "")
        ttk.Label(form, text="Patient").grid(row=0, column=0, sticky="w", padx=5, pady=6)
        pbox = ttk.Combobox(form, state="readonly", width=42, values=list(pmap))
        pbox.grid(row=0, column=1, padx=5, pady=6); pbox.set(current)

        fields = [("Bill date (YYYY-MM-DD)", "bill_date"), ("Description *", "description"),
                  ("Amount (NPR) *", "amount"), ("Payment status", "payment_status")]
        widgets = {}
        for i, (label, key) in enumerate(fields, start=1):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w", padx=5, pady=6)
            if key == "payment_status":
                widget = ttk.Combobox(form, state="readonly", width=40,
                                      values=["Unpaid", "Paid", "Partially Paid"])
                widget.set(row[key])
            else:
                widget = ttk.Entry(form, width=43)
                widget.insert(0, str(row[key] if row[key] is not None else ""))
            widget.grid(row=i, column=1, padx=5, pady=6)
            widgets[key] = widget

        def save():
            values = {k: w.get().strip() for k, w in widgets.items()}
            if pbox.get() not in pmap or not values["description"]:
                messagebox.showwarning("Required", "Select a patient and enter a description.", parent=win)
                return
            try:
                date.fromisoformat(values["bill_date"])
                amount = float(values["amount"])
                if amount < 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Invalid value", "Enter a valid YYYY-MM-DD date and non-negative amount.", parent=win)
                return
            try:
                self.db.conn.execute(
                    """UPDATE bills SET patient_id=?, bill_date=?, description=?, amount=?,
                       payment_status=? WHERE id=?""",
                    (pmap[pbox.get()], values["bill_date"], values["description"], amount,
                     values["payment_status"], bill_id)
                )
                self.db.conn.commit()
                win.destroy()
                self.load_bills()
                messagebox.showinfo("Updated", "Bill updated successfully.")
            except sqlite3.Error as exc:
                self.db.conn.rollback()
                messagebox.showerror("Database error", str(exc), parent=win)

        ttk.Button(form, text="Save Changes", command=save).grid(row=5, column=0, columnspan=2, sticky="ew", pady=12)

    def delete_bill(self):
        bill_id = self.selected_id(self.bill_tree)
        if bill_id is None:
            return
        if messagebox.askyesno("Confirm delete", "Permanently delete this bill?"):
            self.db.conn.execute("DELETE FROM bills WHERE id=?", (bill_id,))
            self.db.conn.commit()
            self.load_bills()

    def mark_bill_paid(self):
        bid=self.selected_id(self.bill_tree)
        if bid is None: return
        self.db.conn.execute("UPDATE bills SET payment_status='Paid' WHERE id=?",(bid,)); self.db.conn.commit(); self.load_bills()

    def build_reports(self):
        """Build the reports page with operational and billing summaries."""
        self.heading(
            self.reports_tab,
            "Reports & Database Backup",
            "Review hospital activity, monitor unpaid bills and create a safe copy of the database."
        )

        summary = ttk.LabelFrame(self.reports_tab, text="Hospital Summary", padding=12)
        summary.pack(fill="x", pady=(4, 10))
        self.report_values = {}
        report_cards = [
            ("patients", "Registered Patients"),
            ("appointments", "All Appointments"),
            ("today", "Today's Appointments"),
            ("billed", "Total Billed Amount"),
            ("unpaid", "Unpaid Amount"),
        ]
        for index, (key, title) in enumerate(report_cards):
            card = ttk.LabelFrame(summary, text=title, padding=10)
            card.grid(row=0, column=index, padx=5, pady=4, sticky="nsew")
            value = ttk.Label(card, text="0", font=("Segoe UI", 14, "bold"), foreground="#1769aa")
            value.pack()
            self.report_values[key] = value
            summary.columnconfigure(index, weight=1)

        action_bar = ttk.Frame(self.reports_tab)
        action_bar.pack(fill="x", pady=(0, 8))
        ttk.Button(action_bar, text="Refresh Reports", command=self.refresh_reports,
                   style="Primary.TButton").pack(side="left", padx=(0, 6))
        ttk.Button(action_bar, text="Back Up Database", command=self.backup_database).pack(side="left", padx=6)

        upcoming_box = ttk.LabelFrame(self.reports_tab, text="Upcoming / Scheduled Appointments", padding=8)
        upcoming_box.pack(fill="both", expand=True, pady=(0, 8))
        self.report_appointments_tree = self.make_tree(
            upcoming_box,
            ("id", "patient", "doctor", "date", "time", "status"),
            ("ID", "Patient", "Doctor", "Date", "Time", "Status")
        )

        unpaid_box = ttk.LabelFrame(self.reports_tab, text="Unpaid Bills", padding=8)
        unpaid_box.pack(fill="both", expand=True)
        self.unpaid_tree = self.make_tree(
            unpaid_box,
            ("id", "patient", "date", "description", "amount", "status"),
            ("Bill ID", "Patient", "Bill Date", "Description", "Amount", "Payment Status")
        )
        self.refresh_reports()

    def refresh_reports(self):
        """Refresh summary cards and report tables from the live database."""
        if not hasattr(self, "report_values"):
            return
        today = date.today().isoformat()
        total_patients = self.db.conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
        total_appointments = self.db.conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
        todays_appointments = self.db.conn.execute(
            "SELECT COUNT(*) FROM appointments WHERE appointment_date=?", (today,)
        ).fetchone()[0]
        total_billed = self.db.conn.execute("SELECT COALESCE(SUM(amount),0) FROM bills").fetchone()[0]
        unpaid_amount = self.db.conn.execute(
            "SELECT COALESCE(SUM(amount),0) FROM bills WHERE payment_status='Unpaid'"
        ).fetchone()[0]
        values = {
            "patients": f"{total_patients:,}",
            "appointments": f"{total_appointments:,}",
            "today": f"{todays_appointments:,}",
            "billed": f"NPR {total_billed:,.2f}",
            "unpaid": f"NPR {unpaid_amount:,.2f}",
        }
        for key, value in values.items():
            self.report_values[key].config(text=value)

        if hasattr(self, "report_appointments_tree"):
            self.clear_tree(self.report_appointments_tree)
            rows = self.db.conn.execute(
                """SELECT a.id, p.name, d.name, a.appointment_date,
                          COALESCE(a.appointment_time,''), a.status
                   FROM appointments a
                   JOIN patients p ON p.id=a.patient_id
                   JOIN doctors d ON d.id=a.doctor_id
                   WHERE a.appointment_date >= ? AND a.status != 'Cancelled'
                   ORDER BY a.appointment_date, a.appointment_time LIMIT 250""",
                (today,)
            ).fetchall()
            for row in rows:
                self.report_appointments_tree.insert("", "end", values=tuple(row))

        if hasattr(self, "unpaid_tree"):
            self.clear_tree(self.unpaid_tree)
            rows = self.db.conn.execute(
                """SELECT b.id, p.name, b.bill_date, b.description,
                          printf('%.2f', b.amount), b.payment_status
                   FROM bills b JOIN patients p ON p.id=b.patient_id
                   WHERE b.payment_status='Unpaid' ORDER BY b.bill_date DESC, b.id DESC"""
            ).fetchall()
            for row in rows:
                self.unpaid_tree.insert("", "end", values=tuple(row))

    def backup_database(self):
        """Create a consistent SQLite backup without copying a live DB file directly."""
        destination = filedialog.asksaveasfilename(
            parent=self,
            title="Save MediDesk database backup",
            defaultextension=".db",
            initialfile=f"medidesk_backup_{date.today().isoformat()}.db",
            filetypes=[("SQLite database", "*.db"), ("All files", "*.*")]
        )
        if not destination:
            return
        if os.path.abspath(destination) == os.path.abspath(DB_NAME):
            messagebox.showwarning("Choose another name", "The backup must not overwrite the active database.", parent=self)
            return
        backup_conn = None
        try:
            backup_conn = sqlite3.connect(destination)
            self.db.conn.commit()
            self.db.conn.backup(backup_conn)
            backup_conn.close()
            backup_conn = None
            messagebox.showinfo("Backup complete", f"Database backup saved successfully:\n{destination}", parent=self)
        except (sqlite3.Error, OSError) as exc:
            if backup_conn is not None:
                backup_conn.close()
            messagebox.showerror("Backup failed", str(exc), parent=self)

    def build_staff(self):
        self.heading(self.staff_tab, "Staff Accounts & Roles", "Administrator-only screen for creating staff login accounts.")
        form=ttk.LabelFrame(self.staff_tab,text="Create Staff Account",padding=10); form.pack(fill="x",pady=5)
        self.staff_username=ttk.Entry(form,width=22); self.staff_password=ttk.Entry(form,width=22,show="*")
        self.staff_role=ttk.Combobox(form,state="readonly",values=["Administrator","Doctor","Receptionist","Staff"],width=18); self.staff_role.current(3)
        for col,(label,w) in enumerate([("Username",self.staff_username),("Temporary password",self.staff_password),("Role",self.staff_role)]):
            ttk.Label(form,text=label).grid(row=0,column=col,sticky="w",padx=5); w.grid(row=1,column=col,padx=5,pady=5)
        ttk.Button(form,text="Create Account",command=self.create_staff_account).grid(row=1,column=3,padx=8)
        self.staff_tree=self.make_tree(self.staff_tab,("id","username","role"),("ID","Username","Role"))
        staff_actions = ttk.Frame(self.staff_tab)
        staff_actions.pack(fill="x")
        ttk.Button(staff_actions, text="Edit Selected Account", command=self.edit_staff).pack(side="left", padx=(0, 6))
        ttk.Button(staff_actions, text="Delete Selected Account", command=self.delete_staff).pack(side="left")
        self.bind_tree_edit(self.staff_tree, self.edit_staff)
        self.load_staff()

    def edit_staff(self):
        staff_id = self.selected_id(self.staff_tree)
        if staff_id is None:
            return
        row = self.db.conn.execute("SELECT * FROM users WHERE id=?", (staff_id,)).fetchone()
        if not row:
            self.load_staff()
            messagebox.showerror("Not found", "Staff account not found.")
            return
        win = tk.Toplevel(self)
        win.title(f"Edit Staff Account #{staff_id}")
        win.transient(self)
        win.grab_set()
        form = ttk.Frame(win, padding=18)
        form.pack(fill="both", expand=True)
        ttk.Label(form, text="Username").grid(row=0, column=0, sticky="w", padx=5, pady=6)
        username = ttk.Entry(form, width=34)
        username.grid(row=0, column=1, padx=5, pady=6)
        username.insert(0, row["username"])
        ttk.Label(form, text="Role").grid(row=1, column=0, sticky="w", padx=5, pady=6)
        role = ttk.Combobox(form, state="readonly", width=31,
                            values=["Administrator", "Doctor", "Receptionist", "Staff"])
        role.grid(row=1, column=1, padx=5, pady=6)
        role.set(row["role"])
        ttk.Label(form, text="New password (leave blank to keep current)").grid(row=2, column=0, sticky="w", padx=5, pady=6)
        password = ttk.Entry(form, width=34, show="*")
        password.grid(row=2, column=1, padx=5, pady=6)

        def save():
            new_name = username.get().strip()
            new_role = role.get()
            new_password = password.get()
            if not new_name or not new_role:
                messagebox.showwarning("Required", "Username and role are required.", parent=win)
                return
            if new_password and len(new_password) < 6:
                messagebox.showwarning("Password too short", "Use at least 6 characters.", parent=win)
                return
            try:
                if new_password:
                    self.db.conn.execute("UPDATE users SET username=?, role=?, password_hash=? WHERE id=?",
                                         (new_name, new_role, hash_password(new_password), staff_id))
                else:
                    self.db.conn.execute("UPDATE users SET username=?, role=? WHERE id=?",
                                         (new_name, new_role, staff_id))
                self.db.conn.commit()
                win.destroy()
                self.load_staff()
                messagebox.showinfo("Updated", "Staff account updated.")
            except sqlite3.IntegrityError:
                self.db.conn.rollback()
                messagebox.showerror("Duplicate username", "That username is already in use.", parent=win)
            except sqlite3.Error as exc:
                self.db.conn.rollback()
                messagebox.showerror("Database error", str(exc), parent=win)

        ttk.Button(form, text="Save Changes", command=save).grid(row=3, column=0, columnspan=2, sticky="ew", pady=12)

    def delete_staff(self):
        staff_id = self.selected_id(self.staff_tree)
        if staff_id is None:
            return
        row = self.db.conn.execute("SELECT username FROM users WHERE id=?", (staff_id,)).fetchone()
        if row and row["username"] == self.current_user:
            messagebox.showwarning("Not allowed", "You cannot delete the account currently in use.")
            return
        if messagebox.askyesno("Confirm delete", "Delete this staff login account?"):
            self.db.conn.execute("DELETE FROM users WHERE id=?", (staff_id,))
            self.db.conn.commit()
            self.load_staff()

    def create_staff_account(self):
        username=self.staff_username.get().strip(); password=self.staff_password.get(); role=self.staff_role.get()
        if not username or len(password)<6:
            messagebox.showwarning("Invalid account","Enter a username and a password with at least 6 characters."); return
        try:
            self.db.conn.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",(username,hash_password(password),role))
            self.db.conn.execute("INSERT INTO audit_logs(username,action) VALUES(?,?)",(self.current_user,f"Created account: {username} ({role})"))
            self.db.conn.commit(); self.staff_username.delete(0,"end"); self.staff_password.delete(0,"end"); self.load_staff()
            messagebox.showinfo("Created","Staff account created successfully.")
        except sqlite3.IntegrityError: self.db.conn.rollback(); messagebox.showerror("Duplicate username","That username already exists.")
        except sqlite3.Error as exc: self.db.conn.rollback(); messagebox.showerror("Database error",str(exc))

    def load_staff(self):
        if not hasattr(self,"staff_tree"): return
        self.clear_tree(self.staff_tree)
        rows=self.db.conn.execute("SELECT id,username,role FROM users ORDER BY id").fetchall()
        for row in rows: self.staff_tree.insert("","end",values=tuple(row))


if __name__ == "__main__":
    try:
        app = MediDesk()
        app.mainloop()
    except sqlite3.Error as error:
        messagebox.showerror("Database error", f"Could not start MediDesk:\n{error}")

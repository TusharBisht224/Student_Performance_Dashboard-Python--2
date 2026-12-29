import csv
import hashlib
import os
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


APP_NAME = "STUDENT PULSE"
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "student_pulse.db")
USER = os.getenv("STUDENT_PULSE_USER", "admin")
PASSWORD = os.getenv("STUDENT_PULSE_PASSWORD", "1234")

BG = "#F3F6FC"
WHITE = "#FFFFFF"
NAVY = "#111C35"
NAVY_2 = "#1B2948"
TEXT = "#17233B"
MUTED = "#73809A"
BLUE = "#536DFE"
BLUE_LIGHT = "#E9EDFF"
GREEN = "#159A72"
GREEN_LIGHT = "#E4F6EF"
AMBER = "#C78316"
AMBER_LIGHT = "#FFF4DC"
RED = "#D64D5B"
RED_LIGHT = "#FDEBED"
BORDER = "#E5EAF3"


def attendance(attended, total):
    return (attended / total * 100) if total else 0.0


def academic_result(marks):
    avg = sum(marks) / len(marks)
    grade = ("A+" if avg >= 90 else "A" if avg >= 80 else
             "B" if avg >= 70 else "C" if avg >= 60 else
             "D" if avg >= 50 else "F")
    passed = avg >= 40 and min(marks) >= 33
    return round(avg, 2), grade, "Pass" if passed else "Needs attention"


def recovery_classes(attended, total, target=75):
    if total <= 0 or attendance(attended, total) >= target:
        return 0
    return max(0, int((target * total - 100 * attended + (100 - target) - 1)
                      // (100 - target)))


def safe_bunks(attended, total, target=75):
    if total <= 0 or attendance(attended, total) < target:
        return 0
    # Largest x for which (attended / (total + x)) remains >= target%.
    return max(0, int((100 * attended / target) - total))


class Store:
    def __init__(self):
        self.db = sqlite3.connect(DB_PATH)
        self.db.row_factory = sqlite3.Row
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, class_name TEXT NOT NULL,
                math REAL NOT NULL, science REAL NOT NULL, english REAL NOT NULL,
                computer REAL NOT NULL,
                math_att INTEGER NOT NULL, math_total INTEGER NOT NULL,
                science_att INTEGER NOT NULL, science_total INTEGER NOT NULL,
                english_att INTEGER NOT NULL, english_total INTEGER NOT NULL,
                computer_att INTEGER NOT NULL, computer_total INTEGER NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        self.db.commit()

    def all(self):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM students ORDER BY name COLLATE NOCASE")]

    def save(self, data, original_id=None):
        keys = ["id", "name", "class_name", "math", "science", "english",
                "computer", "math_att", "math_total", "science_att",
                "science_total", "english_att", "english_total",
                "computer_att", "computer_total"]
        values = [data[k] for k in keys]
        if original_id and original_id != data["id"]:
            self.db.execute("DELETE FROM students WHERE id=?", (original_id,))
        sql = """INSERT INTO students
            (id,name,class_name,math,science,english,computer,
             math_att,math_total,science_att,science_total,
             english_att,english_total,computer_att,computer_total)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET
            name=excluded.name,class_name=excluded.class_name,
            math=excluded.math,science=excluded.science,english=excluded.english,
            computer=excluded.computer,math_att=excluded.math_att,
            math_total=excluded.math_total,science_att=excluded.science_att,
            science_total=excluded.science_total,english_att=excluded.english_att,
            english_total=excluded.english_total,computer_att=excluded.computer_att,
            computer_total=excluded.computer_total,updated_at=CURRENT_TIMESTAMP"""
        self.db.execute(sql, values)
        self.db.commit()

    def delete(self, student_id):
        self.db.execute("DELETE FROM students WHERE id=?", (student_id,))
        self.db.commit()

    def close(self):
        self.db.close()


class Login:
    def __init__(self, root):
        self.root = root
        root.title("Sign in • Student Pulse")
        root.geometry("470x560")
        root.minsize(420, 520)
        root.configure(bg=BG)
        root.resizable(False, False)

        outer = tk.Frame(root, bg=BG)
        outer.pack(fill="both", expand=True, padx=35, pady=35)
        tk.Label(outer, text="✦", font=("Segoe UI", 28), fg=BLUE, bg=BG).pack(pady=(22, 4))
        tk.Label(outer, text="STUDENT PULSE", font=("Segoe UI", 22, "bold"),
                 fg=NAVY, bg=BG).pack()
        tk.Label(outer, text="A clearer view of every student's progress",
                 font=("Segoe UI", 10), fg=MUTED, bg=BG).pack(pady=(5, 25))

        card = tk.Frame(outer, bg=WHITE, highlightbackground=BORDER,
                        highlightthickness=1)
        card.pack(fill="x", padx=8, pady=5)
        tk.Label(card, text="Welcome back", font=("Segoe UI", 17, "bold"),
                 bg=WHITE, fg=TEXT).pack(anchor="w", padx=28, pady=(27, 4))
        tk.Label(card, text="Sign in to continue to your workspace",
                 font=("Segoe UI", 9), bg=WHITE, fg=MUTED).pack(anchor="w", padx=28, pady=(0, 18))

        self.username = self.field(card, "USERNAME", "admin")
        self.password = self.field(card, "PASSWORD", "", show="•")
        self.password.bind("<Return>", lambda e: self.login())
        tk.Button(card, text="Sign in  →", command=self.login, bg=BLUE,
                  fg=WHITE, activebackground="#4058E8", activeforeground=WHITE,
                  relief="flat", bd=0, font=("Segoe UI", 11, "bold"),
                  cursor="hand2").pack(fill="x", padx=28, pady=(22, 28), ipady=10)
        tk.Label(outer, text="Local demo account: admin / 1234",
                 bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(pady=12)
        self.username.focus_set()

    def field(self, parent, label, value, show=None):
        tk.Label(parent, text=label, font=("Segoe UI", 8, "bold"),
                 bg=WHITE, fg=MUTED).pack(anchor="w", padx=28, pady=(8, 5))
        entry = tk.Entry(parent, font=("Segoe UI", 11), relief="flat",
                         bg="#F5F7FC", fg=TEXT, insertbackground=TEXT,
                         show=show)
        entry.pack(fill="x", padx=28, ipady=10)
        if value:
            entry.insert(0, value)
        return entry

    def login(self):
        if self.username.get().strip() == USER and self.password.get() == PASSWORD:
            self.root.destroy()
            app_root = tk.Tk()
            Dashboard(app_root)
            app_root.mainloop()
        else:
            messagebox.showerror("Sign in failed", "The username or password is incorrect.")


class Dashboard:
    SUBJECTS = ("Math", "Science", "English", "Computer")
    FIELDS = [
        ("Student ID", "id"), ("Full name", "name"), ("Class / section", "class_name"),
        ("Math marks", "math"), ("Science marks", "science"),
        ("English marks", "english"), ("Computer marks", "computer"),
        ("Math attended", "math_att"), ("Math total", "math_total"),
        ("Science attended", "science_att"), ("Science total", "science_total"),
        ("English attended", "english_att"), ("English total", "english_total"),
        ("Computer attended", "computer_att"), ("Computer total", "computer_total")
    ]

    def __init__(self, root):
        self.root = root
        self.store = Store()
        self.records = self.store.all()
        self.selected_id = None
        self.sort_reverse = {}
        root.title("Student Pulse • Academic workspace")
        root.geometry("1500x900")
        root.minsize(1120, 720)
        root.configure(bg=BG)
        self.style()
        self.build_shell()
        self.refresh()

        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Control-n>", lambda e: self.clear_form())
        root.bind("<Control-s>", lambda e: self.export_csv())

    def style(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("Treeview", background=WHITE, fieldbackground=WHITE,
                    foreground=TEXT, rowheight=34, borderwidth=0,
                    font=("Segoe UI", 9))
        s.configure("Treeview.Heading", background="#F1F4FA",
                    foreground="#53617B", relief="flat",
                    font=("Segoe UI", 9, "bold"), padding=9)
        s.map("Treeview", background=[("selected", BLUE_LIGHT)],
              foreground=[("selected", TEXT)])
        s.configure("Vertical.TScrollbar", background="#E7EBF3",
                    troughcolor=WHITE, bordercolor=WHITE, arrowsize=12)

    def build_shell(self):
        self.sidebar = tk.Frame(self.root, bg=NAVY, width=225)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        tk.Label(self.sidebar, text="✦  STUDENT PULSE", bg=NAVY, fg=WHITE,
                 font=("Segoe UI", 15, "bold")).pack(anchor="w", padx=23, pady=(30, 4))
        tk.Label(self.sidebar, text="ACADEMIC WORKSPACE", bg=NAVY, fg="#8E9BB7",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=25, pady=(0, 34))
        for label, command in [
            ("▦   Overview", self.go_overview),
            ("♙   Student records", self.focus_table),
            ("＋   New student", self.new_student),
            ("▤   Reports & insights", self.report),
            ("⇩   Export CSV", self.export_csv),
        ]:
            tk.Button(self.sidebar, text=label, command=command, anchor="w",
                      bg=NAVY, fg="#D6DEEF", activebackground=NAVY_2,
                      activeforeground=WHITE, relief="flat", bd=0,
                      font=("Segoe UI", 10), padx=22, pady=13,
                      cursor="hand2").pack(fill="x", padx=10, pady=2)
        spacer = tk.Frame(self.sidebar, bg=NAVY)
        spacer.pack(fill="both", expand=True)
        tk.Frame(self.sidebar, bg="#2A3856", height=1).pack(fill="x", padx=20)
        tk.Label(self.sidebar, text="LOCAL DATABASE\nYour records stay on this computer",
                 bg=NAVY, fg="#8E9BB7", justify="left",
                 font=("Segoe UI", 8), padx=23, pady=18).pack(anchor="w")

        self.main = tk.Frame(self.root, bg=BG)
        self.main.pack(side="left", fill="both", expand=True)
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(3, weight=1)

        top = tk.Frame(self.main, bg=BG)
        top.grid(row=0, column=0, sticky="ew", padx=28, pady=(24, 15))
        tk.Label(top, text="Your academic overview", bg=BG, fg=TEXT,
                 font=("Segoe UI", 22, "bold")).pack(anchor="w")
        tk.Label(top, text="A live snapshot of student performance, attendance and progress.",
                 bg=BG, fg=MUTED, font=("Segoe UI", 10)).pack(anchor="w", pady=(4, 0))

        self.cards_frame = tk.Frame(self.main, bg=BG)
        self.cards_frame.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 12))
        self.card_vars = {}
        self.make_cards()

        self.form_card = self.panel(self.main)
        self.form_card.grid(row=2, column=0, sticky="ew", padx=28, pady=(0, 12))
        self.build_form()

        lower = tk.Frame(self.main, bg=BG)
        lower.grid(row=3, column=0, sticky="nsew", padx=28, pady=(0, 22))
        lower.grid_columnconfigure(0, weight=3)
        lower.grid_columnconfigure(1, weight=2)
        lower.grid_rowconfigure(0, weight=1)
        self.table_panel = self.panel(lower)
        self.table_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.detail_panel = self.panel(lower)
        self.detail_panel.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.build_table()
        self.build_details()

    def panel(self, parent):
        return tk.Frame(parent, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)

    def make_cards(self):
        cards = [
            ("TOTAL STUDENTS", "students", BLUE, "▣"),
            ("AVERAGE MARKS", "marks", GREEN, "↗"),
            ("AVERAGE CGPA", "cgpa", "#8065D8", "✦"),
            ("ATTENDANCE RISKS", "risks", RED, "!"),
            ("AVG. ATTENDANCE", "attendance", AMBER, "%"),
        ]
        for i, (title, key, color, symbol) in enumerate(cards):
            self.cards_frame.grid_columnconfigure(i, weight=1)
            card = self.panel(self.cards_frame)
            card.grid(row=0, column=i, sticky="ew", padx=6)
            tk.Label(card, text=symbol, bg=WHITE, fg=color,
                     font=("Segoe UI", 17, "bold")).pack(anchor="w", padx=15, pady=(12, 0))
            tk.Label(card, text=title, bg=WHITE, fg=MUTED,
                     font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=15, pady=(7, 2))
            var = tk.StringVar(value="0")
            self.card_vars[key] = var
            tk.Label(card, textvariable=var, bg=WHITE, fg=TEXT,
                     font=("Segoe UI", 20, "bold")).pack(anchor="w", padx=15, pady=(0, 13))

    def build_form(self):
        header = tk.Frame(self.form_card, bg=WHITE)
        header.pack(fill="x", padx=18, pady=(13, 7))
        tk.Label(header, text="Student profile", bg=WHITE, fg=TEXT,
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        tk.Label(header, text="Marks: 0–100  •  Attendance: attended / total",
                 bg=WHITE, fg=MUTED, font=("Segoe UI", 8)).pack(side="right")
        body = tk.Frame(self.form_card, bg=WHITE)
        body.pack(fill="x", padx=14, pady=(0, 8))
        self.inputs = {}
        for i, (label, key) in enumerate(self.FIELDS):
            r, c = divmod(i, 5)
            cell = tk.Frame(body, bg=WHITE)
            cell.grid(row=r, column=c, sticky="ew", padx=5, pady=4)
            body.grid_columnconfigure(c, weight=1)
            tk.Label(cell, text=label.upper(), bg=WHITE, fg=MUTED,
                     font=("Segoe UI", 7, "bold")).pack(anchor="w", pady=(0, 4))
            entry = tk.Entry(cell, bg="#F5F7FC", fg=TEXT, relief="flat",
                             font=("Segoe UI", 9), insertbackground=TEXT)
            entry.pack(fill="x", ipady=6)
            self.inputs[key] = entry
        actions = tk.Frame(self.form_card, bg=WHITE)
        actions.pack(fill="x", padx=18, pady=(5, 13))
        self.action_button(actions, "＋  Add student", BLUE, WHITE, self.add_student)
        self.action_button(actions, "Update selected", GREEN, WHITE, self.update_student)
        self.action_button(actions, "Delete", RED_LIGHT, RED, self.delete_student)
        self.action_button(actions, "Clear", "#EEF1F7", TEXT, self.clear_form)
        self.action_button(actions, "Load demo data", BLUE_LIGHT, BLUE, self.load_demo)

    def action_button(self, parent, label, bg, fg, command):
        tk.Button(parent, text=label, command=command, bg=bg, fg=fg,
                  activebackground=bg, activeforeground=fg, relief="flat",
                  bd=0, font=("Segoe UI", 8, "bold"), padx=12, pady=8,
                  cursor="hand2").pack(side="left", padx=(0, 7))

    def build_table(self):
        head = tk.Frame(self.table_panel, bg=WHITE)
        head.pack(fill="x", padx=16, pady=(14, 8))
        tk.Label(head, text="Student directory", bg=WHITE, fg=TEXT,
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        self.search = tk.StringVar()
        search = tk.Entry(head, textvariable=self.search, bg="#F5F7FC",
                          fg=TEXT, relief="flat", font=("Segoe UI", 9), width=24)
        search.pack(side="right", ipady=7)
        search.insert(0, "")
        self.search.trace_add("write", lambda *_: self.populate_table())
        tk.Label(head, text="⌕", bg=WHITE, fg=MUTED,
                 font=("Segoe UI", 13)).pack(side="right", padx=6)

        wrap = tk.Frame(self.table_panel, bg=WHITE)
        wrap.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        cols = ("id", "name", "class_name", "marks", "cgpa", "attendance", "status")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", selectmode="browse")
        labels = {"id": "ID", "name": "STUDENT", "class_name": "CLASS",
                  "marks": "MARKS %", "cgpa": "CGPA", "attendance": "ATTENDANCE",
                  "status": "STATUS"}
        widths = {"id": 65, "name": 145, "class_name": 75, "marks": 85,
                  "cgpa": 70, "attendance": 100, "status": 120}
        for col in cols:
            self.tree.heading(col, text=labels[col],
                              command=lambda c=col: self.sort_by(c))
            self.tree.column(col, width=widths[col], anchor="center",
                             stretch=col in ("name", "status"))
        self.tree.tag_configure("risk", background=RED_LIGHT)
        self.tree.tag_configure("watch", background=AMBER_LIGHT)
        self.tree.tag_configure("safe", background=WHITE)
        sy = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sy.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sy.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.select_student)
        self.tree.bind("<Double-1>", lambda e: self.load_selected())

    def build_details(self):
        tk.Label(self.detail_panel, text="Student insight", bg=WHITE, fg=TEXT,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=17, pady=(14, 2))
        self.detail_name = tk.Label(self.detail_panel, text="Select a student",
                                    bg=WHITE, fg=MUTED, font=("Segoe UI", 9))
        self.detail_name.pack(anchor="w", padx=17, pady=(0, 10))
        self.detail_text = tk.Text(self.detail_panel, height=15, bg="#F7F9FD",
                                   fg=TEXT, relief="flat", wrap="word",
                                   font=("Segoe UI", 9), padx=12, pady=10)
        self.detail_text.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.detail_text.insert("1.0", "Choose a record in the directory to see subject performance, attendance guidance and next steps.")
        self.detail_text.configure(state="disabled")
        self.action_button(self.detail_panel, "View performance report", BLUE_LIGHT,
                           BLUE, self.report).pack(anchor="w", padx=15, pady=(0, 14))

    def enrich(self, r):
        marks = [float(r[s.lower()]) for s in self.SUBJECTS]
        avg, grade, result = academic_result(marks)
        att = {s: attendance(r[s.lower() + "_att"], r[s.lower() + "_total"])
               for s in self.SUBJECTS}
        overall = attendance(sum(r[s.lower() + "_att"] for s in self.SUBJECTS),
                              sum(r[s.lower() + "_total"] for s in self.SUBJECTS))
        return {"avg": avg, "cgpa": min(10, avg / 9.5), "grade": grade,
                "result": result, "att": att, "overall": overall}

    def refresh(self):
        self.records = self.store.all()
        self.populate_table()
        n = len(self.records)
        self.card_vars["students"].set(str(n))
        if not n:
            for k in ("marks", "cgpa", "attendance"):
                self.card_vars[k].set("0.00" if k == "cgpa" else "0%")
            self.card_vars["risks"].set("0")
            return
        enriched = [(r, self.enrich(r)) for r in self.records]
        self.card_vars["marks"].set(f"{sum(x['avg'] for _, x in enriched)/n:.1f}%")
        self.card_vars["cgpa"].set(f"{sum(x['cgpa'] for _, x in enriched)/n:.2f}")
        self.card_vars["attendance"].set(f"{sum(x['overall'] for _, x in enriched)/n:.1f}%")
        self.card_vars["risks"].set(str(sum(1 for _, x in enriched if min(x["att"].values()) < 75)))

    def populate_table(self):
        if not hasattr(self, "tree"):
            return
        query = self.search.get().strip().lower()
        for item in self.tree.get_children():
            self.tree.delete(item)
        for r in self.records:
            x = self.enrich(r)
            if query and query not in (r["id"] + " " + r["name"] + " " + r["class_name"]).lower():
                continue
            status = "Action needed" if min(x["att"].values()) < 70 else (
                "At risk" if min(x["att"].values()) < 75 else "On track")
            tag = "risk" if status == "Action needed" else "watch" if status == "At risk" else "safe"
            self.tree.insert("", "end", iid=r["id"], values=(
                r["id"], r["name"], r["class_name"], f"{x['avg']:.1f}",
                f"{x['cgpa']:.2f}", f"{x['overall']:.1f}%", status), tags=(tag,))

    def selected_record(self):
        sel = self.tree.selection()
        if not sel:
            return None
        return next((r for r in self.records if r["id"] == sel[0]), None)

    def select_student(self, _=None):
        r = self.selected_record()
        if not r:
            return
        x = self.enrich(r)
        self.selected_id = r["id"]
        self.detail_name.config(text=f"{r['name']}  •  {r['class_name']}  •  ID {r['id']}")
        lines = [f"ACADEMIC SUMMARY", f"Average marks   {x['avg']:.2f}%",
                 f"Grade           {x['grade']}", f"CGPA            {x['cgpa']:.2f}",
                 f"Result          {x['result']}", "", "SUBJECT ATTENDANCE"]
        for s in self.SUBJECTS:
            k = s.lower()
            pct = x["att"][s]
            a, t = r[k + "_att"], r[k + "_total"]
            state = "SAFE" if pct >= 75 else "SHORTAGE"
            lines.append(f"{s:<10} {pct:5.1f}%  ({a:g}/{t:g})  {state}")
            if pct < 75:
                lines.append(f"  Attend {recovery_classes(a, t)} more consecutive classes to reach 75%.")
            else:
                lines.append(f"  Safe bunk estimate: {safe_bunks(a, t)}")
        lines += ["", f"Overall attendance: {x['overall']:.2f}%",
                  "", "GUIDANCE",
                  "Use the subject-level figures to discuss support or attendance recovery. These are estimates based on the entered totals."]
        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", "end")
        self.detail_text.insert("1.0", "\n".join(lines))
        self.detail_text.configure(state="disabled")

    def collect_form(self):
        try:
            d = {}
            for label, key in self.FIELDS:
                raw = self.inputs[key].get().strip()
                if key in ("id", "name", "class_name"):
                    d[key] = raw
                elif key.endswith("_att") or key.endswith("_total"):
                    value = float(raw)
                    if not value.is_integer():
                        raise ValueError(f"{label} must be a whole number.")
                    d[key] = int(value)
                else:
                    d[key] = float(raw)
        except ValueError as e:
            messagebox.showerror("Check the form", str(e) or "Enter valid numbers in all numeric fields.")
            return None
        if not d["id"] or not d["name"] or not d["class_name"]:
            messagebox.showerror("Missing information", "Student ID, full name and class are required.")
            return None
        for s in self.SUBJECTS:
            k = s.lower()
            if not 0 <= d[k] <= 100:
                messagebox.showerror("Invalid marks", f"{s} marks must be between 0 and 100.")
                return None
            if d[k + "_total"] <= 0 or not 0 <= d[k + "_att"] <= d[k + "_total"]:
                messagebox.showerror("Invalid attendance",
                                     f"{s}: total must be above zero and attended must be between zero and total.")
                return None
        return d

    def add_student(self):
        d = self.collect_form()
        if d is None:
            return
        if any(r["id"] == d["id"] for r in self.records):
            messagebox.showerror("Duplicate ID", "That student ID already exists. Load the record to update it.")
            return
        self.store.save(d)
        self.refresh()
        self.clear_form()
        messagebox.showinfo("Student added", f"{d['name']} has been added.")

    def load_selected(self):
        r = self.selected_record()
        if not r:
            messagebox.showwarning("Select a student", "Choose a student record first.")
            return
        self.selected_id = r["id"]
        for _, key in self.FIELDS:
            self.inputs[key].delete(0, "end")
            self.inputs[key].insert(0, str(r[key]))
        self.inputs["name"].focus_set()

    def update_student(self):
        if not self.selected_id:
            messagebox.showwarning("No record loaded", "Select a student, then choose Load selected (double-click also works).")
            return
        d = self.collect_form()
        if d is None:
            return
        if d["id"] != self.selected_id and any(r["id"] == d["id"] for r in self.records):
            messagebox.showerror("Duplicate ID", "Another student already uses that ID.")
            return
        old = self.selected_id
        self.store.save(d, original_id=old)
        self.selected_id = None
        self.refresh()
        self.clear_form()
        messagebox.showinfo("Updated", "Student record updated successfully.")

    def delete_student(self):
        r = self.selected_record()
        if not r:
            messagebox.showwarning("Select a student", "Choose a student record first.")
            return
        if messagebox.askyesno("Delete student", f"Delete {r['name']} ({r['id']}) permanently from this local database?"):
            self.store.delete(r["id"])
            self.selected_id = None
            self.refresh()
            self.clear_form()
            self.clear_detail()

    def clear_form(self):
        for entry in self.inputs.values():
            entry.delete(0, "end")
        self.selected_id = None

    def clear_detail(self):
        self.detail_name.config(text="Select a student")
        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", "end")
        self.detail_text.insert("1.0", "Choose a record in the directory to see its insights.")
        self.detail_text.configure(state="disabled")

    def sort_by(self, col):
        items = [(self.tree.set(i, col), i) for i in self.tree.get_children("")]
        reverse = self.sort_reverse.get(col, False)
        def key(pair):
            try:
                return float(pair[0].replace("%", ""))
            except ValueError:
                return pair[0].lower()
        for pos, (_, iid) in enumerate(sorted(items, key=key, reverse=reverse)):
            self.tree.move(iid, "", pos)
        self.sort_reverse[col] = not reverse

    def load_demo(self):
        if self.records and not messagebox.askyesno("Load demo data",
                "Demo records will be added to the current database. Continue?"):
            return
        samples = [
            ("SP101", "Aarav Sharma", "12-A", 92, 88, 91, 95, 54, 60, 52, 60, 49, 60, 56, 60),
            ("SP102", "Diya Mehta", "12-A", 78, 82, 76, 80, 41, 60, 45, 60, 39, 60, 44, 60),
            ("SP103", "Kabir Verma", "12-B", 65, 70, 68, 72, 39, 60, 38, 60, 42, 60, 40, 60),
            ("SP104", "Meera Joshi", "12-B", 55, 60, 58, 62, 34, 60, 36, 60, 33, 60, 35, 60),
            ("SP105", "Rohan Singh", "12-C", 35, 40, 32, 45, 28, 60, 29, 60, 27, 60, 30, 60),
        ]
        for row in samples:
            d = dict(zip([k for _, k in self.FIELDS], row))
            if not any(r["id"] == d["id"] for r in self.records):
                self.store.save(d)
        self.refresh()

    def export_csv(self):
        if not self.records:
            messagebox.showinfo("Nothing to export", "Add student records before exporting.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                    filetypes=[("CSV files", "*.csv")], initialfile="student_pulse_export.csv")
        if not path:
            return
        columns = [k for _, k in self.FIELDS]
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=columns)
            writer.writeheader()
            writer.writerows([{k: r[k] for k in columns} for r in self.records])
        messagebox.showinfo("Export complete", f"Exported {len(self.records)} records.")

    def report(self):
        if not self.records:
            messagebox.showinfo("No data", "Add students to create a report.")
            return
        win = tk.Toplevel(self.root)
        win.title("Student Pulse • Class insights")
        win.geometry("850x600")
        win.configure(bg=BG)
        tk.Label(win, text="Class performance insights", bg=BG, fg=TEXT,
                 font=("Segoe UI", 18, "bold")).pack(anchor="w", padx=24, pady=(20, 3))
        tk.Label(win, text="Average marks by subject across all saved student records",
                 bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=24)
        fig = Figure(figsize=(8, 4.6), dpi=100, facecolor=WHITE)
        ax = fig.add_subplot(111)
        avgs = [sum(r[s.lower()] for r in self.records) / len(self.records)
                for s in self.SUBJECTS]
        bars = ax.bar(self.SUBJECTS, avgs, color=[BLUE, GREEN, "#E7A33E", "#8B72D9"], width=.58)
        ax.set_ylim(0, 105)
        ax.set_ylabel("Average marks")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=.18)
        ax.set_axisbelow(True)
        for bar, val in zip(bars, avgs):
            ax.text(bar.get_x() + bar.get_width()/2, val + 2, f"{val:.1f}",
                    ha="center", color=TEXT, fontsize=9)
        fig.tight_layout(pad=2)
        canvas = FigureCanvasTkAgg(fig, master=win)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=18, pady=12)
        low = sum(1 for r in self.records if min(self.enrich(r)["att"].values()) < 75)
        tk.Label(win, text=f"{len(self.records)} students  •  {low} with at least one subject below 75% attendance",
                 bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(pady=(0, 16))

    def focus_table(self):
        self.tree.focus_set()

    def go_overview(self):
        self.search.set("")
        self.clear_detail()

    def new_student(self):
        self.clear_form()
        self.inputs["id"].focus_set()

    def close(self):
        self.store.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    Login(root)
    root.mainloop()

"""The Campus Pharmacy desktop workspace. Run with ``python gui.py``."""

import argparse
import ctypes
from decimal import Decimal, InvalidOperation
from pathlib import Path
import math
import sqlite3
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from db import DB_PATH, PharmacyError, initialize_database
from low_stock import list_low_stock
from low_stock_view import LowStockView
from medicines import get_medicine, list_medicines, register_medicine
from prescriptions import (PrescriberAuthorizationError, cancel_prescription,
                           create_prescription, dispense_prescription,
                           list_prescription_lines, list_prescriptions,
                           prescription_total)
from stock import create_branch, list_branches, list_stock, receive_stock
from ui_theme import COLORS, FONT_FAMILY, SPACING, apply_theme, draw_capsule


class PharmacyApp:
    """Own the widgets, selections and unsaved draft for one database workspace."""

    PAGES = (
        ("medicines", "Medicines", "Register medicines and manage your catalogue."),
        ("branches", "Branches", "Organise the locations where your pharmacy holds stock."),
        ("stock", "Receive stock", "Record incoming medicines at the correct branch."),
        ("prescription", "New prescription", "Build a prescription, then save it for dispensing."),
        ("dispense", "Dispense", "Review pending prescriptions, then dispense or cancel them."),
        ("reports", "Low-stock report", "Find tracked medicines that have reached their reorder level."),
    )

    def __init__(self, root, *, db_path=DB_PATH):
        self.root = root
        self.db_path = Path(db_path)
        initialize_database(db_path=self.db_path)
        self.style = apply_theme(root)
        self.draft_lines = []
        self.branch_ids = {}
        self.medicines = []
        self.branches = []
        self.prescriptions = []
        self.current_page = "medicines"
        self.pages = {}
        self.nav_buttons = {}
        self.nav_accents = {}
        self.status = tk.StringVar(master=root, value="Ready. Start with your medicine catalogue.")
        self.medicine_type = tk.StringVar(master=root, value="Ordinary")
        self.medicine_search = tk.StringVar(master=root)
        self.medicine_hint = tk.StringVar(master=root, value="Choose a registered medicine.")
        self.stock_caption = tk.StringVar(master=root, value="Choose a branch to view its stock.")
        self.catalogue_caption = tk.StringVar(master=root)
        self.branch_caption = tk.StringVar(master=root)
        self.draft_caption = tk.StringVar(master=root, value="No medicine lines added yet.")
        self.dispense_caption = tk.StringVar(master=root, value="Select a pending prescription below.")
        self.compact_summary = tk.StringVar(master=root)
        self._compact_mode = None
        self.stats = {key: tk.StringVar(master=root, value="0")
                      for key in ("medicines", "branches", "pending", "low_stock")}
        self.stat_values = {}
        self.db_status = tk.StringVar(master=root, value="DATABASE READY")
        self.toast_frame = None
        self._toast_job = None

        root.title("Campus Pharmacy")
        width = min(1240, max(1060, root.winfo_screenwidth() - 48))
        height = min(800, max(680, root.winfo_screenheight() - 96))
        root.geometry(f"{width}x{height}")
        root.minsize(1000, 680)
        root.configure(background=COLORS["bg"])
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)
        self._build_shell()
        self._build_medicines()
        self._build_branches()
        self._build_stock()
        self._build_prescription()
        self._build_dispense()
        self.low_stock_tab = LowStockView(self.page_host, db_path=self.db_path)
        self.low_stock_tab.grid(row=0, column=0, sticky="nsew")
        self.pages["reports"] = self.low_stock_tab
        self.medicine_search.trace_add("write", lambda *_: self._render_medicines())
        root.bind("<Configure>", self._adapt_layout, add="+")
        for number, (key, _, _) in enumerate(self.PAGES, 1):
            root.bind(f"<Control-Key-{number}>", lambda _event, page=key: self.show_page(page))
        root.bind("<Control-Key-r>", lambda _event: self.refresh_all())
        self._anim_step = 0
        self._anim_job = None
        root.bind("<Destroy>", self._stop_animation, add="+")
        self.show_page("medicines")
        self._animate()

    def _stop_animation(self, event=None):
        if event is not None and event.widget is not self.root:
            return
        if self._anim_job is not None:
            try:
                self.root.after_cancel(self._anim_job)
            except tk.TclError:
                pass
            self._anim_job = None
        if self._toast_job is not None:
            try:
                self.root.after_cancel(self._toast_job)
            except tk.TclError:
                pass
            self._toast_job = None

    def _animate(self):
        if not self.root.winfo_exists():
            return
        self._anim_step = (self._anim_step + 1) % 360
        step = self._anim_step
        pulse = (1 + math.sin(step * 0.14)) / 2
        try:
            self.brand_canvas.itemconfigure(self.brand_ring, start=(step * 6) % 360)
            for canvas, item, cx, cy in (
                    (self.live_canvas, self.live_dot, 6.0, 6.0),
                    (self.system_canvas, self.system_dot, 6.0, 6.0),
                    (self.status_canvas, self.status_dot, 7.0, 7.0)):
                radius = 2.4 + 1.8 * pulse
                canvas.coords(item, cx - radius, cy - radius, cx + radius, cy + radius)
        except tk.TclError:
            return
        self._anim_job = self.root.after(60, self._animate)

    def _build_shell(self):
        sidebar = tk.Frame(self.root, background=COLORS["navy"], width=222)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.columnconfigure(0, weight=1)
        sidebar.rowconfigure(3, weight=1)

        brand = tk.Frame(sidebar, background=COLORS["navy"])
        brand.grid(row=0, column=0, sticky="ew", padx=22, pady=(20, 14))
        self.brand_canvas = tk.Canvas(brand, width=54, height=54, background=COLORS["navy"],
                                      highlightthickness=0)
        self.brand_ring = self.brand_canvas.create_arc(
            3, 3, 51, 51, start=0, extent=110, style="arc", outline=COLORS["teal"], width=2)
        self.brand_canvas.create_oval(11, 11, 43, 43, outline=COLORS["teal"], width=1)
        self.brand_canvas.create_text(27, 26, text="+", fill="white",
                                      font=(FONT_FAMILY, 21, "bold"))
        self.brand_canvas.pack(anchor="w", pady=(0, 12))
        tk.Label(brand, text="Campus\nPharmacy", background=COLORS["navy"], foreground="white",
                 font=(FONT_FAMILY, 18, "bold"), justify="left").pack(anchor="w")
        tk.Label(brand, text="Clinical inventory workspace", background=COLORS["navy"],
                 foreground=COLORS["sidebar_muted"], font=(FONT_FAMILY, 8),
                 justify="left", anchor="w").pack(anchor="w", pady=(5, 0))

        tk.Label(sidebar, text="W O R K S P A C E", background=COLORS["navy"],
                 foreground=COLORS["sidebar_muted"], font=(FONT_FAMILY, 8, "bold"),
                 anchor="w").grid(row=1, column=0, sticky="ew", padx=24)

        navigation = tk.Frame(sidebar, background=COLORS["navy"])
        navigation.grid(row=2, column=0, sticky="ew", padx=12, pady=(10, 0))
        for number, (key, title, _) in enumerate(self.PAGES, 1):
            row = tk.Frame(navigation, background=COLORS["navy"])
            row.pack(fill="x", pady=2)
            accent = tk.Frame(row, background=COLORS["navy"], width=3)
            accent.pack(side="left", fill="y")
            button = tk.Button(
                row, text=f"{number:02}    {title}", anchor="w", relief="flat", borderwidth=0,
                padx=12, pady=8, background=COLORS["navy"], foreground=COLORS["sidebar_text"],
                activebackground=COLORS["nav_hover"], activeforeground="white", cursor="hand2",
                highlightthickness=0, font=(FONT_FAMILY, 10),
                command=lambda page=key: self.show_page(page),
            )
            button.pack(side="left", fill="x", expand=True)
            self.nav_buttons[key] = button
            self.nav_accents[key] = accent

        demo = tk.Frame(sidebar, background=COLORS["navy"])
        demo.grid(row=4, column=0, sticky="ew", padx=18, pady=(10, 0))
        tk.Button(
            demo, text="Load fictional demo data", anchor="w", relief="flat", borderwidth=0,
            padx=12, pady=8, background=COLORS["nav_hover"], foreground="white",
            activebackground=COLORS["nav_active"], activeforeground="white", cursor="hand2",
            highlightthickness=0, font=(FONT_FAMILY, 9, "bold"),
            command=self.handle_load_demo,
        ).pack(fill="x")

        system = tk.Frame(sidebar, background=COLORS["navy"])
        system.grid(row=5, column=0, sticky="ew", padx=22, pady=(12, 6))
        self.system_canvas = tk.Canvas(system, width=12, height=12, background=COLORS["navy"],
                                       highlightthickness=0)
        self.system_dot = self.system_canvas.create_oval(3, 3, 9, 9, fill=COLORS["teal"], outline="")
        self.system_canvas.pack(side="left", padx=(0, 8))
        self.system_label = tk.Label(system, textvariable=self.db_status, background=COLORS["navy"],
                                     foreground=COLORS["sidebar_text"],
                                     font=(FONT_FAMILY, 8, "bold"))
        self.system_label.pack(side="left")

        tk.Label(sidebar, text="CSC2105  /  GROUP PROJECT\nDesktop workspace", justify="left",
                 anchor="w", background=COLORS["navy"], foreground=COLORS["sidebar_muted"],
                 font=(FONT_FAMILY, 8), padx=22, pady=12).grid(row=6, column=0, sticky="ew")

        main = ttk.Frame(self.root, style="App.TFrame")
        main.grid(row=0, column=1, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)
        top = tk.Frame(main, background="white", height=62)
        top.grid(row=0, column=0, sticky="ew")
        top.grid_propagate(False)
        tk.Frame(top, background=COLORS["border"], height=1).pack(side="bottom", fill="x")
        self.breadcrumb = tk.Label(top, text="WORKSPACE  /  MEDICINES", background="white",
                                   foreground=COLORS["muted"], font=(FONT_FAMILY, 9, "bold"))
        self.breadcrumb.pack(side="left", padx=28)
        self.top_caption = tk.Label(top, text="CAMPUS PHARMACY", background="white",
                                    foreground=COLORS["teal"], font=(FONT_FAMILY, 9, "bold"))
        self.top_caption.pack(side="right", padx=(0, 22))
        self.live_canvas = tk.Canvas(top, width=12, height=12, background="white", highlightthickness=0)
        self.live_dot = self.live_canvas.create_oval(3, 3, 9, 9, fill=COLORS["teal"], outline="")
        self.live_canvas.pack(side="right", padx=(0, 6))

        body = ttk.Frame(main, style="App.TFrame", padding=(26, 18, 26, 16))
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(2, weight=1)
        heading = ttk.Frame(body, style="App.TFrame")
        heading.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        tk.Frame(heading, background=COLORS["teal"], height=3, width=46).pack(anchor="w", pady=(0, 9))
        self.page_title = ttk.Label(heading, style="Title.TLabel")
        self.page_title.pack(anchor="w")
        self.page_subtitle = ttk.Label(heading, style="Subtitle.TLabel")
        self.page_subtitle.pack(anchor="w", pady=(3, 0))

        stats = ttk.Frame(body, style="App.TFrame")
        self.stats_frame = stats
        stats.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        for column, (key, caption) in enumerate((
                ("medicines", "REGISTERED MEDICINES"), ("branches", "PHARMACY BRANCHES"),
                ("pending", "PENDING PRESCRIPTIONS"), ("low_stock", "LOW-STOCK ITEMS"))):
            stats.columnconfigure(column, weight=1, uniform="stat")
            card = self._card(stats, padding=(14, 10))
            card.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 10, 0))
            colour = COLORS["warning"] if key == "low_stock" else COLORS["teal"]
            tk.Frame(card, background=colour, width=3).pack(side="left", fill="y", padx=(0, 10))
            value = ttk.Label(card, textvariable=self.stats[key], style="Stat.TLabel")
            value.pack(side="left", padx=(0, 10))
            self.stat_values[key] = value
            ttk.Label(card, text=caption, style="StatLabel.TLabel", wraplength=105).pack(side="left")

        self.page_host = ttk.Frame(body, style="App.TFrame")
        self.page_host.grid(row=2, column=0, sticky="nsew")
        self.page_host.columnconfigure(0, weight=1)
        self.page_host.rowconfigure(0, weight=1)

        footer = ttk.Frame(main, style="Card.TFrame", padding=(26, 10))
        footer.grid(row=2, column=0, sticky="ew")
        self.status_canvas = tk.Canvas(footer, width=14, height=14, background=COLORS["card"],
                                       highlightthickness=0)
        self.status_dot = self.status_canvas.create_oval(4, 4, 10, 10, fill=COLORS["teal"], outline="")
        self.status_canvas.pack(side="left", padx=(0, 8))
        self.status_label = ttk.Label(footer, textvariable=self.status, style="Success.TLabel")
        self.status_label.pack(side="left")
        self.db_path_label = tk.Label(footer, text=self._display_db_path(), background=COLORS["card"],
                                      foreground=COLORS["muted"], font=(FONT_FAMILY, 8),
                                      anchor="e")
        self.db_path_label.pack(side="right", padx=(16, 0))

    def _display_db_path(self):
        path = str(self.db_path)
        return f"DB  ·  {path}" if len(path) <= 72 else f"DB  ·  …{path[-68:]}"

    @staticmethod
    def _card(parent, padding=20):
        return ttk.Frame(parent, style="Panel.TFrame", padding=padding)

    def _page(self, key):
        page = ttk.Frame(self.page_host, style="App.TFrame")
        page.grid(row=0, column=0, sticky="nsew")
        page.columnconfigure(0, minsize=345)
        page.columnconfigure(1, weight=1)
        page.rowconfigure(0, weight=1)
        self.pages[key] = page
        return page

    @staticmethod
    def _field(parent, label, row, column=0, *, combo=False, variable=None):
        holder = ttk.Frame(parent, style="Card.TFrame")
        holder.grid(row=row, column=column, sticky="ew", pady=(0, 10))
        ttk.Label(holder, text=label.upper(), style="FieldLabel.TLabel").pack(anchor="w", pady=(0, 4))
        widget = (ttk.Combobox(holder, state="readonly", width=18) if combo else
                  ttk.Entry(holder, width=18, textvariable=variable))
        widget.pack(fill="x")
        return widget

    @staticmethod
    def _table(parent, columns, *, height=7):
        holder = ttk.Frame(parent, style="Card.TFrame")
        holder.columnconfigure(0, weight=1)
        holder.rowconfigure(0, weight=1)
        numeric = {"price", "quantity", "reorder"}
        tree = ttk.Treeview(holder, columns=[item[0] for item in columns],
                            show="headings", selectmode="browse", height=height, style="Data.Treeview")
        for key, title, width in columns:
            anchor = "e" if key in numeric else "w"
            tree.heading(key, text=title, anchor=anchor)
            tree.column(key, width=width, minwidth=55, anchor=anchor, stretch=True)
        tree.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(holder, orient="vertical", command=tree.yview,
                                 style="Slim.Vertical.TScrollbar")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(holder, orient="horizontal", command=tree.xview,
                                   style="Slim.Horizontal.TScrollbar")
        horizontal.grid(row=1, column=0, sticky="ew")
        horizontal.grid_remove()
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        tree.tag_configure("alternate", background=COLORS["zebra"])
        tree.tag_configure("controlled", foreground=COLORS["warning"])
        tree.tag_configure("warning", foreground=COLORS["warning"], background=COLORS["warning_light"])
        tree.tag_configure("out_of_stock", foreground=COLORS["red"], background=COLORS["red_light"])
        tree.tag_configure("pending", foreground=COLORS["warning"])
        tree.tag_configure("done", foreground=COLORS["success"])
        tree.tag_configure("cancelled", foreground=COLORS["danger"])

        def _sync_scroll():
            if not tree.winfo_exists():
                return
            first, last = tree.xview()
            if last - first < 0.999:
                horizontal.grid()
            else:
                horizontal.grid_remove()

        def _schedule_sync(_event=None):
            holder.after_idle(_sync_scroll)

        holder.bind("<Configure>", _schedule_sync)

        empty = ttk.Frame(holder, style="Card.TFrame", padding=18)
        icon = tk.Canvas(empty, width=46, height=46, background=COLORS["card"], highlightthickness=0)
        draw_capsule(icon)
        icon.pack(pady=(0, 10))
        empty._title = ttk.Label(empty, text="", style="CardTitle.TLabel")
        empty._title.pack(pady=(0, 6))
        empty._message = ttk.Label(empty, text="", style="Muted.TLabel",
                                   justify="center", wraplength=320)
        empty._message.pack()
        tree._empty_frame = empty
        return holder, tree

    @staticmethod
    def _set_empty(tree, title=None, message=""):
        frame = getattr(tree, "_empty_frame", None)
        if frame is None:
            return
        if title:
            frame._title.configure(text=title)
            frame._message.configure(text=message)
            frame.place(relx=0.5, rely=0.52, anchor="center")
            frame.lift()
        else:
            frame.place_forget()

    @staticmethod
    def _replace_rows(tree, records):
        selected = tree.selection()
        frame = getattr(tree, "_empty_frame", None)
        if frame is not None:
            frame.place_forget()
        tree.delete(*tree.get_children())
        for index, (iid, values, tags) in enumerate(records):
            tree.insert("", "end", iid=str(iid), values=values,
                        tags=("alternate",) + tags if index % 2 else tags)
        if selected and tree.exists(selected[0]):
            tree.selection_set(selected[0])

    def _build_medicines(self):
        page = self._page("medicines")
        form = self._card(page)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 18))
        form.columnconfigure(0, weight=1)
        ttk.Label(form, text="Register medicine", style="CardTitle.TLabel").grid(row=0, sticky="w", pady=(0, 14))
        self.medicine_code_entry = self._field(form, "Medicine code", 1)
        self.medicine_name_entry = self._field(form, "Medicine name", 2)
        amounts = ttk.Frame(form, style="Card.TFrame")
        amounts.grid(row=3, sticky="ew")
        amounts.columnconfigure((0, 1), weight=1, uniform="amount")
        self.unit_price_entry = self._field(amounts, "Unit price", 0, 0)
        self.unit_price_entry.master.grid_configure(padx=(0, 10))
        self.reorder_level_entry = self._field(amounts, "Reorder level", 0, 1)
        ttk.Label(form, text="MEDICINE TYPE", style="FieldLabel.TLabel").grid(row=4, sticky="w", pady=(0, 3))
        radios = ttk.Frame(form, style="Card.TFrame")
        radios.grid(row=5, sticky="ew", pady=(0, 10))
        for category in ("Ordinary", "Controlled"):
            ttk.Radiobutton(radios, text=category, variable=self.medicine_type,
                            value=category).pack(side="left", padx=(0, 18))
        actions = ttk.Frame(form, style="Card.TFrame")
        actions.grid(row=6, sticky="ew")
        ttk.Button(actions, text="Save medicine", style="Primary.TButton",
                   command=self.handle_register).pack(side="left", padx=(0, 9))
        ttk.Button(actions, text="Clear", style="Secondary.TButton",
                   command=self.clear_medicine_form).pack(side="left")
        ttk.Label(form, text="Controlled medicines require an approved prescriber at dispensing.",
                  style="Muted.TLabel", wraplength=290).grid(row=7, sticky="w", pady=(12, 0))
        catalogue = self._card(page)
        catalogue.grid(row=0, column=1, sticky="nsew")
        catalogue.columnconfigure(0, weight=1)
        catalogue.rowconfigure(2, weight=1)
        ttk.Label(catalogue, text="Medicine catalogue", style="CardTitle.TLabel").grid(row=0, sticky="w", pady=(0, 10))
        search = ttk.Frame(catalogue, style="Card.TFrame")
        search.grid(row=1, sticky="ew", pady=(0, 8))
        search.columnconfigure(0, weight=1)
        search_entry = ttk.Entry(search, textvariable=self.medicine_search)
        search_entry.grid(row=0, column=0, sticky="ew")
        tk.Button(search, text="Clear", relief="flat", borderwidth=0, background=COLORS["card"],
                  foreground=COLORS["muted"], activebackground=COLORS["card"],
                  activeforeground=COLORS["ink"], cursor="hand2", padx=10,
                  font=(FONT_FAMILY, 9, "bold"),
                  command=lambda: self.medicine_search.set("")).grid(row=0, column=1, padx=(8, 0))
        # A persistent label avoids hiding the purpose of the search when typing.
        ttk.Label(catalogue, text="Search by medicine code or name", style="Muted.TLabel").grid(row=3, sticky="w", pady=(8, 0))
        holder, self.medicine_tree = self._table(catalogue, (
            ("code", "CODE", 80), ("name", "MEDICINE", 145),
            ("type", "TYPE", 95), ("price", "UNIT PRICE", 90)))
        holder.grid(row=2, sticky="nsew")
        ttk.Label(catalogue, textvariable=self.catalogue_caption, style="Muted.TLabel").grid(row=4, sticky="w", pady=(5, 0))

    def _build_branches(self):
        page = self._page("branches")
        form = self._card(page)
        form.grid(row=0, column=0, sticky="new", padx=(0, 18))
        form.columnconfigure(0, weight=1)
        ttk.Label(form, text="Create a branch", style="CardTitle.TLabel").grid(row=0, sticky="w", pady=(0, 16))
        self.branch_name_entry = self._field(form, "Branch name", 1)
        ttk.Button(form, text="Create branch", style="Primary.TButton",
                   command=self.handle_create_branch).grid(row=2, sticky="w", pady=(0, 16))
        ttk.Label(form, text="Each branch has its own stock balance.\nCreate a branch before receiving stock.",
                  style="Muted.TLabel", wraplength=290).grid(row=3, sticky="w")
        card = self._card(page)
        card.grid(row=0, column=1, sticky="nsew")
        card.columnconfigure(0, weight=1)
        card.rowconfigure(1, weight=1)
        ttk.Label(card, text="Your branches", style="CardTitle.TLabel").grid(row=0, sticky="w", pady=(0, 16))
        holder, self.branch_tree = self._table(card, (("id", "ID", 70), ("name", "BRANCH NAME", 300)))
        holder.grid(row=1, sticky="nsew")
        ttk.Label(card, textvariable=self.branch_caption, style="Muted.TLabel").grid(row=2, sticky="w", pady=(12, 0))

    def _build_stock(self):
        page = self._page("stock")
        form = self._card(page)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 18))
        form.columnconfigure(0, weight=1)
        ttk.Label(form, text="Record a receipt", style="CardTitle.TLabel").grid(row=0, sticky="w", pady=(0, 17))
        self.stock_branch_combo = self._field(form, "Receiving branch", 1, combo=True)
        self.stock_branch_combo.bind("<<ComboboxSelected>>", self._render_stock)
        self.stock_medicine_combo = self._field(form, "Medicine code", 2, combo=True)
        self.stock_medicine_combo.bind("<<ComboboxSelected>>", self._update_medicine_hint)
        self.stock_quantity_entry = self._field(form, "Quantity received", 3)
        ttk.Button(form, text="Receive stock", style="Primary.TButton",
                   command=self.handle_receive_stock).grid(row=4, sticky="w", pady=(2, 18))
        ttk.Label(form, textvariable=self.medicine_hint, style="Muted.TLabel", wraplength=290).grid(row=5, sticky="w")
        card = self._card(page)
        card.grid(row=0, column=1, sticky="nsew")
        card.columnconfigure(0, weight=1)
        card.rowconfigure(2, weight=1)
        ttk.Label(card, text="Branch inventory", style="CardTitle.TLabel").grid(row=0, sticky="w")
        ttk.Label(card, textvariable=self.stock_caption, style="Muted.TLabel", wraplength=470).grid(row=1, sticky="w", pady=(5, 14))
        holder, self.stock_tree = self._table(card, (
            ("code", "CODE", 85), ("name", "MEDICINE", 150),
            ("quantity", "ON HAND", 80), ("reorder", "REORDER", 80)))
        holder.grid(row=2, sticky="nsew")
        ttk.Label(card, text="Highlighted rows are at or below their reorder level.", style="Muted.TLabel",
                  wraplength=470).grid(row=3, sticky="w", pady=(12, 0))

    def _build_prescription(self):
        page = self._page("prescription")
        form = self._card(page)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 18))
        form.columnconfigure(0, weight=1)
        ttk.Label(form, text="Prescription details", style="CardTitle.TLabel").grid(row=0, sticky="w", pady=(0, 14))
        identity = ttk.Frame(form, style="Card.TFrame")
        identity.grid(row=1, sticky="ew")
        identity.columnconfigure((0, 1), weight=1, uniform="identity")
        self.prescription_patient_entry = self._field(identity, "Fictional patient ID", 0)
        self.prescription_patient_entry.master.grid_configure(padx=(0, 10))
        self.prescription_branch_combo = self._field(identity, "Branch", 0, 1, combo=True)
        line = ttk.Frame(form, style="Card.TFrame")
        line.grid(row=2, sticky="ew")
        line.columnconfigure(0, weight=3)
        line.columnconfigure(1, weight=1)
        self.prescription_medicine_combo = self._field(line, "Medicine code", 0, combo=True)
        self.prescription_medicine_combo.master.grid_configure(padx=(0, 10))
        self.prescription_quantity_entry = self._field(line, "Quantity", 0, 1)
        self.prescription_quantity_entry.configure(width=6)
        self.prescription_quantity_entry.bind("<Return>", lambda _event: self.handle_add_line())
        ttk.Button(form, text="+  Add line", style="Secondary.TButton",
                   command=self.handle_add_line).grid(row=3, sticky="ew")
        ttk.Label(form, text="Controlled medicines ask for an approved prescriber code when dispensing.",
                  style="Muted.TLabel", wraplength=290).grid(row=4, sticky="w", pady=(12, 0))
        card = self._card(page)
        card.grid(row=0, column=1, sticky="nsew")
        card.columnconfigure(0, weight=1)
        card.rowconfigure(2, weight=1)
        ttk.Label(card, text="Prescription draft", style="CardTitle.TLabel").grid(row=0, sticky="w")
        ttk.Label(card, textvariable=self.draft_caption, style="Muted.TLabel").grid(row=1, sticky="w", pady=(5, 14))
        holder, self.prescription_lines_list = self._table(card, (
            ("code", "CODE", 90), ("name", "MEDICINE", 170), ("quantity", "QUANTITY", 90)), height=5)
        holder.grid(row=2, sticky="nsew")
        actions = ttk.Frame(card, style="Card.TFrame")
        actions.grid(row=3, sticky="ew", pady=(14, 0))
        ttk.Button(actions, text="Save prescription", style="Primary.TButton",
                   command=self.handle_save_prescription).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Remove line", style="Secondary.TButton",
                   command=self.handle_remove_line).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Clear draft", style="Secondary.TButton",
                   command=self.handle_clear_draft).pack(side="left")
        self._render_draft()

    def _build_dispense(self):
        page = self._page("dispense")
        page.columnconfigure(0, weight=1, minsize=0)
        page.columnconfigure(1, weight=0, minsize=330)
        card = self._card(page)
        card.grid(row=0, column=0, sticky="nsew", padx=(0, 18))
        card.columnconfigure(0, weight=1)
        card.rowconfigure(2, weight=1)
        toolbar = ttk.Frame(card, style="Card.TFrame")
        toolbar.grid(row=0, sticky="ew", pady=(0, 6))
        ttk.Label(toolbar, text="Saved prescriptions", style="CardTitle.TLabel").pack(side="left")
        ttk.Button(toolbar, text="Refresh", style="Secondary.TButton",
                   command=self.refresh_all).pack(side="right")
        ttk.Label(card, textvariable=self.dispense_caption, style="Muted.TLabel").grid(row=1, sticky="w", pady=(0, 13))
        holder, self.dispense_tree = self._table(card, (
            ("id", "ID", 60), ("patient", "PATIENT ID", 165),
            ("branch", "BRANCH", 180), ("status", "STATUS", 115)))
        holder.grid(row=2, sticky="nsew")
        self.dispense_tree.bind("<<TreeviewSelect>>", self._update_dispense_selection)
        actions = ttk.Frame(card, style="Card.TFrame")
        actions.grid(row=3, sticky="ew", pady=(14, 0))
        self.dispense_button = ttk.Button(actions, text="Dispense selected", style="Primary.TButton",
                                          command=self.handle_dispense, state="disabled")
        self.dispense_button.pack(side="left", padx=(0, 14))
        self.cancel_button = ttk.Button(actions, text="Cancel selected", style="Secondary.TButton",
                                        command=self.handle_cancel_prescription, state="disabled")
        self.cancel_button.pack(side="left", padx=(0, 14))
        ttk.Label(actions, text="Only pending prescriptions can change status.",
                  style="Muted.TLabel", wraplength=230).pack(side="left")

        detail = self._card(page)
        detail.grid(row=0, column=1, sticky="nsew")
        detail.columnconfigure(0, weight=1)
        detail.rowconfigure(3, weight=1)
        ttk.Label(detail, text="Prescription detail", style="CardTitle.TLabel").grid(row=0, sticky="w")
        self.detail_status = tk.StringVar(master=self.root, value="")
        self.detail_status_label = ttk.Label(detail, textvariable=self.detail_status, style="Muted.TLabel")
        self.detail_status_label.grid(row=1, sticky="w", pady=(8, 6))
        self.detail_meta = tk.StringVar(master=self.root, value="Select a prescription to review its lines.")
        ttk.Label(detail, textvariable=self.detail_meta, style="Muted.TLabel",
                  wraplength=286, justify="left").grid(row=2, sticky="w", pady=(0, 12))
        holder, self.detail_tree = self._table(detail, (
            ("code", "CODE", 70), ("name", "MEDICINE", 140), ("quantity", "QTY", 50)), height=6)
        holder.grid(row=3, sticky="nsew")
        ttk.Label(detail, text="Stock is deducted only when dispensing succeeds.",
                  style="Muted.TLabel", wraplength=286).grid(row=4, sticky="w", pady=(12, 0))

    def show_page(self, key):
        if key not in self.pages:
            raise ValueError(f"The requested workspace is not available: {key}.")
        self.current_page = key
        for page_key, frame in self.pages.items():
            if page_key == key:
                frame.grid()
            else:
                frame.grid_remove()
        _, title, subtitle = next(page for page in self.PAGES if page[0] == key)
        self.page_title.configure(text=title)
        self.page_subtitle.configure(text=subtitle)
        self.breadcrumb.configure(text=f"WORKSPACE  /  {title.upper()}")
        for page_key, button in self.nav_buttons.items():
            active = page_key == key
            button.configure(background="#214F5B" if active else COLORS["navy"],
                             foreground="white" if active else "#C3D2DA",
                             font=("Segoe UI", 10, "bold" if active else "normal"))
            accent = self.nav_accents.get(page_key)
            if accent is not None:
                accent.configure(background=COLORS["teal"] if active else COLORS["navy"])
        self.refresh_all()

    def _adapt_layout(self, event):
        if event.widget != self.root:
            return
        self.status_label.configure(wraplength=max(350, event.width - 270))
        compact = event.height < 760
        if compact == self._compact_mode:
            return
        self._compact_mode = compact
        if compact:
            self.stats_frame.grid_remove()
            self.top_caption.configure(text="", textvariable=self.compact_summary)
        else:
            self.stats_frame.grid()
            self.top_caption.configure(textvariable="", text="CAMPUS PHARMACY")

    def _notify(self, text, *, error=False):
        self.status.set(text)
        self.status_label.configure(style="Error.TLabel" if error else "Success.TLabel")
        if hasattr(self, "status_canvas"):
            self.status_canvas.itemconfigure(self.status_dot,
                                            fill=COLORS["red"] if error else COLORS["teal"])
        if not error:
            self._show_toast(text)

    def _show_toast(self, text, *, error=False):
        if not self.root.winfo_exists():
            return
        if self._toast_job is not None:
            try:
                self.root.after_cancel(self._toast_job)
            except tk.TclError:
                pass
            self._toast_job = None
        if self.toast_frame is not None:
            try:
                self.toast_frame.destroy()
            except tk.TclError:
                pass
        frame = tk.Frame(self.root, background=COLORS["border"], padx=1, pady=1)
        inner = tk.Frame(frame, background=COLORS["card"], padx=14, pady=10)
        inner.pack(fill="both", expand=True)
        tk.Frame(inner, background=COLORS["red"] if error else COLORS["teal"],
                 width=3).pack(side="left", fill="y", padx=(0, 10))
        tk.Label(inner, text=text, background=COLORS["card"], foreground=COLORS["ink"],
                 font=(FONT_FAMILY, 9), justify="left", wraplength=340).pack(side="left")
        frame.place(relx=1.0, rely=1.0, x=-22, y=-52, anchor="se")
        frame.lift()
        self.toast_frame = frame
        self._toast_job = self.root.after(3800, self._hide_toast)

    def _hide_toast(self):
        self._toast_job = None
        if self.toast_frame is None:
            return
        try:
            self.toast_frame.destroy()
        except tk.TclError:
            pass
        self.toast_frame = None

    def _set_db_status(self, online):
        self.db_status.set("DATABASE READY" if online else "DATABASE OFFLINE")
        if hasattr(self, "system_canvas"):
            self.system_canvas.itemconfigure(
                self.system_dot, fill=COLORS["teal"] if online else COLORS["red"])

    def _error(self, title, text):
        self._notify(text, error=True)
        messagebox.showerror(f"Campus Pharmacy | {title}", text, parent=self.root)

    @staticmethod
    def _set_choices(combo, choices, *, default=False):
        current = combo.get()
        combo.configure(values=choices)
        combo.set(current if current in choices else (choices[0] if choices and default else ""))

    def refresh_all(self):
        self.refresh_stock_choices()
        self.refresh_prescriptions()
        if self.current_page == "reports":
            self.low_stock_tab.refresh()
        low_stock_count = 0
        for branch in self.branches:
            try:
                low_stock_count += len(list_low_stock(branch.id, db_path=self.db_path))
            except (PharmacyError, sqlite3.Error):
                self._set_db_status(False)
                break
        self.stats["medicines"].set(str(len(self.medicines)))
        self.stats["branches"].set(str(len(self.branches)))
        self.stats["pending"].set(str(sum(item.status == "Pending" for item in self.prescriptions)))
        self.stats["low_stock"].set(str(low_stock_count))
        alert = self.stat_values.get("low_stock")
        if alert is not None:
            alert.configure(style="StatAlert.TLabel" if low_stock_count else "Stat.TLabel")
        self.compact_summary.set(f"{self.stats['medicines'].get()} medicines   /   "
                                 f"{self.stats['branches'].get()} branches   /   "
                                 f"{self.stats['pending'].get()} pending   /   "
                                 f"{self.stats['low_stock'].get()} low stock")

    def refresh_stock_choices(self, event=None):
        try:
            self.branches = list_branches(db_path=self.db_path)
            self.medicines = list_medicines(db_path=self.db_path)
            self._set_db_status(True)
        except sqlite3.Error:
            self.branches, self.medicines = [], []
            self._set_db_status(False)
            self._error("Workspace data unavailable", "Branches and medicines could not be loaded. Refresh the workspace and try again.")
        self.branch_ids = {branch.name: branch.id for branch in self.branches}
        for combo in (self.stock_branch_combo, self.prescription_branch_combo):
            self._set_choices(combo, list(self.branch_ids), default=True)
        for combo in (self.stock_medicine_combo, self.prescription_medicine_combo):
            self._set_choices(combo, [medicine.code for medicine in self.medicines])
        self._render_medicines()
        self._replace_rows(self.branch_tree, [(branch.id, (branch.id, branch.name), ()) for branch in self.branches])
        if not self.branches:
            self._set_empty(self.branch_tree, "No branches yet",
                            "Create your first branch on the left to get started.")
        self.branch_caption.set(f"{len(self.branches)} branch(es)." if self.branches else "No branches yet. Create your first branch on the left.")
        self._render_stock()
        self._update_medicine_hint()

    def _render_medicines(self):
        query = self.medicine_search.get().strip().casefold()
        matches = [item for item in self.medicines if query in f"{item.code} {item.name}".casefold()]
        self._replace_rows(self.medicine_tree, [(item.code, (item.code, item.name, item.medicine_type,
                            f"{item.unit_price:,.2f}"),
                            ("controlled",) if item.medicine_type == "Controlled" else ())
                           for item in matches])
        if not self.medicines:
            self._set_empty(self.medicine_tree, "No medicines yet",
                            "Register your first medicine on the left to see it here.")
        elif not matches:
            self._set_empty(self.medicine_tree, "No matches",
                            "No medicine code or name matches your search.")
        self.catalogue_caption.set(f"Showing {len(matches)} of {len(self.medicines)} medicines." if self.medicines
                                   else "No medicines yet. Register your first medicine on the left.")

    def _render_stock(self, event=None):
        branch_name = self.stock_branch_combo.get()
        branch_id = self.branch_ids.get(branch_name)
        self.stock_tree.delete(*self.stock_tree.get_children())
        if branch_id is None:
            self.stock_caption.set("Create a branch and register a medicine to receive stock.")
            self._set_empty(self.stock_tree, "No branch selected",
                            "Create a branch and register a medicine to receive stock.")
            return
        try:
            items = list_stock(branch_id, db_path=self.db_path)
        except (ValueError, sqlite3.Error):
            self.stock_caption.set("Inventory could not be loaded for the selected branch. Reselect the branch or refresh the workspace.")
            self._set_empty(self.stock_tree, "Inventory unavailable",
                            "Reselect the branch or refresh the workspace to try again.")
            return
        self._replace_rows(self.stock_tree, [(item.medicine_code,
            (item.medicine_code, item.name, item.quantity, item.reorder_level),
            ("out_of_stock",) if item.quantity == 0 else
            ("warning",) if item.quantity <= item.reorder_level else ()) for item in items])
        if not items:
            self._set_empty(self.stock_tree, "No tracked stock",
                            f"{branch_name} has no tracked stock yet. Record a receipt on the left.")
        low_count = sum(item.quantity <= item.reorder_level for item in items)
        self.stock_caption.set(f"{branch_name}  /  {len(items)} tracked medicine(s)  /  "
                               f"{low_count} at or below reorder" if items
                               else f"{branch_name} has no tracked stock yet. Record a receipt on the left.")

    def _update_medicine_hint(self, event=None):
        code = self.stock_medicine_combo.get()
        medicine = next((item for item in self.medicines if item.code == code), None)
        self.medicine_hint.set(f"{medicine.name}\n{medicine.medicine_type} · Reorder at {medicine.reorder_level}"
                               if medicine else "Register a medicine first, then choose its code above.")

    def handle_load_demo(self):
        try:
            initialize_database(db_path=self.db_path, seed=True)
        except (OSError, sqlite3.Error, PharmacyError) as error:
            self._error("Demo data unavailable", f"Fictional demo data could not be loaded. {error}")
            return
        self.refresh_all()
        self._notify("Fictional demo data is ready. Use the scenario guide for a complete walkthrough.")

    def clear_medicine_form(self):
        for entry in (self.medicine_code_entry, self.medicine_name_entry,
                      self.unit_price_entry, self.reorder_level_entry):
            entry.delete(0, tk.END)
        self.medicine_type.set("Ordinary")
        self.medicine_code_entry.focus_set()

    def handle_register(self):
        code, name = self.medicine_code_entry.get().strip(), self.medicine_name_entry.get().strip()
        price, reorder = self.unit_price_entry.get().strip(), self.reorder_level_entry.get().strip()
        if not code:
            self._error("Medicine details required", "Enter a medicine code before registering the medicine.")
            return
        if not name:
            self._error("Medicine details required", "Enter the medicine name before registering the medicine.")
            return
        try:
            amount = Decimal(price)
        except InvalidOperation:
            self._error("Invalid unit price", "Enter a valid unit price, using up to two decimal places (for example, 12.50).")
            return
        if not amount.is_finite() or amount <= 0:
            self._error("Invalid unit price", "Enter a valid unit price greater than zero.")
            return
        if not reorder.isdecimal():
            self._error("Invalid reorder level", "Enter a whole number of zero or more for the reorder level (for example, 10).")
            return
        try:
            medicine = register_medicine(code, name, price, int(reorder), self.medicine_type.get(), db_path=self.db_path)
        except ValueError as error:
            self._error("Medicine not registered", str(error))
            return
        except sqlite3.Error:
            self._error("Medicine not saved", "The medicine could not be saved. Your entries have been retained. Please try again.")
            return
        self.clear_medicine_form()
        self.refresh_all()
        self._notify(f"Medicine {medicine.code} saved to your catalogue.")

    def handle_create_branch(self):
        try:
            branch = create_branch(self.branch_name_entry.get(), db_path=self.db_path)
        except ValueError as error:
            self._error("Branch not created", str(error))
            return
        except sqlite3.Error:
            self._error("Branch not created", "The branch could not be saved. Check the branch name and try again.")
            return
        self.branch_name_entry.delete(0, tk.END)
        self.refresh_all()
        self.branch_tree.selection_set(str(branch.id))
        self._notify(f"Branch {branch.name} created. You can now receive stock there.")

    def handle_receive_stock(self):
        branch_name, code = self.stock_branch_combo.get(), self.stock_medicine_combo.get()
        if branch_name not in self.branch_ids or not code:
            self._error("Stock receipt incomplete", "Select a receiving branch and a registered medicine before recording the receipt.")
            return
        try:
            quantity = int(self.stock_quantity_entry.get().strip())
            if quantity <= 0:
                raise ValueError
        except ValueError:
            self._error("Invalid receipt quantity", "Enter a whole number greater than zero for the quantity received (for example, 20).")
            return
        try:
            total = receive_stock(self.branch_ids[branch_name], code, quantity, db_path=self.db_path)
        except ValueError as error:
            self._error("Stock not received", str(error))
            return
        except sqlite3.Error:
            self._error("Stock receipt not saved", "The stock receipt could not be saved. Refresh the branch inventory before trying again.")
            return
        self.stock_quantity_entry.delete(0, tk.END)
        self.refresh_all()
        self._notify(f"Received {quantity} of {code} at {branch_name}. New quantity: {total}.")

    def _render_draft(self):
        names = {item.code: item.name for item in self.medicines}
        self._replace_rows(self.prescription_lines_list, [(index, (code, names.get(code, code), quantity), ())
                           for index, (code, quantity) in enumerate(self.draft_lines)])
        if not self.draft_lines:
            self._set_empty(self.prescription_lines_list, "Draft is empty",
                            "Add a medicine line on the left to build the prescription.")
        count, units = len(self.draft_lines), sum(quantity for _, quantity in self.draft_lines)
        controlled = sum(1 for code, _ in self.draft_lines
                         if any(item.code == code and item.medicine_type == "Controlled"
                                for item in self.medicines))
        if count:
            suffix = f" · {controlled} controlled" if controlled else ""
            self.draft_caption.set(f"{count} line(s) · {units} unit(s){suffix} · Not saved yet")
        else:
            self.draft_caption.set("No medicine lines added yet.")

    def handle_add_line(self):
        code = self.prescription_medicine_combo.get()
        if code not in {item.code for item in self.medicines}:
            self._error("Prescription line incomplete", "Select a registered medicine before adding it to the prescription.")
            return
        try:
            quantity = int(self.prescription_quantity_entry.get().strip())
            if quantity <= 0:
                raise ValueError
        except ValueError:
            self._error("Invalid prescription quantity", "Enter a whole number greater than zero for the prescribed quantity.")
            return
        self.draft_lines.append((code, quantity))
        self.prescription_quantity_entry.delete(0, tk.END)
        self._render_draft()
        self._notify(f"Added {code} to the prescription draft. Save it when all lines are ready.")

    def handle_remove_line(self):
        selected = self.prescription_lines_list.selection()
        if not selected:
            self._notify("Select a line in the draft to remove it.")
            return
        self.draft_lines.pop(int(selected[0]))
        self._render_draft()
        self._notify("Line removed from the unsaved draft.")

    def handle_clear_draft(self):
        if not self.draft_lines:
            self._notify("The draft is already empty.")
            return
        self.draft_lines.clear()
        self._render_draft()
        self._notify("Prescription draft cleared. No saved records were changed.")

    def handle_save_prescription(self):
        patient_id = self.prescription_patient_entry.get().strip()
        branch_name = self.prescription_branch_combo.get()
        if not patient_id:
            self._error("Patient identifier required", "Enter a fictional patient ID before saving the prescription.")
            return
        if branch_name not in self.branch_ids:
            self._error("Dispensing branch required", "Select an existing dispensing branch before saving the prescription.")
            return
        if not self.draft_lines:
            self._error("Prescription is empty", "Add at least one medicine and its quantity before saving the prescription.")
            return
        try:
            prescription_id = create_prescription(self.branch_ids[branch_name],
                None, list(self.draft_lines),
                patient_id=patient_id, db_path=self.db_path)
        except ValueError as error:
            self._error("Prescription not saved", str(error))
            return
        except sqlite3.Error:
            self._error("Prescription not saved", "The prescription could not be saved. Your draft has been retained. Please try again.")
            return
        self.draft_lines.clear()
        self._render_draft()
        self.prescription_patient_entry.delete(0, tk.END)
        self.refresh_all()
        self.dispense_tree.selection_set(str(prescription_id))
        self._notify(f"Prescription #{prescription_id} saved as Pending. Open Dispense to complete it.")

    def refresh_prescriptions(self, event=None):
        try:
            self.prescriptions = list_prescriptions(db_path=self.db_path)
        except sqlite3.Error:
            self.prescriptions = []
            self._error("Prescriptions unavailable", "Prescription records could not be loaded. Refresh the list and try again.")
        names = {branch.id: branch.name for branch in self.branches}
        self._replace_rows(self.dispense_tree, [(item.id, (item.id, item.patient_id,
            names.get(item.branch_id, item.branch_id), item.status),
            ("done",) if item.status == "Dispensed" else
            ("cancelled",) if item.status == "Cancelled" else ("pending",))
            for item in self.prescriptions])
        if not self.prescriptions:
            self._set_empty(self.dispense_tree, "No prescriptions yet",
                            "Create and save one in New prescription to see it here.")
        self._update_dispense_selection()

    def _clear_detail(self, message="Select a prescription to review its lines."):
        self.detail_status.set("")
        self.detail_status_label.configure(style="Muted.TLabel")
        self.detail_meta.set(message)
        self._replace_rows(self.detail_tree, [])
        self._set_empty(self.detail_tree, "No prescription selected",
                        "Choose a row in the list to inspect the prescribed lines.")

    def _update_dispense_selection(self, event=None):
        selected = self.dispense_tree.selection()
        record = next((item for item in self.prescriptions if selected and str(item.id) == selected[0]), None)
        self.dispense_button.configure(state="normal" if record and record.status == "Pending" else "disabled")
        self.cancel_button.configure(state="normal" if record and record.status == "Pending" else "disabled")
        if record:
            self.dispense_caption.set(f"Prescription #{record.id}  /  {record.patient_id}  /  {record.status}")
            names = {branch.id: branch.name for branch in self.branches}
            self.detail_status.set(record.status.upper())
            self.detail_status_label.configure(style={
                "Pending": "StatusPending.TLabel",
                "Dispensed": "StatusDispensed.TLabel",
                "Cancelled": "StatusCancelled.TLabel",
            }.get(record.status, "Muted.TLabel"))
            base_detail = (f"#{record.id}  ·  {record.patient_id}\n"
                           f"{names.get(record.branch_id, record.branch_id)}")
            try:
                lines = list_prescription_lines(record.id, db_path=self.db_path)
                total = prescription_total(record.id, db_path=self.db_path)
            except (PharmacyError, sqlite3.Error):
                lines = []
                total = None
                self.detail_meta.set(f"{base_detail}\nPrescription lines or total cost could not be loaded.")
            else:
                line_text = ", ".join(f"{line.medicine_code} × {line.quantity}"
                                      for line in lines) or "No medicine lines"
                self.detail_meta.set(f"{base_detail}\n{line_text}   |   "
                                     f"Total cost: {total:,.2f}")
            names_by_code = {medicine.code: medicine.name for medicine in self.medicines}
            self._replace_rows(self.detail_tree, [(line.medicine_code,
                (line.medicine_code, names_by_code.get(line.medicine_code, line.medicine_code),
                 line.quantity), ()) for line in lines])
            if not lines:
                self._set_empty(self.detail_tree, "No lines found",
                                "This prescription has no saved medicine lines.")
        elif self.prescriptions:
            self.dispense_caption.set("Select a pending prescription below to dispense it.")
            self._clear_detail()
        else:
            self.dispense_caption.set("No prescriptions yet. Create and save one in New prescription.")
            self._clear_detail("Save a prescription to review its dispensing detail here.")

    def handle_dispense(self):
        selected = self.dispense_tree.selection()
        if not selected:
            self._error("Prescription selection required", "Select a pending prescription from the list before dispensing.")
            return
        prescription_id = int(selected[0])
        try:
            lines = list_prescription_lines(prescription_id, db_path=self.db_path)
            controlled = any(get_medicine(line.medicine_code, db_path=self.db_path)
                             .requires_authorized_prescriber() for line in lines)
            code = None
            if controlled:
                code = simpledialog.askstring(
                    "Campus Pharmacy | Approved prescriber",
                    "Enter the approved prescriber code to dispense this controlled medicine:",
                    parent=self.root,
                )
                if code is None:
                    return
            dispense_prescription(prescription_id, prescriber_code=code, db_path=self.db_path)
        except PrescriberAuthorizationError as error:
            self._error("Prescriber authorisation failed", str(error))
        except ValueError as error:
            self._error("Prescription not dispensed", str(error))
        except sqlite3.Error:
            self._error("Dispensing could not be completed", "Refresh the prescription list to check its current status before trying again.")
        else:
            self._notify(f"Prescription #{prescription_id} dispensed successfully. Branch stock updated.")
        self.refresh_all()

    def handle_cancel_prescription(self):
        selected = self.dispense_tree.selection()
        if not selected:
            self._error("Prescription selection required", "Select a pending prescription from the list before cancelling.")
            return
        prescription_id = int(selected[0])
        record = next((item for item in self.prescriptions if item.id == prescription_id), None)
        if record is not None and record.status != "Pending":
            self._error("Prescription not cancelled",
                        f"Only pending prescriptions can be cancelled. Prescription {prescription_id} is already {record.status.lower()}.")
            return
        confirmed = messagebox.askyesno(
            "Campus Pharmacy | Cancel prescription",
            f"Cancel prescription #{prescription_id}?\n\n"
            "The prescription will be marked as Cancelled. No stock will be deducted.",
            parent=self.root,
        )
        if not confirmed:
            return
        try:
            cancel_prescription(prescription_id, db_path=self.db_path)
        except ValueError as error:
            self._error("Prescription not cancelled", str(error))
        except sqlite3.Error:
            self._error("Cancellation could not be completed", "Refresh the prescription list to check its current status before trying again.")
        else:
            self._notify(f"Prescription #{prescription_id} cancelled. No stock was deducted.")
        self.refresh_all()


def _enable_dpi_awareness():
    """Ask Windows for crisp text without changing any layout decisions."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


def main():
    parser = argparse.ArgumentParser(description="Open the Campus Pharmacy desktop workspace.")
    parser.add_argument("--db", type=Path, default=DB_PATH, help="SQLite database path")
    args = parser.parse_args()
    _enable_dpi_awareness()
    root = tk.Tk()
    try:
        PharmacyApp(root, db_path=args.db)
    except (OSError, sqlite3.Error, PharmacyError):
        messagebox.showerror("Campus Pharmacy | Workspace unavailable",
                             "Campus Pharmacy could not open this workspace. Restart the application and try again.", parent=root)
        root.destroy()
        return
    root.mainloop()


if __name__ == "__main__":
    main()

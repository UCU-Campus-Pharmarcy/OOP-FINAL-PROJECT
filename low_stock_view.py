"""Branch-filtered low-stock report for the desktop workspace."""

import sqlite3
import tkinter as tk
from tkinter import ttk

from db import DB_PATH, PharmacyError
from low_stock import list_low_stock
from stock import list_branches
from ui_theme import COLORS, draw_capsule


class LowStockView(ttk.Frame):
    def __init__(self, parent, *, db_path=DB_PATH):
        super().__init__(parent, style="App.TFrame")
        self.db_path = db_path
        self.branch_ids = {}
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        card = ttk.Frame(self, style="Panel.TFrame", padding=20)
        card.grid(row=0, column=0, sticky="nsew")
        card.columnconfigure(0, weight=1)
        card.rowconfigure(3, weight=1)

        toolbar = ttk.Frame(card, style="Card.TFrame")
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.columnconfigure(0, weight=1)
        ttk.Label(toolbar, text="BRANCH", style="FieldLabel.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 7)
        )
        self.branch_selector = ttk.Combobox(toolbar, state="readonly", width=36)
        self.branch_selector.grid(row=1, column=0, sticky="ew")
        self.branch_selector.bind("<<ComboboxSelected>>", self._load_report)
        ttk.Button(
            toolbar,
            text="Refresh report",
            command=self.refresh,
            style="Primary.TButton",
        ).grid(row=1, column=1, padx=(18, 0), sticky="e")

        ttk.Separator(card, orient="horizontal").grid(
            row=1, column=0, sticky="ew", pady=20
        )
        report_header = ttk.Frame(card, style="Card.TFrame")
        report_header.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        report_header.columnconfigure(0, weight=1)
        ttk.Label(
            report_header, text="Reorder report", style="CardTitle.TLabel"
        ).grid(row=0, column=0, sticky="w")
        self.row_count = tk.StringVar(master=self, value="0 medicines")
        ttk.Label(
            report_header, textvariable=self.row_count, style="Muted.TLabel"
        ).grid(row=0, column=1, sticky="e", padx=(14, 0))
        chips = ttk.Frame(report_header, style="Card.TFrame")
        chips.grid(row=1, column=0, columnspan=2, sticky="w", pady=(9, 0))
        self.out_chip = ttk.Label(chips, text="0 out of stock", style="StatusCancelled.TLabel")
        self.out_chip.pack(side="left", padx=(0, 8))
        self.low_chip = ttk.Label(chips, text="0 at reorder level", style="StatusPending.TLabel")
        self.low_chip.pack(side="left")

        table = ttk.Frame(card, style="Card.TFrame")
        table.grid(row=3, column=0, sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        columns = ("code", "name", "quantity", "reorder_level")
        self.report = ttk.Treeview(
            table,
            columns=columns,
            show="headings",
            height=10,
            selectmode="browse",
            style="Data.Treeview",
        )
        for column, title, width, alignment in (
            ("code", "Medicine code", 150, "w"),
            ("name", "Medicine name", 330, "w"),
            ("quantity", "On hand", 100, "e"),
            ("reorder_level", "Reorder level", 135, "e"),
        ):
            self.report.heading(column, text=title, anchor=alignment)
            self.report.column(
                column,
                width=width,
                minwidth=90 if column != "name" else 180,
                stretch=column == "name",
                anchor=alignment,
            )
        self.report.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(table, orient="vertical", command=self.report.yview,
                                 style="Slim.Vertical.TScrollbar")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(table, orient="horizontal", command=self.report.xview,
                                   style="Slim.Horizontal.TScrollbar")
        horizontal.grid(row=1, column=0, sticky="ew")
        horizontal.grid_remove()
        self.report.configure(
            yscrollcommand=vertical.set, xscrollcommand=horizontal.set
        )

        def _sync_scroll():
            if not self.report.winfo_exists():
                return
            first, last = self.report.xview()
            if last - first < 0.999:
                horizontal.grid()
            else:
                horizontal.grid_remove()

        def _schedule_sync(_event=None):
            table.after_idle(_sync_scroll)

        table.bind("<Configure>", _schedule_sync)
        self.report.tag_configure("even", background=COLORS["white"])
        self.report.tag_configure("odd", background=COLORS["zebra"])
        self.report.tag_configure(
            "warning",
            background=COLORS["warning_light"],
            foreground=COLORS["warning"],
        )
        self.report.tag_configure(
            "out_of_stock",
            background=COLORS["red_light"],
            foreground=COLORS["red"],
        )

        self.empty_frame = ttk.Frame(table, style="Card.TFrame", padding=24)
        icon = tk.Canvas(self.empty_frame, width=46, height=46, background=COLORS["card"],
                         highlightthickness=0)
        draw_capsule(icon)
        icon.pack(pady=(0, 10))
        self.empty_title = ttk.Label(
            self.empty_frame, text="Choose a branch", style="CardTitle.TLabel"
        )
        self.empty_title.pack(pady=(0, 8))
        self.empty_message = ttk.Label(
            self.empty_frame,
            text="Select a branch to view medicines requiring replenishment.",
            style="Muted.TLabel",
            justify="center",
            wraplength=460,
        )
        self.empty_message.pack()
        self.empty_frame.place(relx=0.5, rely=0.5, anchor="center")

        self.status = tk.StringVar(master=self, value="Select a branch to load its report.")
        self.status_label = ttk.Label(
            self, textvariable=self.status, style="Caption.TLabel", wraplength=800
        )
        self.status_label.grid(row=1, column=0, sticky="w", pady=(12, 0))
        self.bind("<Configure>", self._resize_text)

    def _resize_text(self, event):
        self.status_label.configure(wraplength=max(260, event.width - 4))
        self.empty_message.configure(wraplength=max(220, event.width - 140))

    def _show_empty(self, title, message):
        self.empty_title.configure(text=title)
        self.empty_message.configure(text=message)
        self.empty_frame.place(relx=0.5, rely=0.5, anchor="center")
        self.empty_frame.lift()

    def refresh(self):
        """Reload branch choices and preserve a valid selection."""
        selected = self.branch_selector.get()
        try:
            branches = list_branches(db_path=self.db_path)
        except sqlite3.Error:
            self.branch_ids.clear()
            self.branch_selector.configure(values=())
            self.branch_selector.set("")
            self._clear_report()
            self._show_empty("Branches unavailable", "Branches could not be loaded. Refresh the report to try again.")
            self.status.set("The branch list is temporarily unavailable. Refresh the report to try again.")
            return

        self.branch_ids = {f"{item.name} (#{item.id})": item.id for item in branches}
        self.branch_selector.configure(values=tuple(self.branch_ids))
        self.branch_selector.set(
            selected if selected in self.branch_ids else next(iter(self.branch_ids), "")
        )
        self._load_report()

    def _clear_report(self):
        for item in self.report.get_children():
            self.report.delete(item)
        self.row_count.set("0 medicines")
        self.out_chip.configure(text="0 out of stock")
        self.low_chip.configure(text="0 at reorder level")

    def _load_report(self, _event=None):
        self._clear_report()
        branch_id = self.branch_ids.get(self.branch_selector.get())
        if branch_id is None:
            if self.branch_ids:
                title = "Choose a branch"
                message = "Select a branch to view its low-stock report."
            else:
                title = "No branches yet"
                message = "Create a branch, then receive stock to populate the report."
            self._show_empty(title, message)
            self.status.set(message)
            return

        try:
            items = list_low_stock(branch_id, db_path=self.db_path)
        except PharmacyError as error:
            self._show_empty("Report could not be loaded", str(error))
            self.status.set(str(error))
            return
        except sqlite3.Error:
            self._show_empty("Low-stock report unavailable", "The report could not be loaded. Refresh the report to try again.")
            self.status.set("The low-stock report is temporarily unavailable. Refresh the report to try again.")
            return

        for item in items:
            tag = "out_of_stock" if item.quantity == 0 else "warning"
            self.report.insert(
                "",
                "end",
                values=(item.medicine_code, item.name, item.quantity, item.reorder_level),
                tags=(tag,),
            )
        count = len(items)
        out_count = sum(item.quantity == 0 for item in items)
        low_count = count - out_count
        noun = "medicine" if count == 1 else "medicines"
        self.row_count.set(f"{count} {noun}")
        self.out_chip.configure(text=f"{out_count} out of stock")
        self.low_chip.configure(text=f"{low_count} at reorder level")
        self.status.set(f"Showing {count} {noun} at or below the reorder level.")
        if items:
            self.empty_frame.place_forget()
        else:
            self._show_empty(
                "No low-stock medicines",
                "This branch has no tracked medicines at or below the reorder level.",
            )

"""Single source of truth for the Campus Pharmacy visual design system.

Everything visual lives here so the GUI screens only compose widgets.  Colours,
fonts and ttk styles are defined once and reused by gui.py and low_stock_view.py.
"""

import sys
from tkinter import ttk


# Segoe UI ships with Windows; Helvetica is the safe cross-platform fallback.
FONT_FAMILY = "Segoe UI" if sys.platform.startswith("win") else "Helvetica"

# One 8px rhythm is used for padding and gaps throughout the workspace.
SPACING = 8

COLORS = {
    "bg": "#F3F6F8",
    "card": "#FFFFFF",
    "white": "#FFFFFF",
    "ink": "#12303D",
    "muted": "#6B7F8A",
    "border": "#DCE4E8",
    "navy": "#0F2A38",
    "nav_hover": "#173B4B",
    "nav_active": "#1B4A57",
    "sidebar_text": "#CBD8DE",
    "sidebar_muted": "#9CB0BA",
    "teal": "#0E7C7B",
    "teal_light": "#E4F2F1",
    "header": "#EEF3F5",
    "zebra": "#F6F9FA",
    "success": "#1E8A63",
    "success_light": "#E4F4EC",
    "warning": "#B7791F",
    "warning_light": "#FBF1DF",
    "red": "#B23A48",
    "red_light": "#FBEAEC",
    "danger": "#B23A48",
    "danger_light": "#FBEAEC",
    "thumb": "#C5D3DA",
}


def apply_theme(root):
    """Configure ttk once; every screen consumes these named styles."""
    root.option_add("*TCombobox*Listbox.font", f"{{{FONT_FAMILY}}} 10")
    root.option_add("*TCombobox*Listbox.background", COLORS["white"])
    root.option_add("*TCombobox*Listbox.selectBackground", COLORS["teal"])
    root.option_add("*TCombobox*Listbox.selectForeground", COLORS["white"])
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=(FONT_FAMILY, 10), foreground=COLORS["ink"])

    for name, colour in (("App", "bg"), ("Card", "card")):
        style.configure(f"{name}.TFrame", background=COLORS[colour])
    style.configure("Panel.TFrame", background=COLORS["card"], borderwidth=1,
                    relief="solid", bordercolor=COLORS["border"],
                    lightcolor=COLORS["border"], darkcolor=COLORS["border"])

    for name, size, weight, foreground, background in (
        ("Title", 24, "normal", "ink", "bg"),
        ("Subtitle", 10, "normal", "muted", "bg"),
        ("CardTitle", 13, "bold", "ink", "card"),
        ("Body", 10, "normal", "ink", "card"),
        ("FieldLabel", 9, "bold", "muted", "card"),
        ("Muted", 9, "normal", "muted", "card"),
        ("Caption", 9, "normal", "muted", "bg"),
        ("Stat", 27, "bold", "ink", "card"),
        ("StatLabel", 9, "bold", "muted", "card"),
        ("Success", 10, "normal", "success", "card"),
        ("Error", 10, "normal", "danger", "card"),
        ("Warning", 10, "normal", "warning", "card"),
        ("Danger", 10, "bold", "danger", "card"),
    ):
        style.configure(f"{name}.TLabel", font=(FONT_FAMILY, size, weight),
                        foreground=COLORS[foreground], background=COLORS[background])
    style.configure("Title.TLabel", font=(FONT_FAMILY, 24, "normal"))
    style.configure("CardTitle.TLabel", font=(FONT_FAMILY, 13, "bold"))
    style.configure("Stat.TLabel", font=(FONT_FAMILY, 27, "bold"))
    style.configure("StatAlert.TLabel", font=(FONT_FAMILY, 27, "bold"),
                    foreground=COLORS["warning"], background=COLORS["card"])
    style.configure("FieldLabel.TLabel", font=(FONT_FAMILY, 9, "bold"))
    style.configure("Chip.TLabel", font=(FONT_FAMILY, 9, "bold"),
                    foreground=COLORS["warning"], background=COLORS["warning_light"],
                    padding=(8, 3))
    for name, foreground, background in (
        ("StatusPending", "warning", "warning_light"),
        ("StatusDispensed", "success", "success_light"),
        ("StatusCancelled", "danger", "danger_light"),
    ):
        style.configure(f"{name}.TLabel", font=(FONT_FAMILY, 9, "bold"),
                        foreground=COLORS[foreground], background=COLORS[background],
                        padding=(8, 3))

    style.configure("TEntry", padding=(9, 7), fieldbackground=COLORS["white"],
                    bordercolor=COLORS["border"], lightcolor=COLORS["border"],
                    darkcolor=COLORS["border"], insertcolor=COLORS["ink"])
    style.map("TEntry", bordercolor=[("focus", COLORS["teal"])])
    style.configure("TCombobox", padding=(9, 6), arrowsize=14,
                    bordercolor=COLORS["border"], arrowcolor=COLORS["muted"])
    style.map("TCombobox", fieldbackground=[("readonly", COLORS["white"])],
              selectbackground=[("readonly", COLORS["white"])],
              selectforeground=[("readonly", COLORS["ink"])],
              bordercolor=[("focus", COLORS["teal"])])

    for name, bg, fg in (("Primary", "teal", "white"), ("Secondary", "white", "ink")):
        style.configure(f"{name}.TButton", font=(FONT_FAMILY, 10, "bold"),
                        padding=(16, 9), background=COLORS[bg], foreground=COLORS[fg],
                        borderwidth=1, bordercolor=COLORS[bg] if name == "Primary" else COLORS["border"],
                        focusthickness=2, focuscolor=COLORS["teal"])
        style.map(f"{name}.TButton",
                  background=[("disabled", "#E5EBEE"),
                              ("pressed", "#0A6968" if name == "Primary" else "#DFE9ED"),
                              ("active", "#0B6E6D" if name == "Primary" else "#EDF3F5")],
                  foreground=[("disabled", "#667C88")])

    style.configure("Card.TRadiobutton", background=COLORS["card"], foreground=COLORS["ink"],
                    font=(FONT_FAMILY, 10), padding=(0, 6), indicatorcolor=COLORS["white"],
                    focuscolor=COLORS["teal"])
    style.map("Card.TRadiobutton",
              background=[("active", COLORS["card"])],
              indicatorcolor=[("selected", COLORS["teal"]), ("active", COLORS["teal_light"])],
              foreground=[("active", COLORS["ink"])])

    style.configure("Data.Treeview", background=COLORS["white"],
                    fieldbackground=COLORS["white"], foreground=COLORS["ink"],
                    rowheight=34, borderwidth=0, font=(FONT_FAMILY, 10))
    style.configure("Data.Treeview.Heading", background=COLORS["header"],
                    foreground=COLORS["muted"], font=(FONT_FAMILY, 9, "bold"),
                    padding=(12, 9), relief="flat", borderwidth=0)
    style.map("Data.Treeview", background=[("selected", COLORS["teal"])],
              foreground=[("selected", COLORS["white"])])
    style.map("Data.Treeview.Heading", background=[("active", COLORS["teal_light"])])

    # Arrow-less slim scrollbars keep tables calm on every Windows scaling level.
    style.layout("Slim.Vertical.TScrollbar", [
        ("Vertical.Scrollbar.trough", {
            "children": [("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})],
            "sticky": "ns",
        }),
    ])
    style.layout("Slim.Horizontal.TScrollbar", [
        ("Horizontal.Scrollbar.trough", {
            "children": [("Horizontal.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})],
            "sticky": "ew",
        }),
    ])
    for orient in ("Vertical", "Horizontal"):
        style.configure(f"Slim.{orient}.TScrollbar", background=COLORS["thumb"],
                        troughcolor=COLORS["bg"], borderwidth=0, gripcount=0)

    style.configure("TSeparator", background=COLORS["border"])
    return style


def draw_capsule(canvas, *, x=8, y=14, width=30, height=17):
    """Draw the simple two-tone capsule used by empty states."""
    radius = height / 2
    right = x + width
    bottom = y + height
    canvas.create_rectangle(x + radius, y, right - radius, bottom,
                            fill=COLORS["card"], outline="")
    canvas.create_oval(x, y, x + height, bottom, fill=COLORS["teal_light"],
                       outline=COLORS["border"], width=2)
    canvas.create_oval(right - height, y, right, bottom, fill=COLORS["card"],
                       outline=COLORS["border"], width=2)
    canvas.create_rectangle(x + radius, y, x + width / 2, bottom,
                            fill=COLORS["teal_light"], outline="")
    canvas.create_line(x + width / 2, y + 2, x + width / 2, bottom - 2,
                       fill=COLORS["border"], width=2)

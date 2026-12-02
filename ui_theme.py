"""Shared colours and native ttk styles for the desktop workspace."""

from tkinter import ttk

COLORS = {
    "bg": "#F3F6F8", "card": "#FFFFFF", "white": "#FFFFFF",
    "ink": "#183341", "muted": "#647987", "border": "#DCE5EB",
    "navy": "#102D3B", "teal": "#087F80", "teal_light": "#E6F4F1",
    "red": "#A53C43", "red_light": "#FCEDEF",
}


def configure_styles(root):
    """Use standard-library ttk with consistent focus and selection colours."""
    root.option_add("*TCombobox*Listbox.font", "{Segoe UI} 10")
    root.option_add("*TCombobox*Listbox.background", COLORS["white"])
    root.option_add("*TCombobox*Listbox.selectBackground", COLORS["teal"])
    root.option_add("*TCombobox*Listbox.selectForeground", COLORS["white"])
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=("Segoe UI", 10), foreground=COLORS["ink"])
    for name, colour in (("App", "bg"), ("Card", "card")):
        style.configure(f"{name}.TFrame", background=COLORS[colour])
    for name, size, weight, foreground, background in (
        ("Title", 24, "bold", "ink", "bg"),
        ("Subtitle", 10, "normal", "muted", "bg"),
        ("CardTitle", 14, "bold", "ink", "card"),
        ("Body", 10, "normal", "ink", "card"),
        ("Muted", 9, "normal", "muted", "card"),
        ("Caption", 9, "normal", "muted", "bg"),
        ("Stat", 23, "bold", "ink", "card"),
        ("StatLabel", 9, "normal", "muted", "card"),
        ("Success", 10, "normal", "teal", "card"),
        ("Error", 10, "normal", "red", "card"),
    ):
        style.configure(f"{name}.TLabel", font=("Segoe UI", size, weight),
                        foreground=COLORS[foreground], background=COLORS[background])
    style.configure("TEntry", padding=(9, 6), fieldbackground=COLORS["white"],
                    bordercolor=COLORS["border"], lightcolor=COLORS["border"],
                    darkcolor=COLORS["border"], insertcolor=COLORS["ink"])
    style.map("TEntry", bordercolor=[("focus", COLORS["teal"])])
    style.configure("TCombobox", padding=(9, 5), arrowsize=14,
                    bordercolor=COLORS["border"], arrowcolor=COLORS["muted"])
    style.map("TCombobox", fieldbackground=[("readonly", COLORS["white"])],
              selectbackground=[("readonly", COLORS["white"])],
              selectforeground=[("readonly", COLORS["ink"])],
              bordercolor=[("focus", COLORS["teal"])])
    for name, bg, fg in (("Primary", "teal", "white"), ("Secondary", "white", "ink")):
        style.configure(f"{name}.TButton", font=("Segoe UI", 10, "bold"),
                        padding=(14, 8), background=COLORS[bg], foreground=COLORS[fg],
                        borderwidth=1, bordercolor=COLORS[bg] if name == "Primary" else COLORS["border"],
                        focusthickness=2, focuscolor=COLORS["ink"])
        style.map(f"{name}.TButton",
                  background=[("disabled", "#E5EBEE"), ("pressed", "#086869" if name == "Primary" else "#DFE9ED"),
                              ("active", "#0A6F70" if name == "Primary" else "#EDF3F5")],
                  foreground=[("disabled", "#667C88")])
    style.configure("TRadiobutton", background=COLORS["card"], padding=(0, 5),
                    indicatorcolor=COLORS["white"])
    style.map("TRadiobutton", background=[("active", COLORS["card"])],
              indicatorcolor=[("selected", COLORS["teal"])])
    style.configure("Data.Treeview", background=COLORS["white"],
                    fieldbackground=COLORS["white"], foreground=COLORS["ink"],
                    rowheight=37, borderwidth=0, font=("Segoe UI", 10))
    style.configure("Data.Treeview.Heading", background="#EEF3F6", foreground=COLORS["muted"],
                    font=("Segoe UI", 9, "bold"), padding=(10, 10), relief="flat")
    style.map("Data.Treeview", background=[("selected", COLORS["teal"])],
              foreground=[("selected", COLORS["white"])])
    style.map("Data.Treeview.Heading", background=[("active", "#E4EDF1")])
    style.configure("Vertical.TScrollbar", background="#C5D3DA", troughcolor=COLORS["bg"],
                    borderwidth=0, arrowsize=12)
    return style

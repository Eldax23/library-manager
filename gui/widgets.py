"""Reusable Tkinter widgets."""
import tkinter as tk
from tkinter import font, ttk

MONO_FONT = ("DejaVu Sans Mono", 10)


def treeview_font(widget, style=None):
    """Return the Tk Font used by ttk.Treeview rows."""
    style = style or ttk.Style(widget)
    font_spec = style.lookup("Treeview", "font") or "TkDefaultFont"
    if isinstance(font_spec, str) and font_spec in font.names():
        return font.nametofont(font_spec)
    return font.Font(widget, font=font_spec)


def ui_scale(widget, style=None):
    """Scale factor relative to a 96-DPI display with an 18 px line height."""
    line_height = treeview_font(widget, style).metrics("linespace")
    dpi_scale = float(widget.tk.call("tk", "scaling")) / (96 / 72)
    return max(1.0, line_height / 18, dpi_scale)


def pretty(field_name):
    return field_name.replace("_", " ").capitalize()


def make_tree(parent, columns, widths, height=12):
    """Treeview + vertical scrollbar inside a frame. columns = [(key, heading), ...]."""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=[key for key, _ in columns], show="headings",
                        height=height, selectmode="browse")
    scale = ui_scale(tree)
    for (key, heading), width in zip(columns, widths):
        tree.heading(key, text=heading)
        tree.column(key, width=round(width * scale), anchor="w", stretch=True)
    scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scrollbar.set)
    tree.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")
    return frame, tree


def make_text(parent, height=12, width=80):
    """Read-only-ish monospaced text area with scrollbar."""
    frame = ttk.Frame(parent)
    text = tk.Text(frame, height=height, width=width, wrap="none", font=MONO_FONT,
                   relief="flat", background="#fbfbfd", padx=8, pady=6)
    y_scroll = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
    x_scroll = ttk.Scrollbar(frame, orient="horizontal", command=text.xview)
    text.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
    text.grid(row=0, column=0, sticky="nsew")
    y_scroll.grid(row=0, column=1, sticky="ns")
    x_scroll.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    return frame, text


def set_text(text_widget, content):
    text_widget.configure(state="normal")
    text_widget.delete("1.0", "end")
    text_widget.insert("1.0", content)
    text_widget.configure(state="disabled")


class _ModalDialog(tk.Toplevel):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.title(title)
        self.transient(parent.winfo_toplevel())
        self.resizable(False, False)
        self.result = None
        self.body = ttk.Frame(self, padding=14)
        self.body.pack(fill="both", expand=True)
        self.bind("<Escape>", lambda event: self.destroy())

    def add_buttons(self, row):
        buttons = ttk.Frame(self.body)
        buttons.grid(row=row, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(buttons, text="OK", command=self.on_ok).pack(side="right", padx=6)
        self.bind("<Return>", lambda event: self.on_ok())

    def show(self):
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass
        self.wait_window(self)
        return self.result

    def on_ok(self):
        raise NotImplementedError


class FormDialog(_ModalDialog):
    """Simple form: one row per field. choices={field: [values]} turns a row into a dropdown."""
    def __init__(self, parent, title, fields, choices=None):
        super().__init__(parent, title)
        choices = choices or {}
        self.vars = {}
        for row, field in enumerate(fields):
            ttk.Label(self.body, text=pretty(field)).grid(row=row, column=0, sticky="w", padx=(0, 10), pady=3)
            var = tk.StringVar()
            if field in choices:
                widget = ttk.Combobox(self.body, textvariable=var, values=choices[field],
                                      state="readonly", width=34)
                if choices[field]:
                    var.set(choices[field][0])
            else:
                widget = ttk.Entry(self.body, textvariable=var, width=36)
            widget.grid(row=row, column=1, sticky="ew", pady=3)
            if row == 0:
                widget.focus_set()
            self.vars[field] = var
        self.add_buttons(len(fields))

    def on_ok(self):
        self.result = {field: var.get().strip() for field, var in self.vars.items()}
        self.destroy()


class TypedFormDialog(_ModalDialog):
    """Pick a class from a registry; the form fields come from that class's FIELDS (introspection)."""
    def __init__(self, parent, title, registry):
        super().__init__(parent, title)
        self.registry = registry
        self.type_var = tk.StringVar(value=next(iter(registry)))
        ttk.Label(self.body, text="Type").grid(row=0, column=0, sticky="w", padx=(0, 10), pady=3)
        combo = ttk.Combobox(self.body, textvariable=self.type_var, values=list(registry),
                             state="readonly", width=34)
        combo.grid(row=0, column=1, sticky="ew", pady=3)
        combo.bind("<<ComboboxSelected>>", lambda event: self.build_fields())
        self.fields_frame = ttk.Frame(self.body)
        self.fields_frame.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.info = ttk.Label(self.body, foreground="#555")
        self.info.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.vars = {}
        self.build_fields()
        self.add_buttons(3)

    def build_fields(self):
        for child in self.fields_frame.winfo_children():
            child.destroy()
        cls = self.registry[self.type_var.get()]
        self.vars = {}
        for row, field in enumerate(cls.FIELDS):
            ttk.Label(self.fields_frame, text=pretty(field), width=14).grid(row=row, column=0, sticky="w", pady=3)
            var = tk.StringVar()
            ttk.Entry(self.fields_frame, textvariable=var, width=36).grid(row=row, column=1, sticky="ew", pady=3)
            self.vars[field] = var
        self.info.configure(text=f"Based on: {', '.join(base.__name__ for base in cls.__bases__)}")

    def on_ok(self):
        cls = self.registry[self.type_var.get()]
        values = {field: var.get().strip() for field, var in self.vars.items()}
        # Every field is passed, even empty ones: the classes validate them and raise clear errors.
        self.result = (cls, values)
        self.destroy()

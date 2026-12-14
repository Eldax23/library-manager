"""Screens that show the course concepts live: Class Explorer, Bytecode Lab, Memory Lab, Activity Log."""
import inspect
import tkinter as tk
from tkinter import messagebox, ttk

from core import bytecode_tools, memory_tools, metaprog
from core.decorators import ACTION_LOG, CALL_STATS, ITEM_REGISTRY, MEMBER_REGISTRY
from gui.widgets import MONO_FONT, make_text, make_tree, set_text
from models import items, members


def all_classes():
    extra = [items.LibraryItem, items.ItemFeature, items.Borrowable, items.Reservable,
             items.Rateable, members.Person]
    result = {cls.__name__: cls for cls in extra}
    result.update(ITEM_REGISTRY)
    result.update(MEMBER_REGISTRY)
    return result


def class_report(cls):
    """Everything here comes from runtime introspection."""
    own, inherited = [], []
    for name in sorted(dir(cls)):
        if name.startswith("__") and name != "__init__":
            continue
        attribute = getattr(cls, name)
        if not (callable(attribute) or isinstance(attribute, property)):
            continue
        owner = next((c for c in cls.__mro__ if name in c.__dict__), None)
        if owner is cls:
            own.append(name)
        elif owner is not None and owner is not object:
            inherited.append(f"{name}  (from {owner.__name__})")
    class_attributes = {k: v for k, v in vars(cls).items()
                        if not k.startswith("__") and not callable(v) and not isinstance(v, property)}
    try:
        signature = str(inspect.signature(cls))
    except (TypeError, ValueError):
        signature = "(...)"
    return "\n".join([
        f"class {cls.__name__}({', '.join(b.__name__ for b in cls.__bases__)})",
        f"    {inspect.getdoc(cls) or ''}".rstrip(),
        "",
        "MRO (C3 linearization, cls.__mro__):",
        "    " + " -> ".join(c.__name__ for c in cls.__mro__),
        "",
        f"Constructor signature: {cls.__name__}{signature}",
        f"Class attributes defined here: {class_attributes}",
        "",
        "Methods defined in this class:",
        *(f"    {name}" for name in own),
        "",
        "Inherited methods (owner found by searching the MRO):",
        *(f"    {line}" for line in inherited),
        "",
        f"Direct subclasses: {[c.__name__ for c in cls.__subclasses__()]}",
    ])


# =========================================================================== Class explorer
class ClassExplorerTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app
        left = ttk.Frame(self)
        left.pack(side="left", fill="y")
        ttk.Label(left, text="Classes").pack(anchor="w")
        self.listbox = tk.Listbox(left, width=24, height=20, exportselection=False, font=MONO_FONT)
        self.listbox.pack(fill="y", expand=True)
        self.listbox.bind("<<ListboxSelect>>", lambda event: self.show_class())

        right = ttk.Frame(self)
        right.pack(side="left", fill="both", expand=True, padx=(10, 0))
        report_frame, self.report = make_text(right, height=18)
        report_frame.pack(fill="both", expand=True)

        meta = ttk.LabelFrame(right, text="Metaprogramming (Lab 7)", padding=10)
        meta.pack(fill="x", pady=(8, 0))
        ttk.Label(meta, text="New item type name").grid(row=0, column=0, sticky="w")
        self.name_var = tk.StringVar(value="Comic")
        ttk.Entry(meta, textvariable=self.name_var, width=16).grid(row=0, column=1, padx=4)
        ttk.Label(meta, text="based on").grid(row=0, column=2)
        self.base_var = tk.StringVar(value="Book")
        self.base_combo = ttk.Combobox(meta, textvariable=self.base_var, state="readonly", width=14)
        self.base_combo.grid(row=0, column=3, padx=4)
        ttk.Label(meta, text="loan days").grid(row=0, column=4)
        self.days_var = tk.IntVar(value=10)
        ttk.Spinbox(meta, from_=1, to=90, textvariable=self.days_var, width=5).grid(row=0, column=5, padx=4)
        ttk.Button(meta, text="Create class with type()", command=self.create_type).grid(row=0, column=6, padx=4)

        self.holiday_var = tk.BooleanVar(value=metaprog.holiday_mode_enabled())
        ttk.Checkbutton(meta, text="Holiday mode: monkey patch loan_days() on every item class (x2)",
                        variable=self.holiday_var, command=self.toggle_holiday).grid(
            row=1, column=0, columnspan=7, sticky="w", pady=(8, 0))

    def refresh(self):
        selected = self.listbox.curselection()
        names = list(all_classes())
        self.listbox.delete(0, "end")
        for name in names:
            self.listbox.insert("end", name)
        if selected and selected[0] < len(names):
            self.listbox.selection_set(selected[0])
        self.base_combo.configure(values=list(ITEM_REGISTRY))

    def show_class(self):
        selection = self.listbox.curselection()
        if selection:
            cls = all_classes()[self.listbox.get(selection[0])]
            set_text(self.report, class_report(cls))

    def create_type(self):
        new_cls = metaprog.create_item_type(self.name_var.get(), self.base_var.get(), self.days_var.get())
        self.app.refresh_all()
        set_text(self.report, class_report(new_cls))
        messagebox.showinfo("Class created",
                            f"{new_cls.__name__} was created at runtime with type().\n"
                            f"You can now choose it in Catalog -> Add item.")

    def toggle_holiday(self):
        if self.holiday_var.get():
            metaprog.enable_holiday_mode()
        else:
            metaprog.disable_holiday_mode()
        self.app.refresh_all()


# =========================================================================== Bytecode lab
class BytecodeTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.functions = bytecode_tools.project_functions()

        top = ttk.LabelFrame(self, text="1) A function from this project", padding=8)
        top.pack(fill="x")
        self.function_var = tk.StringVar(value=next(iter(self.functions)))
        ttk.Combobox(top, textvariable=self.function_var, values=list(self.functions),
                     state="readonly", width=45).pack(side="left")
        ttk.Button(top, text="Disassemble", command=self.show_project_function).pack(side="left", padx=6)

        middle = ttk.LabelFrame(self, text="2) Or type ANY function (like the professor will give you)", padding=8)
        middle.pack(fill="x", pady=8)
        self.source = tk.Text(middle, height=7, font=MONO_FONT, undo=True)
        self.source.pack(side="left", fill="x", expand=True)
        self.source.insert("1.0", bytecode_tools.EXAMPLE_SOURCE)
        ttk.Button(middle, text="Compile &\nDisassemble", command=self.show_source).pack(side="left", padx=6)

        output_frame, self.output = make_text(self, height=20)
        output_frame.pack(fill="both", expand=True)
        self.show_project_function()

    def refresh(self):
        pass

    def show_project_function(self):
        name = self.function_var.get()
        set_text(self.output, bytecode_tools.full_report(self.functions[name], name))

    def show_source(self):
        source = self.source.get("1.0", "end")
        try:
            code_objects = bytecode_tools.compile_source(source)
        except SyntaxError as error:
            set_text(self.output, f"SyntaxError on line {error.lineno}: {error.msg}")
            return
        set_text(self.output, "\n\n".join(bytecode_tools.full_report(code, name)
                                          for name, code in code_objects.items()))


# =========================================================================== Memory lab
class MemoryTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.library = app.library
        buttons = ttk.Frame(self)
        buttons.pack(fill="x")
        for name, function in memory_tools.REPORTS.items():
            ttk.Button(buttons, text=name,
                       command=lambda f=function, n=name: self.run(n, f)).pack(side="left", padx=(0, 6))
        output_frame, self.output = make_text(self, height=26)
        output_frame.pack(fill="both", expand=True, pady=(8, 0))
        set_text(self.output, "Each button runs a Lab 4 experiment on the real objects of the library.")

    def refresh(self):
        pass

    def run(self, name, function):
        set_text(self.output, f"=== {name} ===\n\n{function(self.library)}")


# =========================================================================== Activity log
class ActivityTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        ttk.Label(self, text="Written by the @log_action(...) decorator:").pack(anchor="w")
        log_frame, self.log = make_text(self, height=14)
        log_frame.pack(fill="both", expand=True)
        ttk.Label(self, text="Measured by the @time_it decorator:").pack(anchor="w", pady=(8, 0))
        columns = [("name", "Function"), ("calls", "Calls"), ("total", "Total ms"), ("avg", "Average ms")]
        frame, self.stats = make_tree(self, columns, [300, 80, 110, 110], height=6)
        frame.pack(fill="x")

    def refresh(self):
        set_text(self.log, "\n".join(reversed(ACTION_LOG)))
        self.log.see("1.0")
        self.stats.delete(*self.stats.get_children())
        for name, (calls, total) in sorted(CALL_STATS.items()):
            self.stats.insert("", "end", values=(name, calls, f"{total * 1000:.3f}",
                                                 f"{total * 1000 / calls:.3f}"))

"""Developer tools screens: Bytecode Inspector and Activity Log."""
import tkinter as tk
from tkinter import ttk

from core import bytecode_tools
from core.decorators import ACTION_LOG, CALL_STATS
from gui.widgets import MONO_FONT, make_text, make_tree, set_text


# =========================================================================== Bytecode inspector
class BytecodeTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.functions = bytecode_tools.project_functions()

        top = ttk.LabelFrame(self, text="Application function", padding=8)
        top.pack(fill="x")
        self.function_var = tk.StringVar(value=next(iter(self.functions)))
        ttk.Combobox(top, textvariable=self.function_var, values=list(self.functions),
                     state="readonly", width=45).pack(side="left")
        ttk.Button(top, text="Disassemble", command=self.show_project_function).pack(side="left", padx=6)

        middle = ttk.LabelFrame(self, text="Custom code", padding=8)
        middle.pack(fill="x", pady=8)
        self.source = tk.Text(middle, height=7, font=MONO_FONT, undo=True)
        self.source.pack(side="left", fill="x", expand=True)
        self.source.insert("1.0", bytecode_tools.EXAMPLE_SOURCE)
        ttk.Button(middle, text="Disassemble", command=self.show_source).pack(side="left", padx=6)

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


# =========================================================================== Activity log
class ActivityTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        ttk.Label(self, text="Recent activity").pack(anchor="w")
        log_frame, self.log = make_text(self, height=14)
        log_frame.pack(fill="both", expand=True)
        ttk.Label(self, text="Operation timings").pack(anchor="w", pady=(8, 0))
        columns = [("name", "Operation"), ("calls", "Calls"), ("total", "Total ms"), ("avg", "Average ms")]
        frame, self.stats = make_tree(self, columns, [300, 80, 110, 110], height=6)
        frame.pack(fill="x")

    def refresh(self):
        set_text(self.log, "\n".join(reversed(ACTION_LOG)))
        self.log.see("1.0")
        self.stats.delete(*self.stats.get_children())
        for name, (calls, total) in sorted(CALL_STATS.items()):
            self.stats.insert("", "end", values=(name, calls, f"{total * 1000:.3f}",
                                                 f"{total * 1000 / calls:.3f}"))

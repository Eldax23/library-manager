"""Main window."""
import tkinter as tk
from tkinter import messagebox, ttk

from core.library import LibraryError
from core.storage import save_library
from gui.tools_tabs import ActivityTab, BytecodeTab
from gui.library_tabs import CatalogTab, LoansTab, MembersTab
from gui.widgets import treeview_font, ui_scale


class LibraryApp(tk.Tk):
    def __init__(self, library, data_path):
        super().__init__()
        self.library = library
        self.data_path = data_path
        self.title("Library Manager")

        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        line_height = treeview_font(self, style).metrics("linespace")
        row_height = max(24, line_height + max(6, line_height // 3))
        scale = ui_scale(self, style)
        style.configure("Treeview", rowheight=row_height)
        style.configure("Status.TLabel", background="#e9eef5",
                        padding=(round(10 * scale), round(4 * scale)))

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        self.tabs = []
        for title, tab_class in (("Catalog", CatalogTab), ("Members", MembersTab), ("Loans", LoansTab),
                                 ("Bytecode Inspector", BytecodeTab), ("Activity Log", ActivityTab)):
            tab = tab_class(notebook, self)
            notebook.add(tab, text=f"  {title}  ")
            self.tabs.append(tab)

        self.status = ttk.Label(self, style="Status.TLabel", anchor="w")
        self.status.pack(fill="x", side="bottom")

        library.subscribe(lambda event: self.refresh_all())   # callback from the Library
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.refresh_all()

        self.update_idletasks()
        max_w = max(320, self.winfo_screenwidth() - 40)
        max_h = max(240, self.winfo_screenheight() - 80)
        width = min(max(round(1180 * scale), self.winfo_reqwidth()), max_w)
        height = min(max(round(760 * scale), self.winfo_reqheight()), max_h)
        self.geometry(f"{width}x{height}")
        self.minsize(min(round(980 * scale), max_w), min(round(640 * scale), max_h))

    def refresh_all(self):
        for tab in self.tabs:
            tab.refresh()
        stats = self.library.stats()
        self.status.configure(text=(
            f"{stats['items']} items  |  {stats['borrowed']} borrowed  |  {stats['members']} members  |  "
            f"average rating {stats['average_rating']}  |  fees collected {stats['total_fees']:.2f} EGP"))

    def report_callback_exception(self, exc_type, exc_value, exc_traceback):
        """Tkinter calls this for ANY error inside a button callback -> show it nicely."""
        if isinstance(exc_value, (LibraryError, ValueError, PermissionError, TypeError, KeyError)):
            messagebox.showerror(type(exc_value).__name__, str(exc_value), parent=self)
        else:
            super().report_callback_exception(exc_type, exc_value, exc_traceback)
            messagebox.showerror("Unexpected error", f"{exc_type.__name__}: {exc_value}", parent=self)
        self.refresh_all()

    def on_close(self):
        try:
            save_library(self.library, self.data_path)
        except OSError as error:
            if not messagebox.askyesno("Save failed", f"Could not save: {error}\nQuit anyway?"):
                return
        self.destroy()

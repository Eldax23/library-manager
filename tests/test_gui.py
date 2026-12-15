"""Part 7: the Tkinter screens, driven without clicking (skipped when there is no display)."""
import os
import sys
import tempfile
import tkinter as tk
from tkinter import font, ttk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import metaprog  # noqa: E402
from core.decorators import ITEM_REGISTRY, MEMBER_REGISTRY  # noqa: E402
from core.storage import load_library, seed_library  # noqa: E402
from gui import app as app_module, library_tabs, widgets  # noqa: E402
from gui.app import LibraryApp  # noqa: E402

try:
    tk.Tk().destroy()
    HAS_DISPLAY = True
except tk.TclError:
    HAS_DISPLAY = False


@unittest.skipUnless(HAS_DISPLAY, "no display available")
class GuiTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.folder.name, "data.json")
        self.messages = []
        box = mock.MagicMock()
        box.showinfo.side_effect = lambda title, text, **kw: self.messages.append(("info", text))
        box.showerror.side_effect = lambda title, text, **kw: self.messages.append(("error", text))
        box.askyesno.return_value = True
        patches = [mock.patch.object(library_tabs, "messagebox", box), mock.patch.object(app_module, "messagebox", box)]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.app = LibraryApp(seed_library(), self.path)
        self.app.withdraw()
        self.catalog, self.members, self.loans, self.bytecode, self.activity = self.app.tabs

    def tearDown(self):
        metaprog.disable_holiday_mode()
        try:
            self.app.destroy()
        except tk.TclError:                              # already closed by the test
            pass
        self.folder.cleanup()

    def click(self, callback):
        """Run a button callback the way Tkinter does: errors go to report_callback_exception."""
        try:
            callback()
        except Exception as error:                      # noqa: BLE001 (same as Tkinter)
            self.app.report_callback_exception(type(error), error, error.__traceback__)

    def answer(self, dialog_class, result):
        patch = mock.patch.object(dialog_class, "show", lambda dialog: (dialog.destroy(), result)[1])
        patch.start()
        self.addCleanup(patch.stop)

    def last_message(self):
        return self.messages[-1] if self.messages else None

    def item_id(self, title):
        return next(i.item_id for i in self.app.library.items.values() if i.title == title)

    def member_id(self, name):
        return next(m.member_id for m in self.app.library.members.values() if m.name == name)

    # ---------------------------------------------------------------- catalog
    def test_tabs(self):
        notebook = self.app.nametowidget(self.catalog.winfo_parent())
        titles = [notebook.tab(t, "text").strip() for t in notebook.tabs()]
        self.assertEqual(titles, ["Catalog", "Members", "Loans", "Bytecode Inspector", "Activity Log"])

    def test_catalog_lists_filters_and_sorts(self):
        self.assertEqual(len(self.catalog.tree.get_children()), 11)
        self.catalog.search_var.set("python")
        self.assertEqual(len(self.catalog.tree.get_children()), 4)
        self.catalog.kind_var.set("EBook")
        self.assertEqual(len(self.catalog.tree.get_children()), 2)
        self.catalog.search_var.set("")
        self.catalog.kind_var.set("All")
        self.catalog.status_var.set("Borrowed")
        self.assertEqual(len(self.catalog.tree.get_children()), 2)
        self.catalog.status_var.set("All")
        self.catalog.sort_var.set("Year (oldest)")
        first = self.catalog.tree.get_children()[0]
        self.assertEqual(self.catalog.tree.item(first, "values")[2], "The Great Gatsby")

    def test_details_panel(self):
        self.catalog.tree.selection_set(str(self.item_id("Fluent Python")))
        self.catalog.show_details()
        text = self.catalog.details.get("1.0", "end")
        for part in ("Luciano Ramalho", "Loan period: 14 days", "Borrowed by Sara Ali", "Reservation queue: Ahmed"):
            self.assertIn(part, text)

    def test_add_item_through_the_form(self):
        self.answer(widgets.TypedFormDialog, (ITEM_REGISTRY["DVD"], {"title": "Up", "year": "2009", "minutes": "96"}))
        self.click(self.catalog.add_item)
        self.assertIn("Up", [i.title for i in self.app.library.items.values()])
        self.assertEqual(len(self.catalog.tree.get_children()), 12)

    def test_add_item_with_empty_or_bad_fields_shows_clear_errors(self):
        cases = [({"title": "", "year": "2020", "author": "", "isbn": ""}, "'title' must not be empty"),
                 ({"title": "X", "year": "", "author": "", "isbn": ""}, "'year' must not be empty"),
                 ({"title": "X", "year": "soon", "author": "", "isbn": ""}, "'year' must be a number")]
        for values, expected in cases:
            with self.subTest(values=values):
                self.answer(widgets.TypedFormDialog, (ITEM_REGISTRY["Book"], values))
                self.click(self.catalog.add_item)
                kind, text = self.last_message()
                self.assertEqual(kind, "error")
                self.assertTrue(text.startswith(expected), text)
        self.assertEqual(len(self.app.library.items), 11)

    def test_real_form_dialog_builds_fields_from_the_class(self):
        dialog = widgets.TypedFormDialog(self.app, "Add item", ITEM_REGISTRY)
        try:
            dialog.type_var.set("EBook")
            dialog.build_fields()
            self.assertEqual(list(dialog.vars), list(ITEM_REGISTRY["EBook"].FIELDS))
            dialog.vars["title"].set("Dive")
            dialog.vars["year"].set("2024")
            dialog.on_ok()
            cls, values = dialog.result
            self.assertIs(cls, ITEM_REGISTRY["EBook"])
            self.assertEqual(cls(**values).describe(), "Book 'Dive' (2024) by unknown author [e-book, 0.0 MB]")
        finally:
            if dialog.winfo_exists():
                dialog.destroy()

    def test_rate_reserve_remove_and_staff_pick(self):
        clean_code = self.item_id("Clean Code")
        self.catalog.tree.selection_set(str(clean_code))
        with mock.patch.object(library_tabs.simpledialog, "askinteger", return_value=3):
            self.click(self.catalog.rate_item)
        self.assertEqual(self.app.library.items[clean_code].ratings[-1], 3)

        self.answer(widgets.FormDialog, {"member": f"{self.member_id('Omar Khaled')} - Omar Khaled (Staff)"})
        self.click(self.catalog.reserve_item)
        self.assertEqual(self.app.library.items[clean_code].reservations, [self.member_id("Omar Khaled")])

        self.click(self.catalog.toggle_staff_pick)
        self.assertIn("[STAFF PICK]", self.app.library.items[clean_code].describe())
        self.click(self.catalog.toggle_staff_pick)
        self.assertNotIn("[STAFF PICK]", self.app.library.items[clean_code].describe())

        wired = self.item_id("Wired")
        self.catalog.tree.selection_set(str(wired))
        self.click(self.catalog.remove_item)
        self.assertNotIn(wired, self.app.library.items)

    def test_rating_a_magazine_is_refused(self):
        self.catalog.tree.selection_set(str(self.item_id("Wired")))
        with mock.patch.object(library_tabs.simpledialog, "askinteger", return_value=5):
            self.click(self.catalog.rate_item)
        self.assertEqual(self.last_message(), ("error", "Magazine items can't be rated"))

    def test_buttons_without_selection_ask_to_select(self):
        self.catalog.tree.selection_set(())
        for action in (self.catalog.remove_item, self.catalog.rate_item, self.catalog.reserve_item,
                       self.catalog.toggle_staff_pick):
            self.click(action)
            self.assertEqual(self.last_message()[0], "info")

    def test_new_category(self):
        name = f"Comic{os.getpid()}"
        self.answer(widgets.FormDialog, {"name": name, "based_on": "Book", "loan_days": "10"})
        self.click(self.catalog.new_category)
        self.assertIn(name, self.catalog.kind_combo.cget("values"))
        self.answer(widgets.FormDialog, {"name": "bad name", "based_on": "Book", "loan_days": "10"})
        self.click(self.catalog.new_category)
        self.assertEqual(self.last_message()[0], "error")

    # ---------------------------------------------------------------- members
    def test_members_tab(self):
        self.assertEqual(len(self.members.tree.get_children()), 5)
        self.members.tree.selection_set(str(self.member_id("Youssef Adel")))
        self.members.show_details()
        text = self.members.details.get("1.0", "end")
        self.assertIn("Borrowing limit: 10 items", text)
        self.assertIn("0.5 EGP/day after 2 grace day(s)", text)

        self.answer(widgets.TypedFormDialog, (MEMBER_REGISTRY["StudentMember"],
                                              {"name": "Laila", "email": "", "university": "AUC"}))
        self.click(self.members.add_member)
        laila = self.member_id("Laila")
        self.members.tree.selection_set(str(laila))
        self.click(self.members.remove_member)
        self.assertNotIn(laila, self.app.library.members)

        self.members.tree.selection_set(str(self.member_id("Sara Ali")))     # has a book: refused
        self.click(self.members.remove_member)
        self.assertEqual(self.last_message()[0], "error")

    # ---------------------------------------------------------------- loans
    def pick(self, var, combo, prefix):
        value = next(v for v in combo.cget("values") if v.startswith(prefix))
        var.set(value)

    def test_borrow_refusal_and_success(self):
        values = self.loans.item_combo.cget("values")
        self.assertTrue(any("Oxford English Dictionary (ReferenceBook, reference only)" in v for v in values))
        self.pick(self.loans.item_var, self.loans.item_combo, f"{self.item_id('Oxford English Dictionary')} -")
        self.pick(self.loans.member_var, self.loans.member_combo, f"{self.member_id('Ahmed Hassan')} -")
        self.click(self.loans.borrow)
        self.assertIn("reference book", self.last_message()[1])

        self.pick(self.loans.item_var, self.loans.item_combo, f"{self.item_id('Clean Code')} -")
        self.click(self.loans.borrow)
        self.assertEqual(self.last_message()[0], "info")
        self.assertEqual(len(self.loans.loans_tree.get_children()), 3)

    def test_borrow_without_choice(self):
        self.loans.item_var.set("")
        self.click(self.loans.borrow)
        self.assertEqual(self.last_message(), ("info", "Choose an item and a member first."))

    def test_return_with_late_days(self):
        fluent = self.item_id("Fluent Python")
        self.loans.loans_tree.selection_set(str(fluent))
        self.loans.late_var.set(5)
        self.click(self.loans.return_item)
        self.assertEqual(self.last_message(), ("info", "Returned. Days late: 5. Fee: 1.50 EGP"))
        self.assertIn("fees collected 1.50 EGP", self.app.status.cget("text"))
        rows = [self.loans.history_tree.item(r, "values") for r in self.loans.history_tree.get_children()]
        fluent_row = next(row for row in rows if row[1] == "Fluent Python")
        self.assertEqual(fluent_row[-1], "1.50")

    def test_holiday_season(self):
        self.loans.holiday_var.set(True)
        self.click(self.loans.toggle_holiday)
        self.assertTrue(any("Clean Code (Book, 28 days)" in v for v in self.loans.item_combo.cget("values")))
        self.loans.holiday_var.set(False)
        self.click(self.loans.toggle_holiday)
        self.assertTrue(any("Clean Code (Book, 14 days)" in v for v in self.loans.item_combo.cget("values")))

    # ---------------------------------------------------------------- tools + saving
    def test_bytecode_tab(self):
        self.assertIn("=== late_fee ===", self.bytecode.output.get("1.0", "end"))
        self.bytecode.source.delete("1.0", "end")
        self.bytecode.source.insert("1.0", "def f(:\n")
        self.bytecode.show_source()
        self.assertIn("SyntaxError on line 1", self.bytecode.output.get("1.0", "end"))

    def test_activity_log_shows_decorator_output(self):
        self.app.refresh_all()
        self.assertIn("OK      Borrow", self.activity.log.get("1.0", "end"))
        operations = [self.activity.stats.item(i, "values")[0] for i in self.activity.stats.get_children()]
        self.assertIn("Library.borrow", operations)

    def test_closing_saves_and_reloads(self):
        self.app.on_close()
        loaded = load_library(self.path)
        self.assertEqual(len(loaded.items), 11)
        self.assertEqual(len(loaded.members), 5)

    # ---------------------------------------------------------------- scaling + layout
    def test_treeview_rowheight_fits_font_linespace(self):
        style = ttk.Style(self.app)
        row_height = int(style.lookup("Treeview", "rowheight"))
        line_height = widgets.treeview_font(self.app, style).metrics("linespace")
        self.assertGreaterEqual(row_height, 24)
        self.assertGreaterEqual(row_height, line_height + 6)

    def test_treeview_and_window_scale_for_large_fonts(self):
        large_font = font.Font(self.app, family="DejaVu Sans", size=22)
        large_linespace = large_font.metrics("linespace")
        with mock.patch.object(app_module, "treeview_font", return_value=large_font), \
             mock.patch.object(widgets, "treeview_font", return_value=large_font):
            scaled_app = LibraryApp(seed_library(), self.path)
            scaled_app.withdraw()
            try:
                row_height = int(ttk.Style(scaled_app).lookup("Treeview", "rowheight"))
                self.assertGreaterEqual(row_height, large_linespace + 6)
                catalog_tree = scaled_app.tabs[0].tree
                self.assertGreater(catalog_tree.column("title", "width"), 290)
                self.assertGreater(catalog_tree.column("status", "width"), 290)
            finally:
                scaled_app.destroy()


if __name__ == "__main__":
    unittest.main()

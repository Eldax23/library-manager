"""Part 6 and Part 7 (logic): metaprogramming, saving / loading, bytecode tools."""
import itertools
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core import bytecode_tools, metaprog  # noqa: E402
from core.decorators import ITEM_REGISTRY  # noqa: E402
from core.storage import load_library, save_library, seed_library  # noqa: E402
from models.items import DVD, Book, EBook, ReferenceBook  # noqa: E402

_names = itertools.count(1)


def unique(prefix="Kind"):
    return f"{prefix}{next(_names)}x{os.getpid()}"


class MetaprogrammingTests(unittest.TestCase):
    def tearDown(self):
        metaprog.disable_holiday_mode()

    def test_create_item_type_makes_a_real_subclass(self):
        name = unique("Comic")
        cls = metaprog.create_item_type(name, "Book", 10)
        comic = cls("Batman", 1987, author="Frank Miller")
        self.assertIs(type(cls), type)
        self.assertEqual([c.__name__ for c in cls.__mro__][:3], [name, "Book", "LibraryItem"])
        self.assertIsInstance(comic, Book)
        self.assertEqual(comic.loan_days(), 10)
        self.assertTrue(comic.describe().startswith(f"{name}: Book 'Batman'"))
        self.assertIs(ITEM_REGISTRY[name], cls)
        self.assertEqual(cls.FIELDS, Book.FIELDS)          # the Add item form works for it too

    def test_create_item_type_validation(self):
        for bad_name in ("comic", "My Comic", "", "Book", "9Lives"):
            with self.subTest(name=bad_name), self.assertRaises(ValueError):
                metaprog.create_item_type(bad_name, "Book", 10)
        with self.assertRaises(ValueError):
            metaprog.create_item_type(unique(), "Spaceship", 10)
        for bad_days in ("", "ten", 0, 400, "-3"):
            with self.subTest(days=bad_days), self.assertRaises(ValueError):
                metaprog.create_item_type(unique(), "Book", bad_days)

    def test_holiday_mode_doubles_and_restores(self):
        items = [Book("A", 2000), EBook("B", 2000), DVD("C", 2000), ReferenceBook("D", 2000)]
        before = [i.loan_days() for i in items]
        metaprog.enable_holiday_mode()
        metaprog.enable_holiday_mode()                     # a second call changes nothing
        self.assertEqual([i.loan_days() for i in items], [d * 2 for d in before])
        metaprog.disable_holiday_mode()
        self.assertEqual([i.loan_days() for i in items], before)

    def test_category_created_during_holiday_is_doubled_too(self):
        metaprog.enable_holiday_mode()
        cls = metaprog.create_item_type(unique(), "Book", 10)
        self.assertEqual(cls("A", 2000).loan_days(), 20)
        metaprog.disable_holiday_mode()
        self.assertEqual(cls("A", 2000).loan_days(), 10)

    def test_staff_pick_patches_one_object_only(self):
        picked, other = Book("A", 2000), Book("B", 2000)
        metaprog.make_staff_pick(picked)
        metaprog.make_staff_pick(picked)                   # no double prefix
        self.assertEqual(picked.describe().count("[STAFF PICK]"), 1)
        self.assertNotIn("STAFF PICK", other.describe())
        metaprog.remove_staff_pick(picked)
        self.assertNotIn("STAFF PICK", picked.describe())
        metaprog.remove_staff_pick(picked)                 # removing twice is safe


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.folder.name, "data.json")

    def tearDown(self):
        self.folder.cleanup()

    def test_missing_file_returns_none(self):
        self.assertIsNone(load_library(self.path))

    def test_round_trip_keeps_everything(self):
        lib = seed_library()
        name = unique("Comic")
        cls = metaprog.create_item_type(name, "Book", 10)
        comic = lib.add_item(cls("Batman", 1987))
        metaprog.make_staff_pick(comic)
        first_loan = lib.active_loans()[0]
        lib.return_item(first_loan.item_id, 5)
        save_library(lib, self.path)
        self.assertFalse(os.path.exists(self.path + ".tmp"))

        loaded = load_library(self.path)
        self.assertEqual(set(loaded.items), set(lib.items))
        self.assertEqual(set(loaded.members), set(lib.members))
        for item_id, item in lib.items.items():
            twin = loaded.items[item_id]
            with self.subTest(item=item.title):
                self.assertIs(type(twin), type(item))
                self.assertEqual(twin.to_dict(), item.to_dict())
                self.assertEqual(twin.describe(), item.describe())
        for member_id, member in lib.members.items():
            self.assertEqual(loaded.members[member_id].to_dict(), member.to_dict())
        self.assertEqual([r.to_dict() for r in loaded.history], [r.to_dict() for r in lib.history])
        self.assertEqual(loaded.next_transaction(), len(lib.history) + 1)
        self.assertEqual(loaded.stats(), lib.stats())

    def test_loaded_library_keeps_working(self):
        save_library(seed_library(), self.path)
        loaded = load_library(self.path)
        sara = next(m for m in loaded.members.values() if m.name == "Sara Ali")
        book_id = sara.borrowed_ids[0]
        self.assertEqual(loaded.return_item(book_id, 5), (5, 1.5))
        new = loaded.add_item(Book("New", 2026))
        self.assertNotIn(new.item_id, [i for i in loaded.items if loaded.items[i] is not new])

    def test_file_is_plain_json(self):
        save_library(seed_library(), self.path)
        with open(self.path, encoding="utf-8") as file:
            data = json.load(file)
        self.assertEqual(sorted(data), ["custom_types", "history", "items", "members"])

    def test_main_recovers_from_a_broken_file(self):
        with open(self.path, "w") as file:
            file.write("{ this is not json")
        code = ("import sys, main, gui.app\n"
                "gui.app.LibraryApp.mainloop = lambda self: self.destroy()\n"
                f"main.DATA_PATH = {self.path!r}\n"
                "main.main()\n")
        result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
        if "TclError" in result.stderr:
            self.skipTest("no display available")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(os.path.exists(self.path + ".broken"))


class BytecodeTests(unittest.TestCase):
    SOURCE = ("def check(x, y):\n"
              "    total = x + y\n"
              "    if total > 10:\n"
              "        return total * 2\n"
              "    return total - 2\n"
              "\n"
              "def outer(n):\n"
              "    return lambda x: x * n\n")

    def test_compile_finds_functions_without_running_them(self):
        found = bytecode_tools.compile_source(self.SOURCE + "\nraise SystemExit('ran!')\n")
        self.assertEqual(list(found), ["check", "outer", "outer.<lambda>"])

    def test_report_contents(self):
        report = bytecode_tools.full_report(bytecode_tools.compile_source(self.SOURCE)["check"], "check")
        for text in ("dis.dis()", "BINARY_OP", "COMPARE_OP", "RETURN_VALUE",
                     "co_varnames (locals) : ('x', 'y', 'total')", "Opcodes used, explained"):
            self.assertIn(text, report)

    def test_closure_details(self):
        found = bytecode_tools.compile_source(self.SOURCE)
        self.assertIn("('n',)", bytecode_tools.code_details(found["outer"]))
        self.assertIn("LOAD_DEREF", bytecode_tools.disassemble(found["outer.<lambda>"]))

    def test_every_opcode_line_has_an_explanation_or_a_pointer(self):
        explained = bytecode_tools.opcode_explanations(bytecode_tools.compile_source(self.SOURCE)["check"])
        self.assertTrue(all(len(line.split(None, 1)) == 2 for line in explained.splitlines()))

    def test_decorated_function_is_unwrapped(self):
        from core.library import Library
        report = bytecode_tools.full_report(Library.borrow)
        self.assertIn("Decorated function", report)
        self.assertIn("Function name        : borrow", report)

    def test_module_without_functions_and_syntax_errors(self):
        self.assertEqual(list(bytecode_tools.compile_source("x = 1 + 2\n")), ["<module>"])
        with self.assertRaises(SyntaxError):
            bytecode_tools.compile_source("def broken(:\n")


if __name__ == "__main__":
    unittest.main()

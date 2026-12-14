"""Part 3, 4 and 5: decorators, functional helpers and the Library rules."""
import inspect
import os
import sys
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.decorators import (ACTION_LOG, CALL_STATS, ITEM_REGISTRY, MEMBER_REGISTRY,  # noqa: E402
                             log_action, make_registry_decorator, require_text, time_it)
from core.functional import (SORT_KEYS, STATUS_FILTERS, apply_filters, make_counter,  # noqa: E402
                             make_fee_calculator, summarize, text_matcher)
from core.library import Library, LibraryError  # noqa: E402
from core.storage import seed_library  # noqa: E402
from models.items import DVD, Book, Magazine, ReferenceBook  # noqa: E402
from models.members import Librarian, Member, StudentAssistant, StudentMember  # noqa: E402


class DecoratorTests(unittest.TestCase):
    def test_time_it_records_calls_and_keeps_metadata(self):
        @time_it
        def sample(a, b=2):
            """Doc."""
            return a + b
        self.assertEqual(sample(1, b=3), 4)
        self.assertEqual(sample.__name__, "sample")
        self.assertEqual(sample.__doc__, "Doc.")
        calls, seconds = CALL_STATS[sample.__qualname__]
        self.assertEqual(calls, 1)
        self.assertGreaterEqual(seconds, 0)

    def test_time_it_records_even_on_error(self):
        @time_it
        def broken():
            raise RuntimeError("x")
        with self.assertRaises(RuntimeError):
            broken()
        self.assertEqual(CALL_STATS[broken.__qualname__][0], 1)

    def test_log_action_logs_ok_and_failed(self):
        @log_action("Test op")
        def operation(fail):
            if fail:
                raise ValueError("nope")
            return "done"
        self.assertEqual(operation(False), "done")
        self.assertTrue(ACTION_LOG[-1].endswith("OK      Test op"))
        with self.assertRaises(ValueError):
            operation(True)
        self.assertTrue(ACTION_LOG[-1].endswith("FAILED  Test op: nope"))

    def test_decorated_library_methods_unwrap_to_the_original(self):
        self.assertEqual(Library.borrow.__name__, "borrow")
        original = inspect.unwrap(Library.borrow)
        self.assertFalse(hasattr(original, "__wrapped__"))

    def test_require_text_positional_and_keyword(self):
        @require_text("name")
        def greet(name, greeting="Hi"):
            return f"{greeting} {name}"
        self.assertEqual(greet("Sara"), "Hi Sara")
        self.assertEqual(greet(name="Sara"), "Hi Sara")
        for bad in ("", "   ", None):
            with self.assertRaises(ValueError):
                greet(bad)

    def test_registry_decorator(self):
        registry = {}
        register = make_registry_decorator(registry)

        @register
        class Thing:
            pass
        self.assertIs(registry["Thing"], Thing)

    def test_all_types_are_registered(self):
        for name in ("Book", "Magazine", "DVD", "EBook", "ReferenceBook"):
            self.assertIn(name, ITEM_REGISTRY)
        for name in ("Member", "StudentMember", "Staff", "Librarian", "StudentAssistant"):
            self.assertIn(name, MEMBER_REGISTRY)

    def test_wraps_keeps_name_and_doc(self):
        self.assertEqual(Library.return_item.__name__, "return_item")
        self.assertTrue(Library.return_item.__doc__.startswith("Returns (days_late, fee)"))
        self.assertTrue(hasattr(Library.return_item, "__wrapped__"))


class FunctionalTests(unittest.TestCase):
    def test_fee_calculator_closure(self):
        student = make_fee_calculator(0.5, 10.0, grace_days=2)
        self.assertEqual(student(0), 0)
        self.assertEqual(student(2), 0)
        self.assertEqual(student(5), 1.5)
        self.assertEqual(student(100), 10.0)
        self.assertEqual(student.__code__.co_freevars, ("grace_days", "max_fee", "rate_per_day"))
        self.assertIn("grace", student.description)

    def test_each_factory_call_is_independent(self):
        a, b = make_fee_calculator(1, 20), make_fee_calculator(2, 20)
        self.assertEqual((a(3), b(3)), (3, 6))

    def test_counter_keeps_private_state(self):
        first, second = make_counter(5), make_counter()
        self.assertEqual([first(), first(), first()], [5, 6, 7])
        self.assertEqual(second(), 1)

    def test_sort_keys(self):
        items = [Book("b", 2001), Book("A", 1999), DVD("c", 2010)]
        self.assertEqual([i.title for i in sorted(items, key=SORT_KEYS["Title"])], ["A", "b", "c"])
        self.assertEqual([i.year for i in sorted(items, key=SORT_KEYS["Year (newest)"])], [2010, 2001, 1999])
        items[0].rate(5)
        self.assertEqual(sorted(items, key=SORT_KEYS["Rating"])[0].title, "b")
        sorted([Magazine("m", 2000), *items], key=SORT_KEYS["Rating"])   # no average_rating: no crash

    def test_text_matcher_and_filters(self):
        items = [Book("Fluent Python", 2022, author="Ramalho"), Book("Clean Code", 2008)]
        self.assertEqual(apply_filters(items, text_matcher("PYTHON")), [items[0]])
        self.assertEqual(apply_filters(items, text_matcher("ramalho")), [items[0]])
        self.assertEqual(apply_filters(items, text_matcher("")), items)
        self.assertEqual(apply_filters(items, text_matcher("2008")), [items[1]])

    def test_status_filters(self):
        free, out, ref = Book("A", 2000), Book("B", 2000), ReferenceBook("C", 2000)
        out.borrow(1, 14)
        self.assertEqual(apply_filters([free, out, ref], STATUS_FILTERS["Available"]), [free])
        self.assertEqual(apply_filters([free, out, ref], STATUS_FILTERS["Borrowed"]), [out])
        self.assertEqual(apply_filters([free, out, ref], STATUS_FILTERS["Reference only"]), [ref])

    def test_summarize(self):
        book, dvd = Book("A", 2000), DVD("B", 2000)
        book.rate(4)
        dvd.rate(5)

        class Record:
            fee = 1.5
        result = summarize([book, dvd, Magazine("C", 2000)], [Record(), Record()])
        self.assertEqual(result, {"items": 3, "borrowed": 0, "average_rating": 4.5, "total_fees": 3.0})


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.lib = Library()
        self.events = []
        self.lib.subscribe(self.events.append)
        self.book = self.lib.add_item(Book("Book", 2000))
        self.ref = self.lib.add_item(ReferenceBook("Ref", 2000))
        self.mag = self.lib.add_item(Magazine("Mag", 2000))
        self.member = self.lib.add_member(Member(name="Ahmed"))
        self.student = self.lib.add_member(StudentMember(name="Sara"))
        self.librarian = self.lib.add_member(Librarian(name="Mona"))

    def test_borrow_sets_due_date_and_history(self):
        record = self.lib.borrow(self.book.item_id, self.member.member_id)
        self.assertEqual(self.book.due_date, date.today() + timedelta(days=14))
        self.assertEqual(self.member.borrowed_ids, [self.book.item_id])
        self.assertEqual(record.tx_id, 1)
        self.assertIn("loans", self.events)

    def test_reference_book_is_refused(self):
        with self.assertRaises(PermissionError):
            self.lib.borrow(self.ref.item_id, self.member.member_id)
        self.assertEqual(self.member.borrowed_ids, [])
        self.assertEqual(self.lib.history, [])

    def test_member_limit(self):
        for i in range(3):
            item = self.lib.add_item(Book(f"B{i}", 2000))
            self.lib.borrow(item.item_id, self.member.member_id)
        with self.assertRaisesRegex(LibraryError, "limit of 3"):
            self.lib.borrow(self.book.item_id, self.member.member_id)

    def test_reservation_queue(self):
        self.lib.borrow(self.book.item_id, self.student.member_id)
        self.lib.reserve(self.book.item_id, self.member.member_id)
        self.lib.return_item(self.book.item_id)
        with self.assertRaisesRegex(LibraryError, "reserved for Ahmed"):
            self.lib.borrow(self.book.item_id, self.librarian.member_id)
        self.lib.borrow(self.book.item_id, self.member.member_id)
        self.assertEqual(self.book.reservations, [])

    def test_cannot_reserve_or_rate_a_magazine(self):
        with self.assertRaisesRegex(LibraryError, "can't be reserved"):
            self.lib.reserve(self.mag.item_id, self.member.member_id)
        with self.assertRaisesRegex(LibraryError, "can't be rated"):
            self.lib.rate(self.mag.item_id, 5)

    def test_late_fees_by_member_type(self):
        for member, expected in ((self.member, 5.0), (self.student, 1.5), (self.librarian, 0.0)):
            with self.subTest(member=member.name):
                self.lib.borrow(self.book.item_id, member.member_id)
                days_late, fee = self.lib.return_item(self.book.item_id, extra_days_late=5)
                self.assertEqual((days_late, fee), (5, expected))
                self.assertEqual(member.borrowed_ids, [])

    def test_real_overdue_days_count(self):
        self.lib.borrow(self.book.item_id, self.member.member_id)
        self.book.due_date = date.today() - timedelta(days=3)
        self.assertEqual(self.lib.return_item(self.book.item_id), (3, 3.0))

    def test_fee_lookup_walks_the_mro(self):
        assistant = self.lib.add_member(StudentAssistant(name="Youssef"))
        self.assertIs(self.lib.fee_for(assistant), self.lib.fee_policies["StudentMember"])
        self.assertIs(self.lib.fee_for(self.librarian), self.lib.fee_policies["Staff"])

    def test_return_fills_history(self):
        self.lib.borrow(self.book.item_id, self.student.member_id)
        self.lib.return_item(self.book.item_id, 5)
        record = self.lib.history[-1]
        self.assertEqual((record.returned_on, record.fee), (date.today().isoformat(), 1.5))

    def test_return_errors(self):
        with self.assertRaisesRegex(LibraryError, "is not borrowed"):
            self.lib.return_item(self.book.item_id)
        with self.assertRaisesRegex(LibraryError, "No item with id 999"):
            self.lib.return_item(999)
        with self.assertRaises(LibraryError):
            self.lib.get_member("abc")

    def test_remove_rules(self):
        self.lib.borrow(self.book.item_id, self.member.member_id)
        with self.assertRaises(LibraryError):
            self.lib.remove_item(self.book.item_id)
        with self.assertRaises(LibraryError):
            self.lib.remove_member(self.member.member_id)
        self.lib.reserve(self.book.item_id, self.student.member_id)
        self.lib.remove_member(self.student.member_id)
        self.assertEqual(self.book.reservations, [])
        self.lib.remove_item(self.mag.item_id)
        self.assertNotIn(self.mag.item_id, self.lib.items)

    def test_find_items(self):
        self.lib.add_item(Book("Python Basics", 2020))
        self.assertEqual([i.title for i in self.lib.find_items("python")], ["Python Basics"])
        self.assertEqual(len(self.lib.find_items(kind="Book")), 3)          # ReferenceBook is a Book
        self.assertEqual(len(self.lib.find_items(kind="ReferenceBook")), 1)
        self.assertEqual([i.title for i in self.lib.find_items(status="Reference only")], ["Ref"])

    def test_stats(self):
        self.lib.borrow(self.book.item_id, self.member.member_id)
        stats = self.lib.stats()
        self.assertEqual((stats["items"], stats["borrowed"], stats["members"]), (3, 1, 3))


class SeedTests(unittest.TestCase):
    def test_sample_data(self):
        lib = seed_library()
        self.assertEqual((len(lib.items), len(lib.members), len(lib.active_loans())), (11, 5, 2))
        self.assertEqual(lib.stats()["average_rating"], 4.5)


if __name__ == "__main__":
    unittest.main()

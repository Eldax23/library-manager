"""Part 1 + Part 2: item and member classes."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.items import (DVD, Book, Borrowable, EBook, ItemFeature, LibraryItem, Magazine,  # noqa: E402
                          Rateable, ReferenceBook, Reservable, print_description)
from models.loan import LoanRecord  # noqa: E402
from models.members import (Librarian, Member, Person, Staff, StudentAssistant,  # noqa: E402
                            StudentMember)


def names(cls):
    return [c.__name__ for c in cls.__mro__]


class ItemInheritanceTests(unittest.TestCase):
    def test_book_mro_is_c3_order(self):
        self.assertEqual(names(Book), ["Book", "LibraryItem", "Borrowable", "Reservable", "Rateable",
                                       "ItemFeature", "object"])

    def test_diamond_base_appears_once(self):
        self.assertEqual(Book.__mro__.count(ItemFeature), 1)

    def test_single_inheritance(self):
        self.assertEqual(EBook.__bases__, (Book,))
        self.assertEqual(ReferenceBook.__bases__, (Book,))
        self.assertTrue(issubclass(EBook, Borrowable))

    def test_cooperative_init_sets_every_mixin_attribute_once(self):
        book = Book("Clean Code", 2008, author="Robert C. Martin")
        self.assertIsNone(book.borrowed_by)
        self.assertEqual(book.reservations, [])
        self.assertEqual(book.ratings, [])
        self.assertEqual(book.author, "Robert C. Martin")

    def test_features_follow_the_mro(self):
        self.assertEqual(Book("A", 2000).features(), ["Borrowable", "Reservable", "Rateable"])
        self.assertEqual(DVD("A", 2000).features(), ["Borrowable", "Rateable"])
        self.assertEqual(Magazine("A", 2000).features(), ["Borrowable"])

    def test_magazine_has_no_rating(self):
        self.assertFalse(hasattr(Magazine("A", 2000), "rate"))
        self.assertFalse(issubclass(Magazine, (Rateable, Reservable)))

    def test_loan_days_are_overridden(self):
        expected = {Book: 14, Magazine: 7, DVD: 3, EBook: 21, ReferenceBook: 0}
        for cls, days in expected.items():
            with self.subTest(cls=cls.__name__):
                self.assertEqual(cls("A", 2000).loan_days(), days)

    def test_describe_extends_parent(self):
        ebook = EBook("Think Python", 2015, author="Allen B. Downey", file_size_mb=4.2)
        self.assertEqual(ebook.describe(), "Book 'Think Python' (2015) by Allen B. Downey [e-book, 4.2 MB]")
        self.assertIn("reference only", ReferenceBook("OED", 1989).describe())

    def test_reference_book_refuses_to_lend(self):
        with self.assertRaises(PermissionError):
            ReferenceBook("OED", 1989).borrow(1, 0)
        self.assertFalse(ReferenceBook.CAN_LEAVE)

    def test_borrow_and_give_back(self):
        book = Book("A", 2000)
        book.borrow(7, 14)
        self.assertFalse(book.is_available)
        with self.assertRaises(ValueError):
            book.borrow(8, 14)
        book.give_back()
        self.assertTrue(book.is_available)
        self.assertIsNone(book.due_date)

    def test_rating_rules(self):
        dvd = DVD("A", 2000)
        self.assertEqual(dvd.average_rating(), 0.0)
        dvd.rate(5)
        dvd.rate(4)
        self.assertEqual(dvd.average_rating(), 4.5)
        for bad in (0, 6):
            with self.assertRaises(ValueError):
                dvd.rate(bad)

    def test_reservations_reject_duplicates(self):
        book = Book("A", 2000)
        book.reserve(1)
        with self.assertRaises(ValueError):
            book.reserve(1)
        book.borrow(2, 14)
        with self.assertRaises(ValueError):
            book.reserve(2)

    def test_identity_vs_equality(self):
        book = Book("A", 2000)
        same_id = Book("B", 2001, item_id=book.item_id)
        self.assertTrue(book == same_id)
        self.assertFalse(book is same_id)
        self.assertEqual(len({book, same_id}), 1)

    def test_ids_are_unique_and_follow_loaded_ids(self):
        first, second = Book("A", 2000), Book("B", 2000)
        self.assertNotEqual(first.item_id, second.item_id)
        Book("C", 2000, item_id=10_000)
        self.assertGreater(Book("D", 2000).item_id, 10_000)

    def test_validation_messages(self):
        with self.assertRaisesRegex(ValueError, "'title' must not be empty"):
            Book("   ", 2000)
        with self.assertRaisesRegex(ValueError, "'year' must not be empty"):
            Book("A", "")
        with self.assertRaisesRegex(ValueError, "'year' must be a number"):
            Book("A", "abc")
        with self.assertRaisesRegex(ValueError, "'minutes' must be a number"):
            DVD("A", 2000, minutes="long")
        self.assertEqual(DVD("A", 2000, minutes="").minutes, 0)
        self.assertEqual(EBook("A", 2000, file_size_mb="").file_size_mb, 0.0)

    def test_form_text_is_converted(self):
        book = Book(" Title ", "1999")
        self.assertEqual((book.title, book.year), ("Title", 1999))

    def test_protocol_duck_typing(self):
        class Anything:
            def describe(self):
                return "duck"
        self.assertEqual(print_description(Anything()), "duck")
        self.assertIn("Clean", print_description(Book("Clean", 2008)))

    def test_to_dict_has_type_and_fields(self):
        data = EBook("A", 2000, author="X", file_size_mb=1.5).to_dict()
        self.assertEqual(data["type"], "EBook")
        for key in ("item_id", "title", "year", "author", "isbn", "file_size_mb", "ratings", "reservations"):
            self.assertIn(key, data)

    def test_fields_extend_parent_fields(self):
        self.assertEqual(Book.FIELDS[:2], LibraryItem.FIELDS)
        self.assertEqual(EBook.FIELDS[:-1], Book.FIELDS)


class MemberTests(unittest.TestCase):
    def test_student_assistant_mro(self):
        self.assertEqual(names(StudentAssistant), ["StudentAssistant", "StudentMember", "Staff", "Member",
                                                   "Person", "object"])

    def test_borrowing_limits(self):
        expected = {Member: 3, StudentMember: 5, Staff: 10, Librarian: 15, StudentAssistant: 10}
        for cls, limit in expected.items():
            with self.subTest(cls=cls.__name__):
                self.assertEqual(cls(name="X").max_items(), limit)

    def test_explicit_parent_calls_beat_the_mro(self):
        assistant = StudentAssistant(name="Y")
        self.assertEqual(StudentMember.max_items(assistant), 5)
        self.assertEqual(assistant.max_items(), 10)

    def test_diamond_init_runs_member_once_and_keeps_both_fields(self):
        assistant = StudentAssistant(name="Youssef", university="ASU", department="Library")
        self.assertEqual((assistant.university, assistant.department), ("ASU", "Library"))
        self.assertEqual(assistant.borrowed_ids, [])

    def test_describe_chains_through_the_mro(self):
        text = StudentAssistant(name="Youssef", university="ASU", department="Library").describe()
        self.assertEqual(text, "Student Assistant Youssef (Library) from ASU")

    def test_can_borrow(self):
        member = Member(name="Ahmed")
        member.borrowed_ids = [1, 2, 3]
        self.assertFalse(member.can_borrow())

    def test_name_required(self):
        with self.assertRaisesRegex(ValueError, "'name' must not be empty"):
            Member(name="")

    def test_keyword_only_init(self):
        with self.assertRaises(TypeError):
            StudentMember("Sara")

    def test_person_is_base(self):
        self.assertTrue(issubclass(Librarian, Person))


class LoanRecordTests(unittest.TestCase):
    def test_slots_mean_no_dict(self):
        record = LoanRecord(1, 2, 3, "2026-01-01")
        self.assertFalse(hasattr(record, "__dict__"))
        with self.assertRaises(AttributeError):
            record.typo = 5

    def test_to_dict_round_trip(self):
        record = LoanRecord(1, 2, 3, "2026-01-01", "2026-01-05", 1.5)
        self.assertEqual(LoanRecord(**record.to_dict()).to_dict(), record.to_dict())


if __name__ == "__main__":
    unittest.main()

"""
Saving / loading the library as JSON, plus sample data.

Dynamic language idea: objects are re-created from the CLASS NAME stored in the file
(ITEM_REGISTRY["Book"] -> the Book class), and classes made at runtime with type()
are re-created before the items that use them.
"""
import json
import os
from datetime import date

import models.items  # noqa: F401  (importing registers the item classes)
import models.members  # noqa: F401  (importing registers the member classes)
from core import metaprog
from core.decorators import ACTION_LOG, ITEM_REGISTRY, MEMBER_REGISTRY
from core.functional import make_counter
from core.library import Library
from models.items import DVD, Book, EBook, Magazine, ReferenceBook
from models.loan import LoanRecord
from models.members import Librarian, Member, Staff, StudentAssistant, StudentMember

ITEM_STATE_KEYS = ("borrowed_by", "due_date", "ratings", "reservations", "staff_pick")


def save_library(library, path):
    data = {
        "custom_types": metaprog.CUSTOM_TYPES,
        "items": [item.to_dict() for item in library.items.values()],
        "members": [member.to_dict() for member in library.members.values()],
        "history": [record.to_dict() for record in library.history],
    }
    temp_path = path + ".tmp"
    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
    os.replace(temp_path, path)


def load_library(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as file:
        data = json.load(file)

    for spec in data.get("custom_types", []):
        if spec["name"] not in ITEM_REGISTRY:
            metaprog.create_item_type(**spec)

    library = Library()
    for raw in data.get("items", []):
        raw = dict(raw)
        cls = ITEM_REGISTRY[raw.pop("type")]                     # class looked up by its name
        state = {key: raw.pop(key) for key in ITEM_STATE_KEYS if key in raw}
        item = cls(**raw)
        if state.get("borrowed_by") is not None:
            item.borrowed_by = state["borrowed_by"]
            item.due_date = date.fromisoformat(state["due_date"])
        if "ratings" in state and hasattr(item, "ratings"):
            item.ratings = list(state["ratings"])
        if "reservations" in state and hasattr(item, "reservations"):
            item.reservations = list(state["reservations"])
        if state.get("staff_pick"):
            metaprog.make_staff_pick(item)
        library.items[item.item_id] = item

    for raw in data.get("members", []):
        raw = dict(raw)
        cls = MEMBER_REGISTRY[raw.pop("type")]
        member = cls(**raw)
        library.members[member.member_id] = member

    library.history = [LoanRecord(**raw) for raw in data.get("history", [])]
    last_tx = max((record.tx_id for record in library.history), default=0)
    library.next_transaction = make_counter(last_tx + 1)
    ACTION_LOG.append(f"Loaded {len(library.items)} items and {len(library.members)} members from file")
    return library


def seed_library():
    """Sample data used the first time the app starts."""
    library = Library()
    add = library.add_item
    clean_code = add(Book("Clean Code", 2008, author="Robert C. Martin", isbn="9780132350884"))
    fluent = add(Book("Fluent Python", 2022, author="Luciano Ramalho", isbn="9781492056355"))
    add(Book("Python Crash Course", 2023, author="Eric Matthes", isbn="9781718502703"))
    add(Book("The Great Gatsby", 1925, author="F. Scott Fitzgerald"))
    add(EBook("Automate the Boring Stuff with Python", 2019, author="Al Sweigart", file_size_mb=12.5))
    add(EBook("Think Python", 2015, author="Allen B. Downey", file_size_mb=4.2))
    add(ReferenceBook("Oxford English Dictionary", 1989, author="Oxford University Press"))
    add(Magazine("National Geographic", 2024, issue="March 2024"))
    add(Magazine("Wired", 2025, issue="Vol. 33 No. 2"))
    imitation = add(DVD("The Imitation Game", 2014, minutes=114))
    inception = add(DVD("Inception", 2010, minutes=148))

    ahmed = library.add_member(Member(name="Ahmed Hassan", email="ahmed@example.com"))
    sara = library.add_member(StudentMember(name="Sara Ali", email="sara@example.com",
                                            university="Cairo University"))
    library.add_member(Staff(name="Omar Khaled", email="omar@example.com", department="IT"))
    library.add_member(Librarian(name="Mona Youssef", email="mona@example.com", department="Library"))
    library.add_member(StudentAssistant(name="Youssef Adel", email="youssef@example.com",
                                        university="Ain Shams University", department="Library"))

    for item, stars in ((clean_code, 5), (clean_code, 4), (fluent, 5), (inception, 5),
                        (inception, 4), (imitation, 4)):
        library.rate(item.item_id, stars)
    library.borrow(fluent.item_id, sara.member_id)
    library.reserve(fluent.item_id, ahmed.member_id)
    library.borrow(inception.item_id, ahmed.member_id)
    return library

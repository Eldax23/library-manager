"""
Library items.

Concepts applied:
    * SINGLE inheritance   : EBook(Book), ReferenceBook(Book)
    * MULTIPLE inheritance : Book(LibraryItem, Borrowable, Reservable, Rateable)
    * DIAMOND + MRO (C3)   : Borrowable, Reservable and Rateable all inherit ItemFeature,
                             cooperative super() calls walk the whole MRO once.
    * Polymorphism         : describe(), loan_days(), borrow() behave differently per class.
    * Protocol (duck typing / structural typing)
"""
from datetime import date, timedelta
from typing import Protocol

from core.decorators import register_item_type, require_text


class Describable(Protocol):
    """Anything that has describe() 'is' Describable - no inheritance needed (duck typing)."""
    def describe(self) -> str: ...


def print_description(thing: Describable) -> str:
    """Works with items, members, or any object with describe()."""
    return thing.describe()


def to_number(value, field, kind=int, default=None):
    """Converts form text to a number, with a clear message instead of Python's own error."""
    if value is None or str(value).strip() == "":
        if default is not None:
            return default
        raise ValueError(f"'{field}' must not be empty")
    try:
        return kind(value)
    except (TypeError, ValueError):
        raise ValueError(f"'{field}' must be a number, got {value!r}") from None


# --------------------------------------------------------------------------- base class
class LibraryItem:
    FIELDS = ("title", "year")   # used by the GUI to build forms dynamically (introspection)
    CAN_LEAVE = True             # can it leave the building?
    _next_id = 1                 # class attribute shared by all items

    @require_text("title")
    def __init__(self, title, year, item_id=None, **kwargs):
        year = to_number(year, "year")      # validate before using up an id
        super().__init__(**kwargs)          # cooperative: continues along the MRO (to the mixins)
        if item_id is None:
            item_id = LibraryItem._next_id
        LibraryItem._next_id = max(LibraryItem._next_id, int(item_id) + 1)
        self.item_id = int(item_id)
        self.title = str(title).strip()
        self.year = year

    def loan_days(self):
        return 14

    def describe(self):
        return f"'{self.title}' ({self.year})"

    def search_text(self):
        return " ".join(str(getattr(self, field, "")) for field in self.FIELDS).lower()

    def to_dict(self):
        data = {"type": type(self).__name__, "item_id": self.item_id}
        data.update({field: getattr(self, field) for field in self.FIELDS})
        for attr in ("borrowed_by", "ratings", "reservations", "staff_pick"):
            if hasattr(self, attr):
                data[attr] = getattr(self, attr)
        if getattr(self, "due_date", None):
            data["due_date"] = self.due_date.isoformat()
        return data

    # == compares VALUE (same item id), `is` compares IDENTITY (same object in memory)
    def __eq__(self, other):
        return isinstance(other, LibraryItem) and self.item_id == other.item_id

    def __hash__(self):
        return hash(self.item_id)

    def __repr__(self):
        return f"{type(self).__name__}(id={self.item_id}, title={self.title!r})"


# --------------------------------------------------------------------------- mixins (diamond)
class ItemFeature:
    """Top of the diamond. Every mixin calls super(), so the chain reaches this class last."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def features(self):
        return []


class Borrowable(ItemFeature):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.borrowed_by = None
        self.due_date = None

    def features(self):
        return ["Borrowable"] + super().features()

    @property
    def is_available(self):
        return self.borrowed_by is None

    def borrow(self, member_id, days):
        if not self.is_available:
            raise ValueError(f"'{self.title}' is already borrowed")
        self.borrowed_by = member_id
        self.due_date = date.today() + timedelta(days=days)

    def give_back(self):
        self.borrowed_by = None
        self.due_date = None


class Reservable(ItemFeature):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.reservations = []          # queue of member ids

    def features(self):
        return ["Reservable"] + super().features()

    def reserve(self, member_id):
        if member_id in self.reservations:
            raise ValueError("This member already reserved this item")
        if getattr(self, "borrowed_by", None) == member_id:
            raise ValueError("This member already has the item")
        self.reservations.append(member_id)


class Rateable(ItemFeature):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.ratings = []

    def features(self):
        return ["Rateable"] + super().features()

    def rate(self, stars):
        stars = int(stars)
        if not 1 <= stars <= 5:
            raise ValueError("Rating must be between 1 and 5")
        self.ratings.append(stars)

    def average_rating(self):
        return round(sum(self.ratings) / len(self.ratings), 1) if self.ratings else 0.0


# --------------------------------------------------------------------------- concrete items
@register_item_type
class Book(LibraryItem, Borrowable, Reservable, Rateable):      # MULTIPLE inheritance
    FIELDS = LibraryItem.FIELDS + ("author", "isbn")

    def __init__(self, title, year, author="", isbn="", **kwargs):
        super().__init__(title=title, year=year, **kwargs)
        self.author = author
        self.isbn = isbn

    def describe(self):                                         # overriding + super()
        return f"Book {super().describe()} by {self.author or 'unknown author'}"


@register_item_type
class Magazine(LibraryItem, Borrowable):
    FIELDS = LibraryItem.FIELDS + ("issue",)

    def __init__(self, title, year, issue="", **kwargs):
        super().__init__(title=title, year=year, **kwargs)
        self.issue = issue

    def loan_days(self):
        return 7

    def describe(self):
        return f"Magazine {super().describe()}, issue {self.issue or '-'}"


@register_item_type
class DVD(LibraryItem, Borrowable, Rateable):
    FIELDS = LibraryItem.FIELDS + ("minutes",)

    def __init__(self, title, year, minutes=0, **kwargs):
        super().__init__(title=title, year=year, **kwargs)
        self.minutes = to_number(minutes, "minutes", int, default=0)

    def loan_days(self):
        return 3

    def describe(self):
        return f"DVD {super().describe()}, {self.minutes} min"


@register_item_type
class EBook(Book):                                              # SINGLE inheritance
    FIELDS = Book.FIELDS + ("file_size_mb",)

    def __init__(self, title, year, author="", isbn="", file_size_mb=0.0, **kwargs):
        super().__init__(title, year, author, isbn, **kwargs)
        self.file_size_mb = to_number(file_size_mb, "file_size_mb", float, default=0.0)

    def loan_days(self):
        return 21

    def describe(self):
        return f"{super().describe()} [e-book, {self.file_size_mb} MB]"


@register_item_type
class ReferenceBook(Book):                                      # SINGLE inheritance
    CAN_LEAVE = False

    def loan_days(self):
        return 0

    def borrow(self, member_id, days):                          # overriding: same call, other behaviour
        raise PermissionError(f"'{self.title}' is a reference book and can't leave the library")

    def describe(self):
        return f"{super().describe()} (reference only)"

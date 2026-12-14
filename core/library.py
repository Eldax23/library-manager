"""
The Library: all business logic (no GUI code here).

Course concepts:
    * Decorators on methods      : @log_action(...), @time_it            (Lab 5 / Lab 7)
    * Closures                   : fee policies, transaction counter     (Lab 5)
    * Event callbacks            : subscribe(callback) -> GUI refreshes  (Lab 5 "callbacks")
    * Duck typing / introspection: hasattr(item, "borrow")               (Lab 6)
    * Dynamic dispatch           : item.borrow(...) / item.loan_days()   (Lab 6)
    * MRO walking                : fee_for() searches type(member).__mro__ (Lab 6)
"""
from datetime import date

from core.decorators import ITEM_REGISTRY, log_action, time_it
from core.functional import (SORT_KEYS, STATUS_FILTERS, apply_filters, make_counter,
                             make_fee_calculator, summarize, text_matcher)
from models.loan import LoanRecord


class LibraryError(Exception):
    """A rule of the library was broken (shown to the user as a normal message)."""


class Library:
    def __init__(self):
        self.items = {}       # item_id -> item
        self.members = {}     # member_id -> member
        self.history = []     # list of LoanRecord
        self._listeners = []  # callback functions
        self.next_transaction = make_counter(1)
        # Class name -> closure. The most specific class in the member's MRO wins.
        self.fee_policies = {
            "Member": make_fee_calculator(1.0, 20.0),
            "StudentMember": make_fee_calculator(0.5, 10.0, grace_days=2),
            "Staff": make_fee_calculator(0.0, 0.0),
        }

    # ------------------------------------------------------------------ callbacks
    def subscribe(self, callback):
        self._listeners.append(callback)

    def _notify(self, event):
        for callback in self._listeners:
            callback(event)

    # ------------------------------------------------------------------ lookups
    def get_item(self, item_id):
        try:
            return self.items[int(item_id)]
        except (KeyError, ValueError, TypeError):
            raise LibraryError(f"No item with id {item_id}") from None

    def get_member(self, member_id):
        try:
            return self.members[int(member_id)]
        except (KeyError, ValueError, TypeError):
            raise LibraryError(f"No member with id {member_id}") from None

    # ------------------------------------------------------------------ catalog
    @log_action("Add item")
    @time_it
    def add_item(self, item):
        self.items[item.item_id] = item
        self._notify("items")
        return item

    @log_action("Remove item")
    def remove_item(self, item_id):
        item = self.get_item(item_id)
        if getattr(item, "borrowed_by", None) is not None:
            raise LibraryError("You can't remove an item that is currently borrowed")
        del self.items[item.item_id]
        self._notify("items")

    @log_action("Add member")
    @time_it
    def add_member(self, member):
        self.members[member.member_id] = member
        self._notify("members")
        return member

    @log_action("Remove member")
    def remove_member(self, member_id):
        member = self.get_member(member_id)
        if getattr(member, "borrowed_ids", []):
            raise LibraryError(f"{member.name} still has borrowed items")
        del self.members[member.member_id]
        for item in self.items.values():
            if member.member_id in getattr(item, "reservations", []):
                item.reservations.remove(member.member_id)
        self._notify("members")

    # ------------------------------------------------------------------ loans
    @log_action("Borrow")
    @time_it
    def borrow(self, item_id, member_id):
        item = self.get_item(item_id)
        member = self.get_member(member_id)

        if not hasattr(item, "borrow"):                 # duck typing: can it be borrowed?
            raise LibraryError(f"{type(item).__name__} items can't be borrowed")
        if not member.can_borrow():
            raise LibraryError(f"{member.name} reached the limit of {member.max_items()} items")

        queue = getattr(item, "reservations", [])
        if queue and queue[0] != member.member_id:
            first = self.members.get(queue[0])
            raise LibraryError(f"This item is reserved for {first.name if first else 'another member'} first")

        item.borrow(member.member_id, item.loan_days())  # dynamic dispatch (ReferenceBook refuses)
        if queue and queue[0] == member.member_id:
            queue.pop(0)
        member.borrowed_ids.append(item.item_id)

        record = LoanRecord(self.next_transaction(), item.item_id, member.member_id,
                            date.today().isoformat())
        self.history.append(record)
        self._notify("loans")
        return record

    @log_action("Return")
    @time_it
    def return_item(self, item_id, extra_days_late=0):
        """Returns (days_late, fee). extra_days_late lets you simulate a late return in the demo."""
        item = self.get_item(item_id)
        if getattr(item, "borrowed_by", None) is None:
            raise LibraryError(f"'{item.title}' is not borrowed")
        member = self.get_member(item.borrowed_by)

        days_late = max(0, (date.today() - item.due_date).days) + int(extra_days_late)
        fee = self.fee_for(member)(days_late)              # calling a closure

        item.give_back()
        if item.item_id in member.borrowed_ids:
            member.borrowed_ids.remove(item.item_id)
        for record in reversed(self.history):
            if record.item_id == item.item_id and record.returned_on is None:
                record.returned_on = date.today().isoformat()
                record.fee = fee
                break
        self._notify("loans")
        return days_late, fee

    def fee_for(self, member):
        """Walks the MRO of the member's class and returns the first matching fee closure."""
        for cls in type(member).__mro__:
            if cls.__name__ in self.fee_policies:
                return self.fee_policies[cls.__name__]
        return lambda days_late: 0.0

    @log_action("Reserve")
    def reserve(self, item_id, member_id):
        item = self.get_item(item_id)
        member = self.get_member(member_id)
        if not hasattr(item, "reserve"):
            raise LibraryError(f"{type(item).__name__} items can't be reserved")
        item.reserve(member.member_id)
        self._notify("items")

    @log_action("Rate")
    def rate(self, item_id, stars):
        item = self.get_item(item_id)
        if not hasattr(item, "rate"):
            raise LibraryError(f"{type(item).__name__} items can't be rated")
        item.rate(stars)
        self._notify("items")

    # ------------------------------------------------------------------ queries
    @time_it
    def find_items(self, text="", kind="All", status="All", sort_by="Title"):
        predicates = [text_matcher(text), STATUS_FILTERS[status]]
        if kind != "All":
            wanted = ITEM_REGISTRY[kind]
            predicates.append(lambda item: isinstance(item, wanted))   # subclasses included
        return sorted(apply_filters(self.items.values(), *predicates), key=SORT_KEYS[sort_by])

    def active_loans(self):
        return [item for item in self.items.values() if getattr(item, "borrowed_by", None) is not None]

    def stats(self):
        result = summarize(self.items.values(), self.history)
        result["members"] = len(self.members)
        return result

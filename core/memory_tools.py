"""
Memory Lab: every function returns a text report built from the REAL objects of the app.

Course concepts (Lab 4 - Memory Management in Python):
    references & id(), `is` vs `==`, mutable vs immutable, shallow vs deep copy,
    pass-by-object-reference, __slots__, reference counting, garbage collector & cycles.
"""
import copy
import gc
import sys
import tracemalloc

from models.loan import LoanRecord


class LoanRecordWithDict:
    """Same fields as LoanRecord but WITHOUT __slots__ (every object gets a __dict__)."""
    def __init__(self, tx_id, item_id, member_id, borrowed_on, returned_on=None, fee=0.0):
        self.tx_id = tx_id
        self.item_id = item_id
        self.member_id = member_id
        self.borrowed_on = borrowed_on
        self.returned_on = returned_on
        self.fee = fee


def _first(collection):
    for value in collection.values():
        return value
    raise ValueError("Add at least one item / member first")


def references_report(library):
    item = _first(library.items)
    alias = item                              # a second NAME for the same object
    looked_up = library.items[item.item_id]   # a third name, from the dictionary
    return "\n".join([
        "Variables are NAMES (labels) bound to objects, not boxes.",
        "",
        f"item      = {item!r}",
        "alias     = item",
        "looked_up = library.items[item.item_id]",
        "",
        f"id(item)      = {id(item)}",
        f"id(alias)     = {id(alias)}",
        f"id(looked_up) = {id(looked_up)}",
        f"alias is item -> {alias is item}   (same address = same object)",
        "",
        f"sys.getrefcount(item) = {sys.getrefcount(item)}",
        "   (includes the temporary reference made by passing it to getrefcount)",
    ])


def identity_report(library):
    item = _first(library.items)
    clone = copy.copy(item)
    return "\n".join([
        "`==` compares VALUES (LibraryItem.__eq__ compares item_id).",
        "`is` compares IDENTITY (same object in memory).",
        "",
        "clone = copy.copy(item)",
        f"id(item)  = {id(item)}",
        f"id(clone) = {id(clone)}",
        f"item == clone -> {item == clone}",
        f"item is clone -> {item is clone}",
    ])


def mutability_report(library):
    item = _first(library.items)
    title = item.title
    old_id = id(title)
    same_title = title
    title += " (2nd edition)"                     # str is immutable -> NEW object

    member = _first(library.members)
    borrowed = member.borrowed_ids
    alias = borrowed
    before = list(borrowed)
    alias.append(999)                             # list is mutable -> SAME object changes
    after = list(borrowed)
    alias.remove(999)                             # undo the demo change
    return "\n".join([
        "IMMUTABLE (str): += creates a new object",
        f"  same_title = title; title += ' (2nd edition)'",
        f"  id before = {old_id}, id after = {id(title)}  -> changed: {old_id != id(title)}",
        f"  same_title is still {same_title!r}",
        "",
        "MUTABLE (list): changing through an alias changes the original",
        f"  alias = member.borrowed_ids; alias.append(999)",
        f"  member.borrowed_ids before: {before}",
        f"  member.borrowed_ids after : {after}   <- the member's list changed too!",
        "  (the demo then removes 999 again)",
    ])


def copy_report(library):
    rateable = [item for item in library.items.values() if hasattr(item, "ratings")]
    if not rateable:
        return "Add a Book or DVD first."
    item = rateable[0]
    shallow = copy.copy(item)
    deep = copy.deepcopy(item)
    original_ratings = list(item.ratings)

    shallow.ratings.append(1)
    after_shallow = list(item.ratings)
    item.ratings.pop()                             # undo
    deep.ratings.append(1)
    after_deep = list(item.ratings)
    return "\n".join([
        f"item = {item!r}, item.ratings = {original_ratings}",
        "",
        "shallow = copy.copy(item)      -> new object, but SAME inner list",
        f"  shallow.ratings is item.ratings -> {shallow.ratings is item.ratings}",
        f"  shallow.ratings.append(1)  => item.ratings = {after_shallow}   (original changed!)",
        "",
        "deep = copy.deepcopy(item)     -> new object AND new inner list",
        f"  deep.ratings is item.ratings -> {deep.ratings is item.ratings}",
        f"  deep.ratings.append(1)     => item.ratings = {after_deep}   (original safe)",
    ])


def pass_by_reference_report(library):
    member = _first(library.members)

    def add_temp(lst):
        lst.append("TEMP")        # mutates the caller's object

    def rebind(lst):
        lst = ["new list"]        # only changes the local name
        return lst

    add_temp(member.borrowed_ids)
    after_mutation = list(member.borrowed_ids)
    member.borrowed_ids.remove("TEMP")
    rebind(member.borrowed_ids)
    return "\n".join([
        "Python passes REFERENCES to objects into functions.",
        "",
        "def add_temp(lst): lst.append('TEMP')",
        f"add_temp(member.borrowed_ids) -> {after_mutation}   (caller's list changed)",
        "",
        "def rebind(lst): lst = ['new list']",
        f"rebind(member.borrowed_ids)   -> {member.borrowed_ids}   (caller's list NOT changed)",
    ])


def slots_report(count=20000):
    def measure(factory):
        gc.collect()
        tracemalloc.start()
        objects = [factory(i) for i in range(count)]
        current, _peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        del objects
        return current

    with_slots = measure(lambda i: LoanRecord(i, i, i, "2026-01-01"))
    with_dict = measure(lambda i: LoanRecordWithDict(i, i, i, "2026-01-01"))
    one_slot = LoanRecord(1, 1, 1, "2026-01-01")
    one_dict = LoanRecordWithDict(1, 1, 1, "2026-01-01")
    return "\n".join([
        f"Creating {count:,} loan records:",
        f"  LoanRecord (with __slots__) : {with_slots / 1024:8.1f} KiB",
        f"  LoanRecordWithDict          : {with_dict / 1024:8.1f} KiB",
        f"  saved                       : {(with_dict - with_slots) / 1024:8.1f} KiB",
        "",
        f"hasattr(one_slot, '__dict__') -> {hasattr(one_slot, '__dict__')}",
        f"sys.getsizeof(one_dict) + its __dict__ = "
        f"{sys.getsizeof(one_dict)} + {sys.getsizeof(one_dict.__dict__)} bytes",
        f"sys.getsizeof(one_slot)                = {sys.getsizeof(one_slot)} bytes",
    ])


def gc_report():
    class Node:
        def __init__(self, name):
            self.name = name
            self.ref = None

    gc.collect()
    a = Node("a")
    b = Node("b")
    a.ref = b                 # a -> b
    b.ref = a                 # b -> a   (circular reference)
    count_a = sys.getrefcount(a)
    del a, b                  # names gone, but each object is still referenced by the other
    freed = gc.collect()      # the cyclic garbage collector finds and frees them
    return "\n".join([
        "a = Node(); b = Node(); a.ref = b; b.ref = a   (cycle)",
        f"sys.getrefcount(a) before del = {count_a}",
        "del a, b   -> reference counts never reach 0 because of the cycle",
        f"gc.collect() -> found {freed} unreachable objects and freed them",
        "",
        f"gc.isenabled()     = {gc.isenabled()}",
        f"gc.get_threshold() = {gc.get_threshold()}",
        f"gc.get_count()     = {gc.get_count()}",
    ])


REPORTS = {
    "References & id()": references_report,
    "is vs ==": identity_report,
    "Mutable vs immutable": mutability_report,
    "Shallow vs deep copy": copy_report,
    "Pass by object reference": pass_by_reference_report,
    "__slots__ memory": lambda library: slots_report(),
    "Garbage collector": lambda library: gc_report(),
}

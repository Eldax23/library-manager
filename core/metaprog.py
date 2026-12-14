"""
Metaprogramming features of the app.

Concepts applied:
    * create_item_type     -> builds a NEW CLASS at runtime with the 3-argument type()
    * enable_holiday_mode  -> extended holiday loans: CLASS-level monkey patching (replace loan_days on the classes)
    * make_staff_pick      -> INSTANCE-level monkey patching with types.MethodType
"""
import types

from core.decorators import ITEM_REGISTRY, register_item_type
from models.items import LibraryItem

CUSTOM_TYPES = []        # remembered so storage.py can re-create them on the next start
_holiday_backup = {}     # class -> original loan_days function
_holiday_factor = 2


def create_item_type(name, base, loan_days):
    """Example: create_item_type("Comic", "Book", 10) -> class Comic(Book) made with type()."""
    name = str(name).strip()
    if not name.isidentifier() or not name[0].isupper():
        raise ValueError("Type name must be a valid class name starting with a capital letter, e.g. Comic")
    if name in ITEM_REGISTRY:
        raise ValueError(f"A type called {name} already exists")
    if base not in ITEM_REGISTRY:
        raise ValueError(f"Unknown base type {base}")

    base_cls = ITEM_REGISTRY[base]
    try:
        loan_days = int(loan_days)
    except (TypeError, ValueError):
        raise ValueError("Loan days must be a whole number") from None
    if not 1 <= loan_days <= 365:
        raise ValueError("Loan days must be between 1 and 365")

    def describe(self):
        return f"{name}: {base_cls.describe(self)}"

    new_cls = type(
        name,                     # 1. class name
        (base_cls,),              # 2. tuple of base classes
        {                         # 3. class dictionary (attributes + methods)
            "__module__": __name__,
            "__doc__": f"Created at runtime with type() - based on {base}",
            "loan_days": lambda self: loan_days,
            "describe": describe,
        },
    )
    register_item_type(new_cls)   # calling a decorator manually
    if holiday_mode_enabled():    # created during the holiday season: patch it like the others
        _patch_loan_days(new_cls, _holiday_factor)
    CUSTOM_TYPES.append({"name": name, "base": base, "loan_days": loan_days})
    return new_cls


def holiday_mode_enabled():
    return bool(_holiday_backup)


def _patch_loan_days(cls, factor):
    """Class-level monkey patch: replace cls.loan_days with a version that multiplies it."""
    original = cls.__dict__["loan_days"]
    _holiday_backup[cls] = original

    def patched(self, _original=original):      # default argument freezes THIS class's method
        return _original(self) * factor
    cls.loan_days = patched


def enable_holiday_mode(factor=2):
    """Monkey patch: every class that defines loan_days gets a version that multiplies it."""
    global _holiday_factor
    if _holiday_backup:
        return
    _holiday_factor = factor
    for cls in [LibraryItem, *ITEM_REGISTRY.values()]:
        if "loan_days" in cls.__dict__:          # only classes that define it themselves
            _patch_loan_days(cls, factor)


def disable_holiday_mode():
    for cls, original in _holiday_backup.items():
        cls.loan_days = original
    _holiday_backup.clear()


def make_staff_pick(item):
    """Gives ONE object its own describe() - other objects of the same class are not affected."""
    class_describe = type(item).describe
    item.describe = types.MethodType(lambda self: "[STAFF PICK] " + class_describe(self), item)
    item.staff_pick = True


def remove_staff_pick(item):
    if "describe" in item.__dict__:
        del item.describe          # the class method becomes visible again
    item.staff_pick = False

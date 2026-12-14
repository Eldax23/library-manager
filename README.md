# Library Manager — Dynamic Languages Project

A Python **desktop application** (Tkinter) for running a small library: books, e-books,
magazines, DVDs, members, borrowing, returning, reservations, ratings and late fees.

On top of the normal library screens, the app has tabs that show the course concepts live:
**Class Explorer** (inheritance, MRO, introspection, metaprogramming), **Bytecode Lab** (`dis`),
**Memory Lab** (Lab 4) and **Activity Log** (output of our decorators).

## Run it

Requirements: Python 3.10+ with Tkinter (included with Python on Windows/macOS;
on Linux: `sudo apt install python3-tk`). There are no other dependencies.

```bash
python main.py           # starts the app (creates demo data the first time)
python main.py --reset   # delete saved data and start again from the demo data
```

Data is saved to `library_data.json` when you close the window.

## Project structure

```
main.py                  entry point
models/
    items.py             LibraryItem + mixins + Book/Magazine/DVD/EBook/ReferenceBook
    members.py           Person -> Member -> StudentMember / Staff / Librarian / StudentAssistant
    loan.py              LoanRecord (uses __slots__)
core/
    decorators.py        log_action, time_it, require_text, class registry decorators
    functional.py        closures, lambdas, dispatch tables, map/filter/reduce
    library.py           Library class: all business rules (no GUI code)
    metaprog.py          type() class creation, monkey patching
    storage.py           JSON save/load + demo data
    memory_tools.py      Memory Lab experiments
    bytecode_tools.py    Bytecode Lab (dis, code objects, opcode explanations)
gui/
    app.py               main window, tabs, error handling
    library_tabs.py      Catalog, Members, Loans
    concept_tabs.py      Class Explorer, Bytecode Lab, Memory Lab, Activity Log
    widgets.py           shared widgets and dialogs
```

## Where each course concept is used

| Concept (section) | Where | What to show |
|---|---|---|
| **Single inheritance** (Lab 6) | `models/items.py`: `EBook(Book)`, `ReferenceBook(Book)`; `models/members.py`: `Member(Person)`, `Librarian(Staff)` | `EBook` overrides `loan_days()` and extends `describe()` with `super()` |
| **Multiple inheritance** (Lab 6) | `Book(LibraryItem, Borrowable, Reservable, Rateable)`, `DVD(LibraryItem, Borrowable, Rateable)` | Each mixin adds abilities: borrow, reserve, rate |
| **Diamond + MRO / C3** (Lab 6) | `ItemFeature` is the top of a diamond under the 3 mixins; `StudentAssistant(StudentMember, Staff)` is a diamond over `Member` | `Book.__mro__`; `features()` and `__init__` use cooperative `super()`, so each class runs **once**. See Class Explorer tab |
| **Polymorphism / overriding** (Lab 6) | `describe()`, `loan_days()`, `max_items()`; `ReferenceBook.borrow()` refuses | Catalog tab → select items of different types |
| **Duck typing** (Lab 6) | `Library.borrow/reserve/rate` use `hasattr(item, "borrow")`; `Describable` Protocol in `items.py` | Magazine has no `rate`, so rating it gives a clear error |
| **Introspection** (Lab 6) | `gui/concept_tabs.py: class_report()` uses `dir`, `getattr`, `vars`, `__mro__`, `__bases__`, `__subclasses__()`, `inspect.signature`; Add Item form is built from `cls.FIELDS` | Class Explorer tab, Catalog → Add item |
| **First-class functions** (Lab 5) | Functions stored in dicts (`SORT_KEYS`, `STATUS_FILTERS`, `fee_policies`, `REPORTS`), passed as arguments (`apply_filters`), returned (`text_matcher`) | Sort/Status dropdowns in Catalog |
| **Lambda** (Lab 5) | `core/functional.py` dispatch tables, `sorted(key=...)`, `map`/`filter`/`reduce` in `summarize()`, GUI callbacks | |
| **Closures / factory** (Lab 5) | `make_fee_calculator(rate, max_fee, grace)`; `make_counter()` with `nonlocal` (transaction ids) | Loans tab → return with "extra days late" → the fee depends on the member type |
| **Decorators** (Lab 5) | `@time_it`; `@log_action("Borrow")` (a **decorator factory**, 3 levels); `@require_text("title")` (validation); all use `functools.wraps` | Activity Log tab |
| **Class decorators** (Lab 5/7) | `@register_item_type`, `@register_member_type` (made by the closure `make_registry_decorator`) | Classes are looked up by name when loading JSON |
| **Callbacks** (Lab 5) | `Library.subscribe(callback)`: the GUI refreshes when the library changes | |
| **Metaprogramming** (Lab 7) | `core/metaprog.py`: `type(name, bases, dict)` creates new item classes at runtime; class-level monkey patching (Holiday mode); instance-level patching with `types.MethodType` (Staff pick) | Class Explorer tab → "Create class with type()"; Catalog → "Toggle staff pick" |
| **Memory management** (Lab 4) | `core/memory_tools.py`: `id`, `is` vs `==`, mutable vs immutable, shallow vs deep copy, pass-by-object-reference, `sys.getrefcount`, `__slots__` (`LoanRecord`), `gc.collect()` on a reference cycle | Memory Lab tab |
| **Bytecode** (lab "bytecode python coding") | `core/bytecode_tools.py`: `dis.dis`, `dis.get_instructions`, code object fields `co_consts`, `co_varnames`, `co_names`, … | Bytecode Lab tab: pick a function, or type **any** function |

## Team split (7 members)

Each member owns one part, can explain it, and can demo it in the app.

| # | Part | Files | Must be able to explain |
|---|---|---|---|
| 1 | Item model | `models/items.py` | single + multiple inheritance, mixins, diamond, MRO, cooperative `super()`, overriding |
| 2 | Member model + loan record | `models/members.py`, `models/loan.py` | `StudentAssistant` diamond & MRO, calling parents explicitly, `__slots__` |
| 3 | Decorators | `core/decorators.py` | decorator, decorator factory, `functools.wraps`, `*args/**kwargs`, class decorators |
| 4 | Functional parts + library rules | `core/functional.py`, `core/library.py` | closures, `nonlocal`, lambda, map/filter/reduce, dispatch tables, callbacks, duck typing |
| 5 | Metaprogramming + saving | `core/metaprog.py`, `core/storage.py` | `type()` with 3 arguments, monkey patching, `types.MethodType`, rebuilding objects from class names |
| 6 | GUI | `gui/app.py`, `gui/library_tabs.py`, `gui/widgets.py` | Tkinter widgets, event callbacks, forms built by introspection |
| 7 | Bytecode + Memory Labs | `core/bytecode_tools.py`, `core/memory_tools.py`, `gui/concept_tabs.py` | `dis` output line by line, code objects, refcount, gc, copy |

**Everyone** must read `EXAM_PREP.md`, because the professor will give a random function and ask for its bytecode.

## Demo script (≈3 minutes)

1. **Catalog**: search "python", sort by Rating, select an EBook → `describe()` + MRO.
2. **Catalog**: rate a Magazine → error (duck typing: Magazine has no `rate`).
3. **Loans**: borrow the Oxford Dictionary → refused (`ReferenceBook` overrides `borrow`).
4. **Loans**: return a book with 5 extra days late → fee from a closure; it differs for Student vs Member vs Staff.
5. **Class Explorer**: select `StudentAssistant` → diamond MRO; create a `Comic` class from `Book` with `type()`, then add a Comic in the Catalog.
6. **Class Explorer**: turn on Holiday mode → every loan period doubles (monkey patching).
7. **Bytecode Lab**: type any function → `dis` output plus an explanation of each opcode.
8. **Memory Lab**: shallow vs deep copy, `__slots__`, garbage collector.
9. **Activity Log**: show what `@log_action` and `@time_it` recorded.

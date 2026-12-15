# Library Manager

A Python **desktop application** (Tkinter) for managing a library: books, e-books, magazines,
DVDs and reference books, members, borrowing and returning, reservations, ratings and late fees.

The application is built to apply the main ideas of dynamic languages: single and multiple
inheritance, MRO, polymorphism, duck typing, decorators, lambdas, closures, first-class functions,
introspection, metaprogramming, memory management (`__slots__`) and bytecode inspection (`dis`).

## Running

Requirements: Python 3.10+ with Tkinter (included with Python on Windows and macOS;
on Linux: `sudo apt install python3-tk`). There are no other dependencies.

```bash
python main.py           # starts the app (creates sample data the first time)
python main.py --reset   # delete saved data and start again from the sample data
```

Data is saved to `library_data.json` when the window is closed.

## Tests

```bash
python -m unittest discover -s tests -v
```

93 automated tests cover every part: the class hierarchies and MRO, decorators, closures and lambdas,
the library rules and late fees, metaprogramming, saving and loading, the bytecode tools and the GUI
screens (the GUI tests are skipped when no display is available).

| File | Covers |
|---|---|
| `tests/test_models.py` | Parts 1–2: items, members, `LoanRecord` |
| `tests/test_core.py` | Parts 3–5: decorators, functional helpers, `Library` rules |
| `tests/test_meta_storage_bytecode.py` | Parts 6–7: `type()` categories, monkey patching, JSON, `dis` tools |
| `tests/test_gui.py` | Part 7: every screen, driven by code |

## Features

| Screen | What it does |
|---|---|
| **Catalog** | Search, filter by type and status, sort, add/remove items, rate, reserve, mark staff picks, add new categories |
| **Members** | Add/remove members of different types; each type has its own borrowing limit and late fee policy |
| **Loans** | Borrow and return items, holiday season (doubled loan periods), late fees, loan history |
| **Bytecode Inspector** | Shows the compiled bytecode (`dis`) of any code typed in |
| **Activity Log** | Every library operation and how long it took (recorded by decorators) |

## Project structure

```
main.py                  entry point
tests/                   automated tests (one file per group of parts)
models/
    items.py             LibraryItem, feature mixins, Book / Magazine / DVD / EBook / ReferenceBook
    members.py           Person, Member, StudentMember, Staff, Librarian, StudentAssistant
    loan.py              LoanRecord (uses __slots__)
core/
    decorators.py        log_action, time_it, require_text, class registry decorators
    functional.py        closures, lambdas, dispatch tables, map / filter / reduce
    library.py           Library class: all business rules (no GUI code)
    metaprog.py          new categories with type(), monkey patching
    storage.py           JSON save / load and sample data
    bytecode_tools.py    dis, code objects, opcode descriptions
gui/
    app.py               main window, tabs, error handling
    library_tabs.py      Catalog, Members, Loans screens
    tools_tabs.py        Bytecode Inspector, Activity Log screens
    widgets.py           shared widgets and dialogs
```

## Concepts applied

| Concept | Where | Example |
|---|---|---|
| Single inheritance | `models/items.py`, `models/members.py` | `EBook(Book)`, `ReferenceBook(Book)`, `Member(Person)`, `Librarian(Staff)` |
| Multiple inheritance (mixins) | `models/items.py` | `Book(LibraryItem, Borrowable, Reservable, Rateable)`, `DVD(LibraryItem, Borrowable, Rateable)` |
| Diamond inheritance + MRO (C3) | `models/items.py`, `models/members.py` | The three mixins share the base `ItemFeature`; `StudentAssistant(StudentMember, Staff)` shares `Member`. Cooperative `super()` runs each class once |
| Method overriding / polymorphism | `models/*.py` | `describe()`, `loan_days()`, `max_items()`; `ReferenceBook.borrow()` refuses to lend |
| Duck typing / Protocol | `core/library.py`, `models/items.py` | `hasattr(item, "rate")` before rating; `Describable` Protocol |
| Introspection | `gui/widgets.py`, `core/decorators.py` | The "Add item" form is built from each class's `FIELDS`; `inspect.signature` in `require_text` |
| First-class functions | `core/functional.py`, `core/library.py` | Functions stored in dictionaries (`SORT_KEYS`, `STATUS_FILTERS`, `fee_policies`), passed (`apply_filters`) and returned (`text_matcher`) |
| Lambda | `core/functional.py`, `gui/*` | Sort keys, filters, `map` / `filter` / `reduce` in `summarize()`, GUI callbacks |
| Closures | `core/functional.py` | `make_fee_calculator(rate, max_fee, grace_days)`; `make_counter()` with `nonlocal` |
| Decorators | `core/decorators.py`, `core/library.py` | `@time_it`, `@log_action("Borrow")` (decorator factory), `@require_text("title")`, all with `functools.wraps` |
| Class decorators | `core/decorators.py` | `@register_item_type` / `@register_member_type` fill registries used when loading data |
| Callbacks | `core/library.py`, `gui/app.py` | `library.subscribe(callback)` refreshes the screens after every change |
| Metaprogramming | `core/metaprog.py` | "New category" creates a class with `type(name, bases, dict)`; "Holiday season" patches `loan_days` on the classes; "Staff pick" patches one object with `types.MethodType` |
| Memory management | `models/loan.py` | `LoanRecord` uses `__slots__` (no per-object `__dict__`) |
| Bytecode | `core/bytecode_tools.py` | `dis.dis`, `dis.get_instructions`, code object fields (`co_consts`, `co_varnames`, `co_names`, ...) |

## Team responsibilities

| # | Member | Part | Files | Explains | Shows in the app |
|---|---|---|---|---|---|
| 1 | محمد ياسر زكي | Item model | `models/items.py` | Base class `LibraryItem`; mixins `Borrowable`, `Reservable`, `Rateable`; multiple inheritance in `Book`, `DVD`, `Magazine`; diamond on `ItemFeature`; `Book.__mro__`; cooperative `super().__init__(**kwargs)`; single inheritance in `EBook` / `ReferenceBook`; overriding `describe()` / `loan_days()` | Catalog: select a Book, an EBook and a DVD and compare the details and features |
| 2 | محمد صلاح محمد محمد | Member model + loan record | `models/members.py`, `models/loan.py` | `Person → Member → StudentMember / Staff → Librarian`; diamond `StudentAssistant(StudentMember, Staff)` and its MRO; calling both parents explicitly in `max_items()`; `__slots__` in `LoanRecord` | Members: compare the borrowing limits of a Student, Staff member and Student Assistant |
| 3 | أسامة محمد علي حسين | Decorators | `core/decorators.py` | Simple decorator `time_it`; decorator factory `log_action(label)` (3 levels); `require_text` validation with `inspect.signature`; `functools.wraps`; class decorators and registries | Activity Log: actions and timings; add an item with an empty title → validation error |
| 4 | زياد أحمد فتحي | Functions, lambdas, closures | `core/functional.py` | `make_fee_calculator` closure; `make_counter` with `nonlocal`; `SORT_KEYS` / `STATUS_FILTERS` lambda tables; `text_matcher` returns a lambda; `apply_filters` takes functions; `map` / `filter` / `reduce` | Catalog: search, sort and status filters; status bar statistics |
| 5 | عبدالرحمن مجاهد اسليم سالم | Library logic | `core/library.py` | Business rules for borrow / return / reserve / rate; duck typing with `hasattr`; dynamic dispatch (`item.borrow`, `item.loan_days`); `fee_for()` searches `type(member).__mro__`; callbacks with `subscribe` | Loans: borrow, return with extra days late, fees for different member types; reference book refusal |
| 6 | احمد يوسف أبوالوفا عطية | Metaprogramming + storage | `core/metaprog.py`, `core/storage.py` | `type(name, bases, dict)` for new categories; class-level monkey patching (holiday season); instance-level patching with `types.MethodType` (staff pick); rebuilding objects from class names when loading JSON | Catalog: "New category" → add an item of it; "Toggle staff pick"; Loans: "Holiday season" |
| 7 | يوسف خالد رضا حسين | GUI + Bytecode Inspector | `gui/*`, `core/bytecode_tools.py` | Tkinter structure (`Tk`, `Notebook`, `Treeview`, dialogs); forms built from `FIELDS`; error handling in `report_callback_exception`; `dis` output, code objects, reading opcodes | Bytecode Inspector: type a function and disassemble it |

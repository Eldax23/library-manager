"""The everyday library screens: Catalog, Members, Loans."""
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from core import metaprog
from core.decorators import ITEM_REGISTRY, MEMBER_REGISTRY
from core.functional import SORT_KEYS, STATUS_FILTERS
from gui.widgets import FormDialog, TypedFormDialog, make_text, make_tree, set_text


def item_status(library, item):
    if not item.CAN_LEAVE:
        return "Reference only"
    if getattr(item, "borrowed_by", None) is not None:
        member = library.members.get(item.borrowed_by)
        return f"Borrowed by {member.name if member else '?'} (due {item.due_date})"
    queue = getattr(item, "reservations", [])
    return f"Available, {len(queue)} reservation(s)" if queue else "Available"


def member_choices(library):
    return [f"{m.member_id} - {m.name} ({m.ROLE})" for m in library.members.values()]


def id_from_choice(choice):
    return int(choice.split(" - ")[0])


# =========================================================================== Catalog
class CatalogTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app
        self.library = app.library

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        self.search_var = tk.StringVar()
        self.kind_var = tk.StringVar(value="All")
        self.status_var = tk.StringVar(value="All")
        self.sort_var = tk.StringVar(value="Title")
        ttk.Label(bar, text="Search").pack(side="left")
        ttk.Entry(bar, textvariable=self.search_var, width=26).pack(side="left", padx=(4, 12))
        ttk.Label(bar, text="Type").pack(side="left")
        self.kind_combo = ttk.Combobox(bar, textvariable=self.kind_var, state="readonly", width=14)
        self.kind_combo.pack(side="left", padx=(4, 12))
        ttk.Label(bar, text="Status").pack(side="left")
        ttk.Combobox(bar, textvariable=self.status_var, values=list(STATUS_FILTERS),
                     state="readonly", width=14).pack(side="left", padx=(4, 12))
        ttk.Label(bar, text="Sort by").pack(side="left")
        ttk.Combobox(bar, textvariable=self.sort_var, values=list(SORT_KEYS),
                     state="readonly", width=14).pack(side="left", padx=4)
        for var in (self.search_var, self.kind_var, self.status_var, self.sort_var):
            var.trace_add("write", lambda *args: self.refresh())

        columns = [("id", "ID"), ("type", "Type"), ("title", "Title"), ("year", "Year"),
                   ("status", "Status"), ("rating", "Rating"), ("features", "Features (mixins)")]
        frame, self.tree = make_tree(self, columns, [45, 110, 290, 60, 260, 60, 230], height=14)
        frame.pack(fill="both", expand=True, pady=8)
        self.tree.bind("<<TreeviewSelect>>", lambda event: self.show_details())

        buttons = ttk.Frame(self)
        buttons.pack(fill="x")
        for text, command in (("Add item", self.add_item), ("Remove", self.remove_item),
                              ("Rate", self.rate_item), ("Reserve", self.reserve_item),
                              ("Toggle staff pick", self.toggle_staff_pick),
                              ("New category", self.new_category)):
            ttk.Button(buttons, text=text, command=command).pack(side="left", padx=(0, 6))

        details_frame, self.details = make_text(self, height=5)
        details_frame.pack(fill="x", pady=(8, 0))
        set_text(self.details, "Select an item to see its details.")

    def refresh(self):
        self.kind_combo.configure(values=["All", *ITEM_REGISTRY])
        selected = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        for item in self.library.find_items(self.search_var.get(), self.kind_var.get(),
                                            self.status_var.get(), self.sort_var.get()):
            rating = item.average_rating() if hasattr(item, "average_rating") else "-"
            features = ", ".join(getattr(item, "features", lambda: [])())
            title = ("* " if getattr(item, "staff_pick", False) else "") + item.title
            self.tree.insert("", "end", iid=str(item.item_id), values=(
                item.item_id, type(item).__name__, title, item.year,
                item_status(self.library, item), rating or "-", features))
        if selected and self.tree.exists(selected[0]):
            self.tree.selection_set(selected[0])

    def selected_item(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Select an item", "Please select an item in the list first.")
            return None
        return self.library.get_item(selection[0])

    def show_details(self):
        selection = self.tree.selection()
        if not selection:
            return
        item = self.library.get_item(selection[0])
        features = getattr(item, "features", lambda: [])()
        lines = [item.describe(),
                 f"Loan period: {item.loan_days()} days" if item.CAN_LEAVE else "Loan period: cannot be borrowed",
                 f"Status: {item_status(self.library, item)}",
                 f"Features: {', '.join(features) or '-'}"]
        queue = getattr(item, "reservations", [])
        if queue:
            names = [self.library.members[m].name for m in queue if m in self.library.members]
            lines.append(f"Reservation queue: {', '.join(names)}")
        set_text(self.details, "\n".join(lines))

    def add_item(self):
        result = TypedFormDialog(self, "Add item", ITEM_REGISTRY).show()
        if result:
            cls, values = result
            self.library.add_item(cls(**values))

    def remove_item(self):
        item = self.selected_item()
        if item and messagebox.askyesno("Remove", f"Remove '{item.title}'?"):
            self.library.remove_item(item.item_id)

    def rate_item(self):
        item = self.selected_item()
        if item:
            stars = simpledialog.askinteger("Rate", f"Stars for '{item.title}' (1-5):",
                                            minvalue=1, maxvalue=5, parent=self)
            if stars:
                self.library.rate(item.item_id, stars)

    def reserve_item(self):
        item = self.selected_item()
        if not item:
            return
        result = FormDialog(self, "Reserve", ["member"], {"member": member_choices(self.library)}).show()
        if result and result["member"]:
            self.library.reserve(item.item_id, id_from_choice(result["member"]))

    def toggle_staff_pick(self):
        item = self.selected_item()
        if not item:
            return
        if getattr(item, "staff_pick", False):
            metaprog.remove_staff_pick(item)
        else:
            metaprog.make_staff_pick(item)     # instance-level monkey patching
        self.app.refresh_all()
        self.show_details()

    def new_category(self):
        """Creates a new item class at runtime with type() (see core/metaprog.py)."""
        result = FormDialog(self, "New category", ["name", "based_on", "loan_days"],
                            {"based_on": list(ITEM_REGISTRY)}).show()
        if result:
            if not result["loan_days"].isdigit():
                raise ValueError("Loan days must be a whole number")
            new_cls = metaprog.create_item_type(result["name"], result["based_on"], result["loan_days"])
            self.app.refresh_all()
            messagebox.showinfo("New category", f"Category '{new_cls.__name__}' was added. "
                                                f"You can now add {new_cls.__name__} items.")


# =========================================================================== Members
class MembersTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app
        self.library = app.library
        columns = [("id", "ID"), ("role", "Role"), ("name", "Name"), ("email", "Email"),
                   ("extra", "University / Department"), ("borrowed", "Borrowed / Max")]
        frame, self.tree = make_tree(self, columns, [45, 140, 200, 220, 260, 110], height=12)
        frame.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda event: self.show_details())

        buttons = ttk.Frame(self)
        buttons.pack(fill="x", pady=8)
        ttk.Button(buttons, text="Add member", command=self.add_member).pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Remove", command=self.remove_member).pack(side="left")

        details_frame, self.details = make_text(self, height=9)
        details_frame.pack(fill="x")
        set_text(self.details, "Select a member to see their details.")

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for member in self.library.members.values():
            extra = " / ".join(filter(None, (getattr(member, "university", ""),
                                             getattr(member, "department", ""))))
            self.tree.insert("", "end", iid=str(member.member_id), values=(
                member.member_id, member.ROLE, member.name, member.email, extra,
                f"{len(member.borrowed_ids)} / {member.max_items()}"))

    def show_details(self):
        selection = self.tree.selection()
        if not selection:
            return
        member = self.library.get_member(selection[0])
        policy = self.library.fee_for(member)
        borrowed = [self.library.items[i].title for i in member.borrowed_ids if i in self.library.items]
        set_text(self.details, "\n".join([
            member.describe(),
            f"Borrowing limit: {member.max_items()} items",
            f"Late fee policy: {getattr(policy, 'description', 'free')}",
            f"Borrowed now: {', '.join(borrowed) or 'nothing'}",
        ]))

    def add_member(self):
        result = TypedFormDialog(self, "Add member", MEMBER_REGISTRY).show()
        if result:
            cls, values = result
            self.library.add_member(cls(**values))

    def remove_member(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Select a member", "Please select a member first.")
            return
        member = self.library.get_member(selection[0])
        if messagebox.askyesno("Remove", f"Remove {member.name}?"):
            self.library.remove_member(member.member_id)


# =========================================================================== Loans
class LoansTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app
        self.library = app.library

        borrow_box = ttk.LabelFrame(self, text="Borrow", padding=10)
        borrow_box.pack(fill="x")
        self.item_var = tk.StringVar()
        self.member_var = tk.StringVar()
        ttk.Label(borrow_box, text="Item").grid(row=0, column=0, sticky="w")
        self.item_combo = ttk.Combobox(borrow_box, textvariable=self.item_var, state="readonly", width=50)
        self.item_combo.grid(row=0, column=1, padx=6, pady=2)
        ttk.Label(borrow_box, text="Member").grid(row=1, column=0, sticky="w")
        self.member_combo = ttk.Combobox(borrow_box, textvariable=self.member_var, state="readonly", width=50)
        self.member_combo.grid(row=1, column=1, padx=6, pady=2)
        ttk.Button(borrow_box, text="Borrow", command=self.borrow).grid(row=0, column=2, rowspan=2, padx=6)
        self.holiday_var = tk.BooleanVar(value=metaprog.holiday_mode_enabled())
        ttk.Checkbutton(borrow_box, text="Holiday season (double loan periods)", variable=self.holiday_var,
                        command=self.toggle_holiday).grid(row=0, column=3, rowspan=2, padx=12)

        loans_box = ttk.LabelFrame(self, text="Currently borrowed", padding=10)
        loans_box.pack(fill="both", expand=True, pady=8)
        columns = [("id", "Item ID"), ("title", "Title"), ("member", "Member"), ("due", "Due date")]
        frame, self.loans_tree = make_tree(loans_box, columns, [70, 330, 220, 120], height=6)
        frame.pack(fill="both", expand=True)
        controls = ttk.Frame(loans_box)
        controls.pack(fill="x", pady=(6, 0))
        ttk.Label(controls, text="Extra days late:").pack(side="left")
        self.late_var = tk.IntVar(value=0)
        ttk.Spinbox(controls, from_=0, to=60, textvariable=self.late_var, width=5).pack(side="left", padx=6)
        ttk.Button(controls, text="Return selected", command=self.return_item).pack(side="left", padx=6)

        history_box = ttk.LabelFrame(self, text="History", padding=10)
        history_box.pack(fill="both", expand=True)
        columns = [("tx", "Tx"), ("item", "Item"), ("member", "Member"), ("borrowed", "Borrowed on"),
                   ("returned", "Returned on"), ("fee", "Fee (EGP)")]
        frame, self.history_tree = make_tree(history_box, columns, [50, 300, 200, 110, 110, 90], height=6)
        frame.pack(fill="both", expand=True)

    def refresh(self):
        # Reference books are listed too: the Library itself refuses them (ReferenceBook.borrow).
        available = [item for item in self.library.items.values() if getattr(item, "is_available", False)]
        self.item_combo.configure(values=[
            f"{i.item_id} - {i.title} ({type(i).__name__}, "
            + (f"{i.loan_days()} days)" if i.CAN_LEAVE else "reference only)")
            for i in available])
        self.member_combo.configure(values=member_choices(self.library))
        if self.item_var.get() not in self.item_combo.cget("values"):
            self.item_var.set("")

        self.loans_tree.delete(*self.loans_tree.get_children())
        for item in self.library.active_loans():
            member = self.library.members.get(item.borrowed_by)
            self.loans_tree.insert("", "end", iid=str(item.item_id), values=(
                item.item_id, item.title, member.name if member else "?", item.due_date))

        self.history_tree.delete(*self.history_tree.get_children())
        for record in reversed(self.library.history):
            item = self.library.items.get(record.item_id)
            member = self.library.members.get(record.member_id)
            self.history_tree.insert("", "end", values=(
                record.tx_id, item.title if item else f"#{record.item_id}",
                member.name if member else f"#{record.member_id}", record.borrowed_on,
                record.returned_on or "-", f"{record.fee:.2f}" if record.returned_on else "-"))

    def toggle_holiday(self):
        """Class-level monkey patching of loan_days() (see core/metaprog.py)."""
        if self.holiday_var.get():
            metaprog.enable_holiday_mode()
        else:
            metaprog.disable_holiday_mode()
        self.app.refresh_all()

    def borrow(self):
        if not self.item_var.get() or not self.member_var.get():
            messagebox.showinfo("Borrow", "Choose an item and a member first.")
            return
        record = self.library.borrow(id_from_choice(self.item_var.get()), id_from_choice(self.member_var.get()))
        item = self.library.items[record.item_id]
        messagebox.showinfo("Borrowed", f"'{item.title}' borrowed until {item.due_date}.")

    def return_item(self):
        selection = self.loans_tree.selection()
        if not selection:
            messagebox.showinfo("Return", "Select a borrowed item first.")
            return
        days_late, fee = self.library.return_item(int(selection[0]), self.late_var.get())
        messagebox.showinfo("Returned", f"Returned. Days late: {days_late}. Fee: {fee:.2f} EGP")

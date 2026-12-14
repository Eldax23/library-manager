"""
Library members.

Course concepts (Lab 6 - Object Models & Dynamic Dispatch):
    * SINGLE inheritance : Member(Person), StudentMember(Member), Staff(Member), Librarian(Staff)
    * MULTIPLE inheritance + DIAMOND : StudentAssistant(StudentMember, Staff)
            Person
              |
            Member
           /      \\
  StudentMember   Staff
           \\      /
        StudentAssistant
      MRO: StudentAssistant -> StudentMember -> Staff -> Member -> Person -> object
    * Polymorphism : max_items() / describe() differ per class.
    * Explicit parent call : StudentAssistant.max_items() calls both parents by name.
"""
from core.decorators import register_member_type, require_text


class Person:
    FIELDS = ("name", "email")
    ROLE = "Person"
    _next_id = 1

    @require_text("name")
    def __init__(self, name, email="", member_id=None, **kwargs):
        super().__init__(**kwargs)
        if member_id is None:
            member_id = Person._next_id
        Person._next_id = max(Person._next_id, int(member_id) + 1)
        self.member_id = int(member_id)
        self.name = str(name).strip()
        self.email = email

    def describe(self):
        return f"{self.ROLE} {self.name}"

    def max_items(self):
        return 0

    def to_dict(self):
        data = {"type": type(self).__name__, "member_id": self.member_id}
        data.update({field: getattr(self, field) for field in self.FIELDS})
        if hasattr(self, "borrowed_ids"):
            data["borrowed_ids"] = list(self.borrowed_ids)
        return data

    def __repr__(self):
        return f"{type(self).__name__}(id={self.member_id}, name={self.name!r})"


@register_member_type
class Member(Person):
    ROLE = "Member"

    def __init__(self, *, borrowed_ids=None, **kwargs):
        super().__init__(**kwargs)
        self.borrowed_ids = list(borrowed_ids or [])

    def max_items(self):
        return 3

    def can_borrow(self):
        return len(self.borrowed_ids) < self.max_items()


@register_member_type
class StudentMember(Member):
    FIELDS = Member.FIELDS + ("university",)
    ROLE = "Student"

    def __init__(self, *, university="", **kwargs):
        super().__init__(**kwargs)
        self.university = university

    def max_items(self):
        return 5

    def describe(self):
        return f"{super().describe()} from {self.university or 'unknown university'}"


@register_member_type
class Staff(Member):
    FIELDS = Member.FIELDS + ("department",)
    ROLE = "Staff"

    def __init__(self, *, department="", **kwargs):
        super().__init__(**kwargs)
        self.department = department

    def max_items(self):
        return 10

    def describe(self):
        return f"{super().describe()} ({self.department or 'no department'})"


@register_member_type
class Librarian(Staff):
    ROLE = "Librarian"

    def max_items(self):
        return 15

    def describe(self):
        return f"{super().describe()} - can manage the catalog"


@register_member_type
class StudentAssistant(StudentMember, Staff):
    FIELDS = Person.FIELDS + ("university", "department")
    ROLE = "Student Assistant"

    def max_items(self):
        # The MRO alone would pick StudentMember.max_items (5).
        # Here we call BOTH parents explicitly and keep the bigger limit.
        return max(StudentMember.max_items(self), Staff.max_items(self))

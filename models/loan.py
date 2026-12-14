"""
Loan history record.

Course concept (Lab 4 - Memory Management):
    __slots__ removes the per-object __dict__, so thousands of LoanRecord objects
    use less memory. The Memory Lab tab compares it with a normal class.
"""


class LoanRecord:
    __slots__ = ("tx_id", "item_id", "member_id", "borrowed_on", "returned_on", "fee")

    def __init__(self, tx_id, item_id, member_id, borrowed_on, returned_on=None, fee=0.0):
        self.tx_id = tx_id
        self.item_id = item_id
        self.member_id = member_id
        self.borrowed_on = borrowed_on
        self.returned_on = returned_on
        self.fee = fee

    def to_dict(self):
        return {name: getattr(self, name) for name in self.__slots__}

    def __repr__(self):
        return f"LoanRecord(tx={self.tx_id}, item={self.item_id}, member={self.member_id})"

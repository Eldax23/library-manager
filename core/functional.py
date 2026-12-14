"""
Functional helpers.

Course concepts (Lab 5 - First-Class Functions, Closures & Decorators):
    * make_fee_calculator -> function FACTORY / closure (like multiply_by(2) in the lab)
    * make_counter        -> closure with `nonlocal` state (like create_counter() in the lab)
    * SORT_KEYS / STATUS_FILTERS -> dispatch tables of lambdas (like `operations = {"add": lambda ...}`)
    * text_matcher        -> function that RETURNS a lambda (higher-order function)
    * apply_filters       -> function that RECEIVES functions (higher-order function)
    * summarize           -> map / filter / reduce with lambdas
"""
from functools import reduce


def make_fee_calculator(rate_per_day, max_fee, grace_days=0):
    """Returns a NEW function that remembers rate_per_day, max_fee and grace_days (closure)."""
    def calculate(days_late):
        chargeable_days = max(0, days_late - grace_days)
        return min(chargeable_days * rate_per_day, max_fee)

    # Functions are objects -> we can attach attributes to them.
    calculate.description = (f"{rate_per_day} EGP/day after {grace_days} grace day(s), "
                             f"max {max_fee} EGP")
    return calculate


def make_counter(start=1):
    """Each call of the returned function gives the next number (state kept in the closure)."""
    count = start - 1

    def next_value():
        nonlocal count
        count += 1
        return count
    return next_value


# Dispatch table: sort option name -> key function (lambda)
SORT_KEYS = {
    "Title": lambda item: item.title.lower(),
    "Year (newest)": lambda item: -item.year,
    "Year (oldest)": lambda item: item.year,
    "Type": lambda item: (type(item).__name__, item.title.lower()),
    "Rating": lambda item: -item.average_rating() if hasattr(item, "average_rating") else 0,
}

# Dispatch table: status filter name -> predicate (lambda)
STATUS_FILTERS = {
    "All": lambda item: True,
    "Available": lambda item: item.CAN_LEAVE and getattr(item, "is_available", False),
    "Borrowed": lambda item: getattr(item, "borrowed_by", None) is not None,
    "Reserved": lambda item: len(getattr(item, "reservations", [])) > 0,
    "Reference only": lambda item: not item.CAN_LEAVE,
}


def text_matcher(text):
    """Higher-order function: builds and returns a predicate for the search box."""
    text = text.strip().lower()
    return lambda item: text in item.search_text()


def apply_filters(items, *predicates):
    """Higher-order function: keeps the items that pass ALL predicates."""
    return [item for item in items if all(predicate(item) for predicate in predicates)]


def summarize(items, history):
    """Statistics using map / filter / reduce + lambdas."""
    items = list(items)
    ratings = list(filter(lambda r: r > 0,
                          map(lambda i: i.average_rating() if hasattr(i, "average_rating") else 0,
                              items)))
    total_fees = reduce(lambda total, record: total + (record.fee or 0), history, 0.0)
    return {
        "items": len(items),
        "borrowed": len(list(filter(STATUS_FILTERS["Borrowed"], items))),
        "average_rating": round(sum(ratings) / len(ratings), 2) if ratings else 0.0,
        "total_fees": total_fees,
    }

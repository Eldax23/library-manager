"""
Decorators used across the project.

Course concepts (Lab 5 - First-Class Functions, Closures & Decorators,
                 Lab 7 - Metaprogramming / timing decorator):
    * log_action(label)      -> configurable decorator FACTORY (3 levels, like @repeat(num_times=3))
    * time_it                -> timing decorator using time.perf_counter()
    * require_text(*names)   -> validation decorator that uses inspect.signature (introspection)
    * make_registry_decorator-> returns a CLASS decorator (closure over a dict)
    * functools.wraps        -> keeps __name__ / __doc__ of the original function
"""
import functools
import inspect
import time

ACTION_LOG = []      # filled by @log_action  -> shown in the "Activity Log" tab
CALL_STATS = {}      # filled by @time_it     -> {qualified name: [number of calls, total seconds]}

ITEM_REGISTRY = {}   # class name -> item class   (filled by @register_item_type)
MEMBER_REGISTRY = {} # class name -> member class (filled by @register_member_type)


def log_action(label):
    """Decorator factory: @log_action("Borrow") writes every call (and failure) to ACTION_LOG."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            stamp = time.strftime("%H:%M:%S")
            try:
                result = func(*args, **kwargs)
            except Exception as error:
                ACTION_LOG.append(f"{stamp}  FAILED  {label}: {error}")
                raise
            ACTION_LOG.append(f"{stamp}  OK      {label}")
            return result
        return wrapper
    return decorator


def time_it(func):
    """Measures how long each call takes (same idea as the Lab 7 timing decorator)."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - start
            stats = CALL_STATS.setdefault(func.__qualname__, [0, 0.0])
            stats[0] += 1
            stats[1] += elapsed
    return wrapper


def require_text(*param_names):
    """Raises ValueError if any of the named string parameters is empty.

    inspect.signature(func).bind(...) maps the real call arguments to parameter
    names, so it works no matter if the caller used positional or keyword arguments.
    """
    def decorator(func):
        signature = inspect.signature(func)

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            bound = signature.bind(*args, **kwargs)
            bound.apply_defaults()
            for name in param_names:
                value = bound.arguments.get(name)
                if value is None or not str(value).strip():
                    raise ValueError(f"'{name}' must not be empty")
            return func(*args, **kwargs)
        return wrapper
    return decorator


def make_registry_decorator(registry):
    """Returns a class decorator that remembers every class it decorates in `registry`."""
    def register(cls):
        registry[cls.__name__] = cls
        return cls
    return register


register_item_type = make_registry_decorator(ITEM_REGISTRY)
register_member_type = make_registry_decorator(MEMBER_REGISTRY)

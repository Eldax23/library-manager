"""
Bytecode Lab - practice for the exam question "show me the bytecode of this function".

Uses the `dis` module exactly like the "bytecode python coding" lab:
    dis.dis(func)               -> human readable disassembly
    dis.get_instructions(func)  -> Instruction objects (opname, argval, offset, ...)
    func.__code__               -> code object (co_consts, co_varnames, co_names, ...)
"""
import dis
import inspect
import io
import sys
import types

from core import functional
from core.library import Library
from models import items, members


# ---------------------------------------------------------------- functions from the lab
def sample_function(x, y):
    total = x + y
    if total > 10:
        return total * 2
    else:
        return total - 2


def fact(n):
    res = 1
    for i in range(1, n + 1):
        res *= i
    return res


def project_functions():
    fee_calculator = functional.make_fee_calculator(1.0, 20.0)
    return {
        "sample_function (from the lab)": sample_function,
        "fact (from the lab)": fact,
        "Library.borrow (decorated)": Library.borrow,
        "Library.return_item (decorated)": Library.return_item,
        "Library.fee_for (loop over MRO)": Library.fee_for,
        "make_fee_calculator (closure factory)": functional.make_fee_calculator,
        "fee calculator (the inner closure)": fee_calculator,
        "make_counter (nonlocal)": functional.make_counter,
        "SORT_KEYS['Title'] (lambda)": functional.SORT_KEYS["Title"],
        "text_matcher (returns a lambda)": functional.text_matcher,
        "Book.__init__ (super() call)": items.Book.__init__,
        "Book.describe (f-string + super())": items.Book.describe,
        "Rateable.average_rating": items.Rateable.average_rating,
        "StudentAssistant.max_items": members.StudentAssistant.max_items,
    }


EXAMPLE_SOURCE = '''def average(numbers):
    total = 0
    for n in numbers:
        total += n
    return total / len(numbers)
'''

# Short explanations of the opcodes you will meet most (Python 3.11 - 3.14).
OPCODE_HELP = {
    "RESUME": "start of the function (bookkeeping, does nothing visible)",
    "NOP": "does nothing",
    "NOT_TAKEN": "marks a branch that was not taken (3.14, for monitoring)",
    "CACHE": "space used by the adaptive interpreter",
    "LOAD_CONST": "push a constant (from co_consts) onto the stack",
    "LOAD_SMALL_INT": "push a small integer constant (3.14)",
    "RETURN_CONST": "return a constant (3.12-3.13)",
    "LOAD_FAST": "push a local variable / argument onto the stack",
    "LOAD_FAST_BORROW": "push a local variable (3.14, without extra reference counting)",
    "LOAD_FAST_LOAD_FAST": "push two local variables at once",
    "LOAD_FAST_BORROW_LOAD_FAST_BORROW": "push two local variables at once (3.14)",
    "LOAD_FAST_CHECK": "push a local variable, checking that it was assigned",
    "LOAD_FAST_AND_CLEAR": "save a local (used by comprehensions)",
    "STORE_FAST": "pop the top of the stack into a local variable",
    "STORE_FAST_STORE_FAST": "store into two local variables",
    "STORE_FAST_LOAD_FAST": "store a local then load another local",
    "DELETE_FAST": "delete a local variable (del x)",
    "LOAD_GLOBAL": "push a global or built-in name (e.g. len, range, print)",
    "LOAD_NAME": "push a name (module level code)",
    "STORE_NAME": "store a name (module level code)",
    "LOAD_ATTR": "get an attribute: obj.name (also used to load methods)",
    "STORE_ATTR": "set an attribute: obj.name = value",
    "LOAD_SUPER_ATTR": "super().something",
    "LOAD_DEREF": "load a variable from a closure cell (enclosing function)",
    "STORE_DEREF": "store into a closure cell (nonlocal)",
    "MAKE_CELL": "create a cell for a variable used by an inner function",
    "COPY_FREE_VARS": "copy the closure variables into the inner function's frame",
    "LOAD_CLOSURE": "push a cell to build a closure",
    "MAKE_FUNCTION": "create a function object (nested def or lambda)",
    "SET_FUNCTION_ATTRIBUTE": "attach defaults / closure / annotations to a new function",
    "BINARY_OP": "binary operator: + - * / // % ** and +=, *=, ... (3.14: also subscript [])",
    "BINARY_SUBSCR": "subscript: obj[key]",
    "STORE_SUBSCR": "obj[key] = value",
    "BINARY_SLICE": "obj[a:b]",
    "UNARY_NEGATIVE": "-x",
    "UNARY_NOT": "not x",
    "TO_BOOL": "convert top of stack to True/False (before a jump)",
    "COMPARE_OP": "comparison: < <= == != > >=",
    "IS_OP": "is / is not",
    "CONTAINS_OP": "in / not in",
    "POP_JUMP_IF_FALSE": "pop value, jump if it is false (if / while)",
    "POP_JUMP_IF_TRUE": "pop value, jump if it is true",
    "POP_JUMP_IF_NONE": "pop value, jump if it is None",
    "POP_JUMP_IF_NOT_NONE": "pop value, jump if it is not None",
    "JUMP_FORWARD": "jump forward (skip the else part)",
    "JUMP_BACKWARD": "jump back to the start of a loop",
    "JUMP_BACKWARD_NO_INTERRUPT": "jump back (used in some generators)",
    "GET_ITER": "iter(x) - prepare a for loop",
    "FOR_ITER": "next item of the loop, or jump to the end when finished",
    "END_FOR": "end of a for loop",
    "POP_ITER": "remove the iterator after a loop (3.14)",
    "PUSH_NULL": "push NULL before a call (calling convention)",
    "CALL": "call a function with N positional arguments",
    "CALL_KW": "call a function with keyword arguments",
    "CALL_FUNCTION_EX": "call with *args / **kwargs",
    "CALL_INTRINSIC_1": "call an internal helper",
    "PRECALL": "prepare a call (3.11)",
    "KW_NAMES": "names of keyword arguments for the next call (3.11-3.12)",
    "RETURN_VALUE": "return the top of the stack to the caller",
    "POP_TOP": "throw away the top of the stack",
    "COPY": "duplicate an item on the stack",
    "SWAP": "swap two items on the stack",
    "BUILD_LIST": "build a list from N stack items",
    "BUILD_TUPLE": "build a tuple from N stack items",
    "BUILD_MAP": "build a dict",
    "BUILD_SET": "build a set",
    "BUILD_STRING": "join N strings (f-strings)",
    "FORMAT_SIMPLE": "format a value inside an f-string",
    "FORMAT_WITH_SPEC": "format a value with a spec, e.g. {x:.2f}",
    "CONVERT_VALUE": "!r / !s / !a inside an f-string",
    "LIST_APPEND": "append to a list (list comprehension)",
    "LIST_EXTEND": "extend a list",
    "UNPACK_SEQUENCE": "a, b = ... (unpack into N values)",
    "RETURN_GENERATOR": "create a generator object",
    "YIELD_VALUE": "yield a value",
    "RAISE_VARARGS": "raise an exception",
    "PUSH_EXC_INFO": "start of an except block",
    "CHECK_EXC_MATCH": "does the exception match the except clause?",
    "POP_EXCEPT": "end of an except block",
    "RERAISE": "re-raise the current exception",
    "LOAD_BUILD_CLASS": "start building a class (class statement)",
    "EXTENDED_ARG": "argument is too big for one byte, extend it",
    "LOAD_COMMON_CONSTANT": "push a common constant such as AssertionError (3.14)",
}


def _code_of(target):
    """Accepts a function, a (decorated) method or a code object and returns the code object."""
    if isinstance(target, types.CodeType):
        return target
    return inspect.unwrap(target).__code__      # unwrap: skip decorator wrappers (__wrapped__)


def disassemble(target):
    buffer = io.StringIO()
    dis.dis(_code_of(target), file=buffer)
    return buffer.getvalue()


def code_details(target):
    code = _code_of(target)
    lines = [
        f"Function name        : {code.co_name}",
        f"Arguments (count)    : {code.co_argcount}",
        f"co_varnames (locals) : {code.co_varnames}",
        f"co_names (globals/attributes) : {code.co_names}",
        f"co_consts (constants): {code.co_consts}",
        f"co_freevars (from enclosing function) : {code.co_freevars}",
        f"co_cellvars (used by inner functions) : {code.co_cellvars}",
        f"co_nlocals           : {code.co_nlocals}",
        f"co_stacksize (max stack depth)        : {code.co_stacksize}",
    ]
    return "\n".join(lines)


def opcode_explanations(target):
    seen = []
    for instruction in dis.get_instructions(_code_of(target)):
        if instruction.opname not in seen:
            seen.append(instruction.opname)
    width = max(len(name) for name in seen) if seen else 0
    return "\n".join(f"{name:<{width}}  {OPCODE_HELP.get(name, '(look it up: docs.python.org/3/library/dis.html)')}"
                     for name in seen)


def full_report(target, title=None):
    code = _code_of(target)
    wrapped = not isinstance(target, types.CodeType) and inspect.unwrap(target) is not target
    header = [
        f"=== {title or code.co_name} ===",
        f"Python {sys.version.split()[0]}  (bytecode is different in other Python versions!)",
    ]
    if wrapped:
        header.append("Note: this function is decorated - showing the ORIGINAL function "
                      "(inspect.unwrap follows __wrapped__ set by functools.wraps).")
    return "\n".join(header + [
        "",
        "--- dis.dis() ---",
        disassemble(code),
        "--- Code object details ---",
        code_details(code),
        "",
        "--- Opcodes used, explained ---",
        opcode_explanations(code),
    ])


def compile_source(source):
    """Compiles user code WITHOUT running it and returns {name: code object} of every function in it.

    The module code object's co_consts contains the code objects of the functions defined in it.
    """
    module_code = compile(source, "<your code>", "exec")
    found = {}

    def collect(code, prefix=""):
        for const in code.co_consts:
            if isinstance(const, types.CodeType):
                name = prefix + const.co_name
                found[name] = const
                collect(const, name + ".")
    collect(module_code)
    if not found:
        found["<module>"] = module_code
    return found

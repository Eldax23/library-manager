# Exam Prep — Bytecode (`dis`) & Understanding Questions

The professor said: *"I'll give you any random function, you produce its bytecode and explain
the output."* This file teaches you to do that by hand and with the app (**Bytecode Lab** tab).

> ⚠️ Bytecode is **different in every Python version**. Everything below is real output from
> **Python 3.14**. On 3.11/3.12/3.13 you will see small differences (see the table at the end).
> Always check with `python --version`, and say the version during the exam.

## 1. How to get the bytecode

```python
import dis

def add(a, b):
    return a + b

dis.dis(add)                       # print the disassembly

for ins in dis.Bytecode(add):      # or loop over the instructions
    print(ins.offset, ins.opname, ins.argval)

code = add.__code__                # the code object
code.co_varnames   # ('a', 'b')    local variable names (arguments first)
code.co_consts     # constants used in the function
code.co_names      # global / attribute names (e.g. 'print', 'range')
code.co_argcount   # 2
code.co_nlocals    # 2
code.co_stacksize  # maximum stack depth needed
```

## 2. How to read one line

```
  3           LOAD_FAST_BORROW_LOAD_FAST_BORROW 1 (a, b)
  ^           ^                                 ^  ^
  source      opcode name                       arg (decoded meaning in brackets)
  line number
```

`L1:`, `L2:` are **labels** (jump targets). `(to L1)` means "jump to that label".

**The core idea:** Python's virtual machine is a **stack machine**.
`LOAD_*` pushes values onto the stack, operations pop their inputs and push the result,
`STORE_*` pops into a variable, and `RETURN_VALUE` pops and returns.

## 3. Worked examples (Python 3.14 output)

### 3.1 Simple addition
```python
def add(a, b):
    return a + b
```
```
  2           RESUME                   0
  3           LOAD_FAST_BORROW_LOAD_FAST_BORROW 1 (a, b)
              BINARY_OP                0 (+)
              RETURN_VALUE
```
- `RESUME`: start of the function (internal bookkeeping).
- Push `a` and `b` onto the stack (one combined instruction since 3.13).
- `BINARY_OP (+)` pops both, pushes `a + b`.
- `RETURN_VALUE` returns the top of the stack.

### 3.2 if / else (`sample_function` from the lab)
```python
def sample_function(x, y):
    total = x + y
    if total > 10:
        return total * 2
    else:
        return total - 2
```
```
  5           LOAD_FAST_BORROW_LOAD_FAST_BORROW 1 (x, y)
              BINARY_OP                0 (+)
              STORE_FAST               2 (total)        # total = x + y
  6           LOAD_FAST_BORROW         2 (total)
              LOAD_SMALL_INT          10
              COMPARE_OP             148 (bool(>))      # total > 10
              POP_JUMP_IF_FALSE       10 (to L1)        # if False -> go to else
              NOT_TAKEN
  7           LOAD_FAST_BORROW         2 (total)
              LOAD_SMALL_INT           2
              BINARY_OP                5 (*)
              RETURN_VALUE                              # return total * 2
  9   L1:     LOAD_FAST_BORROW         2 (total)
              LOAD_SMALL_INT           2
              BINARY_OP               10 (-)
              RETURN_VALUE                              # return total - 2
```
Explain: the `if` becomes **COMPARE_OP + POP_JUMP_IF_FALSE**. If the condition is false, it jumps
to label `L1` (the else part). There is no instruction for `else` itself; it is just the jump target.
`co_varnames = ('x', 'y', 'total')`.

### 3.3 for loop (`fact` from the lab)
```python
def fact(n):
    res = 1
    for i in range(1, n + 1):
        res *= i
    return res
```
```
 11           LOAD_SMALL_INT           1
              STORE_FAST               1 (res)          # res = 1
 12           LOAD_GLOBAL              1 (range + NULL) # range is a built-in -> LOAD_GLOBAL
              LOAD_SMALL_INT           1
              LOAD_FAST_BORROW         0 (n)
              LOAD_SMALL_INT           1
              BINARY_OP                0 (+)            # n + 1
              CALL                     2                # range(1, n+1): 2 arguments
              GET_ITER                                  # iter(range(...))
      L1:     FOR_ITER                11 (to L2)        # next value, or jump to L2 when finished
              STORE_FAST               2 (i)
 13           LOAD_FAST_BORROW_LOAD_FAST_BORROW 18 (res, i)
              BINARY_OP               18 (*=)           # res *= i
              STORE_FAST               1 (res)
              JUMP_BACKWARD           13 (to L1)        # back to the top of the loop
 12   L2:     END_FOR
              POP_ITER
 14           LOAD_FAST_BORROW         1 (res)
              RETURN_VALUE
```
Explain: a `for` loop is **GET_ITER → FOR_ITER → body → JUMP_BACKWARD**. When the iterator is
exhausted, `FOR_ITER` jumps out to `L2`. `res *= i` is `BINARY_OP (*=)` followed by a store.

### 3.4 while loop
```python
def countdown(n):
    while n > 0:
        n -= 1
    return n
```
```
 22   L1:     LOAD_FAST_BORROW         0 (n)
              LOAD_SMALL_INT           0
              COMPARE_OP             148 (bool(>))
              POP_JUMP_IF_FALSE       12 (to L2)        # condition false -> leave loop
              NOT_TAKEN
 23           LOAD_FAST_BORROW         0 (n)
              LOAD_SMALL_INT           1
              BINARY_OP               23 (-=)
              STORE_FAST               0 (n)
              JUMP_BACKWARD           18 (to L1)        # check the condition again
 24   L2:     LOAD_FAST_BORROW         0 (n)
              RETURN_VALUE
```

### 3.5 Calling a function, implicit `return None`
```python
def greet(name):
    print("Hello", name)
```
```
 16           LOAD_GLOBAL              1 (print + NULL)
              LOAD_CONST               0 ('Hello')
              LOAD_FAST_BORROW         0 (name)
              CALL                     2                # print("Hello", name)
              POP_TOP                                   # throw away print's result (None)
              LOAD_CONST               1 (None)
              RETURN_VALUE                              # every function returns None by default
```

### 3.6 Closure + lambda
```python
def make_multiplier(n):
    return lambda x: x * n
```
```
  --           MAKE_CELL                0 (n)           # n is used by an inner function -> cell
  18           LOAD_FAST_BORROW         0 (n)
               BUILD_TUPLE              1               # tuple of closure cells
               LOAD_CONST               0 (<code object <lambda> ...>)
               MAKE_FUNCTION                            # create the lambda function object
               SET_FUNCTION_ATTRIBUTE   8 (closure)     # attach the closure
               RETURN_VALUE

Disassembly of <code object <lambda> ...>:
  --           COPY_FREE_VARS           1
  18           LOAD_FAST_BORROW         0 (x)
               LOAD_DEREF               1 (n)           # n comes from the ENCLOSING function
               BINARY_OP                5 (*)
               RETURN_VALUE
```
Explain: the lambda is compiled **separately** (its own code object stored in `co_consts`).
`n` is a *cell variable* of the outer function (`co_cellvars = ('n',)`) and a *free variable*
of the lambda (`co_freevars = ('n',)`), so it is read with `LOAD_DEREF`, not `LOAD_FAST`.

### 3.7 List comprehension
```python
def squares(nums):
    return [x * x for x in nums]
```
Key lines: `BUILD_LIST 0` (empty list) → `FOR_ITER` → `x * x` → `LIST_APPEND` → `JUMP_BACKWARD`.
Since 3.12 comprehensions are **inlined** (no separate function). You will also see
`LOAD_FAST_AND_CLEAR`/`SWAP` and an `ExceptionTable`, which save and restore the variable `x`.

## 4. Opcode cheat-sheet

| Opcode | Meaning |
|---|---|
| `RESUME` | function start (bookkeeping) |
| `LOAD_FAST` / `LOAD_FAST_BORROW` | push a local variable / argument |
| `LOAD_FAST_LOAD_FAST` (`_BORROW` in 3.14) | push two locals at once |
| `STORE_FAST` | pop into a local variable |
| `LOAD_CONST` | push a constant from `co_consts` |
| `LOAD_SMALL_INT` | push a small int (3.14) |
| `LOAD_GLOBAL` | push a global/built-in (`print`, `len`, `range`) — "+ NULL" is part of the call convention |
| `LOAD_ATTR` | `obj.attr` (also methods: `obj.method`) |
| `STORE_ATTR` | `obj.attr = value` |
| `LOAD_DEREF` / `STORE_DEREF` | read/write a closure variable (`nonlocal`) |
| `BINARY_OP` | `+ - * / // % **` and `+= -= *=` … (the number is the operator id) |
| `BINARY_SUBSCR` | `obj[key]` (3.14 uses `BINARY_OP` with `[]`) |
| `COMPARE_OP` | `< <= == != > >=` (`bool(...)` means the result is used as a condition) |
| `IS_OP` / `CONTAINS_OP` | `is` / `in` |
| `POP_JUMP_IF_FALSE` / `_TRUE` | conditional jump (if / while / and / or) |
| `JUMP_FORWARD` / `JUMP_BACKWARD` | unconditional jump (skip else / repeat loop) |
| `GET_ITER`, `FOR_ITER`, `END_FOR`, `POP_ITER` | for loop machinery |
| `CALL n` | call with n positional arguments (`CALL_KW` if keywords used) |
| `POP_TOP` | discard top of stack (unused result) |
| `RETURN_VALUE` | return top of stack |
| `RETURN_CONST` | return a constant (3.12–3.13) |
| `MAKE_FUNCTION` | create a function (nested `def` or `lambda`) |
| `BUILD_LIST/TUPLE/MAP` | build a list / tuple / dict |
| `BUILD_STRING`, `FORMAT_SIMPLE` | f-strings |
| `RAISE_VARARGS` | `raise` |
| `NOT_TAKEN` | marker for branch monitoring (3.14), does nothing |

## 5. Version differences (if the lab PC has another Python)

| You see in 3.14 | 3.11 / 3.12 shows |
|---|---|
| `LOAD_FAST_BORROW` | `LOAD_FAST` |
| `LOAD_FAST_LOAD_FAST` (3.13+) | two separate `LOAD_FAST` |
| `LOAD_SMALL_INT 10` | `LOAD_CONST 1 (10)` |
| `BINARY_OP ... ([])` | `BINARY_SUBSCR` |
| `LOAD_CONST None` + `RETURN_VALUE` | `RETURN_CONST 0 (None)` (3.12, 3.13) |
| `CALL` | `PRECALL` + `CALL` (3.11) |
| — | 3.10 and older: `BINARY_ADD`, `CALL_FUNCTION`, `POP_JUMP_IF_FALSE` with offsets |

The **ideas** are the same in every version: load → operate → store/return, with jumps for if/loops.

## 6. Exam routine (say it in this order)

1. "Each line number on the left is the source line the instructions come from."
2. Walk through the stack: *load a, load b, add them, store into total …*
3. Point out **jumps**: "this POP_JUMP_IF_FALSE is the if; if false it goes to L1 = the else part."
4. Point out **where names come from**: `LOAD_FAST` = local/argument, `LOAD_GLOBAL` = global/built-in,
   `LOAD_DEREF` = closure, `LOAD_ATTR` = attribute.
5. Mention the code object: `co_varnames`, `co_consts`, `co_names`.

## 7. Likely understanding questions (short answers)

- **Why does `Book.__mro__` list `ItemFeature` only once?** C3 linearization puts a shared base after all of its subclasses, and each class appears once. Cooperative `super()` calls follow that order.
- **What's the difference between `super()` and calling `Parent.method(self)`?** `super()` follows the MRO of the *object's* class, so with multiple inheritance it may call a sibling. A direct call always calls that exact class (we do this in `StudentAssistant.max_items`).
- **Why `functools.wraps`?** Without it the decorated function's `__name__`/`__doc__` become `wrapper`. `wraps` also sets `__wrapped__`, which `inspect.unwrap` uses in our Bytecode Lab.
- **What is a closure?** An inner function that remembers variables of the enclosing function after it has returned (`make_fee_calculator`). They are stored in `func.__closure__` cells.
- **Decorator vs decorator factory?** A decorator takes a function. A factory takes arguments (`log_action("Borrow")`) and *returns* a decorator, so there are 3 nested levels.
- **What does `type("Comic", (Book,), {...})` do?** It creates a class at runtime. A `class` statement is just syntax for calling `type`.
- **Monkey patching?** Replacing attributes/methods at runtime. Holiday mode replaces `loan_days` on classes. Staff pick replaces `describe` on one object with `types.MethodType`.
- **`is` vs `==`?** `is` checks identity (same `id`). `==` calls `__eq__` (our items compare `item_id`).
- **Shallow vs deep copy?** `copy.copy` copies the outer object but shares inner lists. `deepcopy` copies everything recursively.
- **Why `__slots__`?** No per-instance `__dict__`, so less memory and no adding new attributes by accident.
- **When is an object freed?** When its reference count reaches 0. Objects in reference cycles are freed by the cyclic garbage collector (`gc.collect()`).
- **Is Python compiled or interpreted?** Both. Source is compiled to bytecode (cached in `__pycache__/*.pyc`), and the bytecode is executed by the Python virtual machine.

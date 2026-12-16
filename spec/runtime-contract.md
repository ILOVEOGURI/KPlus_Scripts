# Kraft+ Runtime Contract

This file defines the language behavior shared by the Python and Java
runtimes. `KraftPlus.ebnf` is the authoritative grammar. A runtime must not
silently reinterpret valid syntax with different results.

## Values and types

Kraft+ is dynamically typed. Annotations in declarations, parameters, class
fields, and return arrows are descriptive hints; version 0.3 does not enforce
them. Recognized type spellings include `Int`, `int`, `i32`, `i64`, `u32`,
`u64`, `usize`, `char`, `rune`, `byte`, `short`, `long`, `size_t`, `auto`,
`Float`, `float`, `f32`, `f64`, `double`, `decimal`, `String`, `string`,
`str`, `Bool`, `bool`, `Void`, and `void`.

The common value kinds are whole numbers, decimal numbers, text, booleans,
lists, maps, functions, classes, and class instances. Lists are ordered and
zero-indexed; negative indexes count from the end. Map keys must be hashable
scalar values. A missing list/map index is an error. Both implementations
must preserve map insertion order.
Lists provide `append(value)`, `remove(value)`, `pop([index])`, and `clear()`.
Maps provide `get(key[, default])`, `keys()`, `values()`, and `clear()`.

Whole-number arithmetic is exact until division or an operation involving a
decimal number. `/` returns a decimal number. `%` follows Python modulo
semantics, so the result has the divisor's sign. Division by zero and invalid
operator/value combinations are Kraft+ errors, not backend tracebacks.

In conditions, false, zero, empty text, empty lists, empty maps, and no-value
are false-like; other values are true-like. `and` and `or` short-circuit and
return a boolean. Comparisons are left-associative. String `+` joins two
strings; it does not automatically convert numbers to text. `say`/`print`
display multiple values with one space between them and a newline afterward.
Boolean display is `True` or `False` in both runtimes.

## Scope, functions, and classes

Each environment can read and assign names from its parent. `let` creates a
name in the current environment; assignment updates the nearest environment
already containing that name. `if`, `while`, and each `for` iteration execute
their bodies in child environments. Functions capture the environment where
they were defined and require exactly their declared number of arguments.

`return` exits the current function. `break` and `continue` control the
nearest active loop only; using them outside a loop is an error. `new C(...)`
creates a class instance. Field defaults run when the instance is created;
the optional `init` method then runs with `this` and `self` bound to it.
Annotations do not imply inheritance, privacy, ownership, or static types.

## Shared standard-library contract

The portable console/runtime layer consists of:

- `say`, `print`, `ask`, and `scan`
- `len`, `range`, `toInt`, `toFloat`, and `toText`
- `abs`, `min`, `max`, `round`, `sqrt`, `sin`, `cos`, `floor`, `ceil`, `PI`
- `randomInt`, `randomChoice`, `sum`, `sorted`, and `contains`
- `keys`, `values`, `join`, `split`, `upper`, `lower`, `trim`, and `replace`
- `Console.WriteLine` and `fmt.Println` as output aliases

Each runtime's compatibility tests define the exact supported argument shapes
and output. Random-number values are not compared between runtimes; only
their range and type are.

## Runtime-specific integrations

Tkinter form calls (`uiWindow`, `uiLabel`, `uiSetText`, `uiButton`, `uiRun`)
and the Windows video helpers (`uiChooseVideo`, `playVideo`) are Python-runtime
integrations. Pygame calls (`gameWindow`, `gameLoop`, `gameClear`, `gameRect`,
`gameCircle`, `gameText`, keyboard/mouse queries, `gameDelta`, and `gameQuit`)
are also Python-runtime integrations requiring the optional Pygame package.
The Java runtime reports a clear unsupported-feature error for these calls.
They remain available unchanged in Python; GUI behavior is not faked by the
Java backend.

## Runtime selection and automatic mode

Python is the default and `--runtime python` selects it explicitly.
`--runtime java` selects the JVM interpreter for the portable subset.
`--runtime auto` currently selects Python because complete per-file
compatibility analysis has not been implemented. Auto mode must not guess
based only on file extension, installed runtimes, or a partial token scan.

## Parallel task semantics

`parallel` is an expression containing independent calls to named Kraft+
functions:

```kraft
let results = parallel {
    task calculateScores(input)
    task processData(input)
}
```

The expression returns a list in source order, even when tasks finish in a
different order. Each task receives an isolated snapshot of its arguments;
the worker also receives copies of serializable top-level values as they are
at the time `parallel` is evaluated. There is no shared mutable state, and
global changes made by a task are not merged back into the parent.
Inputs/results must be serializable scalar, list, or map values. Each worker
loads top-level functions/classes from the source file and uses the captured
global-value snapshot; other top-level statements are not run again in
workers. All tasks finish before return. If tasks fail, errors are reported
with task positions in source order. Tasks cannot use interactive input or
GUI calls. Console output is captured and emitted in source order after all
tasks succeed.

Python uses isolated processes because threads do not provide general
multicore execution for CPU-bound Python code; Java uses an executor. Both
must obey the same isolation, ordering, serialization, and exception rules.
The process/JVM startup and serialization overhead can outweigh the
parallelism benefit for small tasks.

## Parser implementation decision

The two runtimes currently require independent host-language parsers to read
`.kraft` files without depending on the other runtime. To keep them aligned,
both parsers implement the single grammar in `KraftPlus.ebnf`, and every
portable fixture must run on both. Replacing these implementations with
generated parsers is a later option; it should be considered only if it
reduces drift without adding a disproportionate toolchain dependency.

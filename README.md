# Kraft+

![Kraft+ logo](Kraft_Plus_Runtime/assets/kraftplus-logo.png)

Kraft+ is a small interpreted language prototype for learning programming.
It mixes readable beginner syntax with familiar ideas from Python, Java, C,
C++, C#, Go, Lua, and Rust. It is one language with a Python runtime and an
early Java/JVM runtime for the portable console-language subset.

## Features

- Python-like readability
- Beginner-friendly `say` and `ask` commands
- Lists, maps, indexing, and membership checks
- `for` and `while` loops with `break` and `continue`
- `elif` branches and shorthand updates such as `score += 1`
- Number/text conversion and common math helpers
- Text, list, map, and random-choice helpers
- Optional Pygame game windows with drawing, keyboard, mouse, and frame-time input
- Tkinter windows with labels and buttons
- Java-like class layout
- C++-style type annotations
- Go-style `:=` declarations and `fmt.Println`
- Rust-style `let mut` spelling and primitive type names
- C#-style `Console.WriteLine`
- Python, Lua, and C-family comment styles
- Console input with `scan()`
- Python runtime as the default, with Tkinter and optional Pygame integrations
- Experimental Java runtime for shared language features, using a JDK 17+
- Isolated `parallel { task function(...) }` execution across worker processes/threads
- Runtime selection from the command line

These are Kraft+ language conveniences inspired by other languages, not full
compatibility with those languages or their compilers.

Kraft+ is released under the MIT License. See [LICENSE](LICENSE).

For a step-by-step introduction, examples, and an explanation of how the
interpreter works, see [KraftPlus_Guide.txt](KraftPlus_Guide.txt).

## Example

```kraft
let x: Int = 10
let y: Int = 15

func add(a: Int, b: Int) -> Int {
    return a + b
}

class Person {
    name: String

    func greet() -> Void {
        print("Hello, " + name)
    }
}

let p = new Person()
p.name = "Alice"
p.greet()
print(add(x, y))
```

## More familiar syntax

Kraft+ accepts several alternative spellings while keeping its own interpreter:

```kraft
# Python-style comment
// C-family line comment
-- Lua-style line comment
/* C-family block comment */

let mut score: i32 = 0
var name: String = scan("Your name: ")
points := 10

print("Hello, " + name)
fmt.Println("Go-inspired output")
Console.WriteLine("C#-inspired output")
```

## Examples: easiest to hardest

The examples folder contains five core programs in learning order:

1. `01_hello.kraft` - print messages with `say`.
2. `02_name_greeter.kraft` - ask for text and use a variable.
3. `03_quiz.kraft` - convert a typed number and make a choice.
4. `04_shopping_list.kraft` - use a list and a `for` loop.
5. `05_number_guess.kraft` - combine random numbers, input, decisions, and a loop.

Bonus GUI example: `06_pygame_drawing.kraft` lets you draw with the keyboard
and mouse. Pygame is optional; install it only if you want to run the game:

```powershell
python -m pip install -r requirements-game.txt
python Kraft_Plus_Runtime\kraft_plus.py examples\06_pygame_drawing.kraft
```

Run a console example from the project folder. For example:

```powershell
python Kraft_Plus_Runtime\kraft_plus.py examples\01_hello.kraft
```

### Choose an execution runtime

Python is the default and remains the runtime for Tkinter and Pygame programs:

```powershell
python Kraft_Plus_Runtime\kraft_plus.py examples\01_hello.kraft
python Kraft_Plus_Runtime\kraft_plus.py --runtime python examples\01_hello.kraft
```

The Java runtime needs a JDK 17 or newer (`java` and `javac` on `PATH`). It
compiles its interpreter on first use and caches the classes in the user's
Kraft+ cache directory:

```powershell
python Kraft_Plus_Runtime\kraft_plus.py --runtime java examples\01_hello.kraft
```

`--runtime auto` currently selects Python because complete feature-based
compatibility detection is not available yet. The Java runtime supports the
shared console/core subset; Tkinter, video, and Pygame helpers are Python-only
and return an explicit error on Java. See [spec/runtime-contract.md](spec/runtime-contract.md)
and [spec/KraftPlus.ebnf](spec/KraftPlus.ebnf) for the shared contract.

Independent calculations can run with `parallel` on both backends. Python
uses separate worker processes for CPU-bound tasks; Java uses JVM worker
threads. Tasks receive isolated copies of their arguments and return results
in source order. The worker startup cost can exceed the benefit for small
tasks. See the `parallel` example in [KraftPlus_Guide.txt](KraftPlus_Guide.txt)
for the restrictions and full behavior.

## Run

Edit `examples\Blank.kraft` to write your own script. From the project folder, run it with:

```powershell
python Kraft_Plus_Runtime\kraft_plus.py
```

Use `scan()` to read text typed into the terminal. You can optionally pass a prompt:

```kraft
let name: String = scan("What is your name? ")
print("Hello, " + name + "!")
```

You can run any Kraft+ script by passing its file path:

```bash
python Kraft_Plus_Runtime\kraft_plus.py examples\05_number_guess.kraft
```

Kraft+ includes simple form helpers backed by Tkinter and game-window helpers
backed by optional Pygame. See `KraftPlus_Guide.txt` for examples and the full
list of drawing and input commands.

## Run the tests

The tests use only the standard library unless optional Pygame is installed.
The portable-core fixture also runs under Java when a JDK 17+ is available.
The Pygame drawing test uses Pygame's headless display driver:

```powershell
python -m unittest discover -s tests -v
```

## Benchmark both runtimes

The optional benchmark runner compares arithmetic, function calls, list/map
operations, recursion, CPU-heavy loops, and `parallel` tasks. It checks that
each workload prints the same result on both backends and reports median
wall time, sampled process-tree peak memory, and CPU time as a percentage of
one logical core. Java compilation is warmed before measurements; runtime
startup is included. Results depend on the machine and workload.

```powershell
python -m pip install -r requirements-benchmark.txt
python benchmarks\run_benchmarks.py --repetitions 3
```

New scripts can use the `.kraft` extension, for example:

```bash
python Kraft_Plus_Runtime\kraft_plus.py MyScript.kraft
```

## Run `.kraft` files by double-clicking (Windows)

Register the `.kraft` file type once from the project folder:

```powershell
python Kraft_Plus_Runtime\setup_kraft.py install
```

After that, double-click a `.kraft` file in File Explorer to run it with this Kraft+ interpreter. A console window opens for terminal input and output; after the program finishes or reports a Kraft+ error, it waits for you to press Enter before closing. A script that creates a window can open its own UI too. To remove the association and restore the previous `.kraft` handler if one was registered, run:

```powershell
python Kraft_Plus_Runtime\setup_kraft.py uninstall
```

The installer uses `Kraft_Plus_Runtime\assets\kraftplus.ico` as the `.kraft` file icon.

## Build the Windows setup executable

From the project folder, run:

```powershell
python -m pip install pyinstaller
python build_installer.py
```

The setup program is created at `dist\KraftPlusSetup.exe`. Run it and choose an installation folder; it installs `KraftPlus.exe`, `Kraft_Plus_Runtime`, and `examples`, then registers `.kraft` files for your Windows account. Using `--runtime java` from the installed launcher additionally requires a JDK 17+ on the computer running it.

To include the optional Pygame game support in the packaged launcher, install
its dependency before building:

```powershell
python -m pip install -r requirements-game.txt
python build_installer.py
```

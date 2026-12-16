import contextlib
import importlib.util
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "Kraft_Plus_Runtime"
sys.path.insert(0, str(RUNTIME))
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import kraft_plus


def has_jdk_17():
    javac = shutil.which("javac")
    if javac is None or shutil.which("java") is None:
        return False
    result = subprocess.run([javac, "-version"], text=True, capture_output=True, check=False)
    match = re.search(r"javac (?:1\.)?(\d+)", result.stdout + result.stderr)
    return match is not None and int(match.group(1)) >= 17


HAS_JDK_17 = has_jdk_17()


class KraftPlusTests(unittest.TestCase):
    def run_source(self, source, answers=()):
        output = io.StringIO()
        with patch("builtins.input", side_effect=list(answers)), contextlib.redirect_stdout(output):
            program = kraft_plus.Parser(kraft_plus.Lexer(source).tokenize()).parse()
            kraft_plus.Interpreter().execute_program(program)
        return output.getvalue()

    def test_elif_compound_assignment_and_collections(self):
        source = """
let score = 2
score += 3
score *= 2
let values = [1, 2]
values[0] += 4
if score < 0 {
    say "negative"
} elif score == 10 {
    say "ten"
} else {
    say "other"
}
say sum(values), join(sorted(split("pear,apple", ",")), " / ")
"""
        self.assertEqual(self.run_source(source), "ten\n7 apple / pear\n")

    def test_else_if_and_compound_index_target_runs_once(self):
        source = """
let values = [10]
let indexCalls = 0
func firstIndex() -> Int {
    indexCalls += 1
    return 0
}
values[firstIndex()] += 5
if false {
    say "wrong"
}
else if values[0] == 15 {
    say "right"
} else {
    say "wrong"
}
say values[0], indexCalls
"""
        self.assertEqual(self.run_source(source), "right\n15 1\n")

    def test_text_math_and_random_helpers(self):
        source = """
say upper(trim("  kraft+  "))
say sqrt(9), round(PI, 2), floor(2.8), ceil(2.1)
say randomChoice(["only"])
"""
        self.assertEqual(
            self.run_source(source),
            "KRAFT+\n3.0 3.14 2 3\nonly\n",
        )

    def test_division_by_zero_has_kraft_error(self):
        with self.assertRaisesRegex(kraft_plus.KraftError, "divide by zero"):
            self.run_source("say 4 / 0\n")

    def test_pygame_dependency_error_is_actionable(self):
        with patch.dict(sys.modules, {"pygame": None}):
            with self.assertRaisesRegex(kraft_plus.KraftError, "pip install pygame-ce"):
                self.run_source('let game = gameWindow("test", 20, 20)\n')

    def test_all_examples_parse(self):
        for example in sorted((ROOT / "examples").glob("*.kraft")):
            with self.subTest(example=example.name):
                source = example.read_text(encoding="utf-8-sig")
                kraft_plus.Parser(kraft_plus.Lexer(source).tokenize()).parse()

    @unittest.skipUnless(HAS_JDK_17, "JDK 17+ is not installed")
    def test_java_runtime_matches_portable_core_fixture(self):
        fixture = ROOT / "tests" / "fixtures" / "portable_core.kraft"
        source = fixture.read_text(encoding="utf-8")
        expected = self.run_source(source)
        result = subprocess.run(
            [sys.executable, str(RUNTIME / "kraft_plus.py"), "--runtime", "java", str(fixture)],
            stdin=subprocess.DEVNULL,
            env={**os.environ, "KRAFT_NO_PAUSE": "1"},
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout, expected)

    @unittest.skipUnless(HAS_JDK_17, "JDK 17+ is not installed")
    def test_java_matches_beginner_examples_one_through_four(self):
        examples = (
            ("01_hello.kraft", ""),
            ("02_name_greeter.kraft", "Mia\n"),
            ("03_quiz.kraft", "42\n"),
            ("04_shopping_list.kraft", ""),
        )
        for filename, answers in examples:
            with self.subTest(example=filename):
                script = ROOT / "examples" / filename
                outputs = []
                for runtime in ("python", "java"):
                    result = subprocess.run(
                        [sys.executable, str(RUNTIME / "kraft_plus.py"), "--runtime", runtime, str(script)],
                        input=answers,
                        env={**os.environ, "KRAFT_NO_PAUSE": "1"},
                        text=True,
                        capture_output=True,
                        check=False,
                    )
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    outputs.append(result.stdout)
                self.assertEqual(outputs[0], outputs[1])

    def test_auto_runtime_uses_python(self):
        fixture = ROOT / "tests" / "fixtures" / "portable_core.kraft"
        expected = self.run_source(fixture.read_text(encoding="utf-8"))
        result = subprocess.run(
            [sys.executable, str(RUNTIME / "kraft_plus.py"), "--runtime", "auto", str(fixture)],
            stdin=subprocess.DEVNULL,
            env={**os.environ, "KRAFT_NO_PAUSE": "1"},
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout, expected)

    def test_python_parallel_tasks_use_isolated_processes_and_ordered_results(self):
        fixture = ROOT / "tests" / "fixtures" / "parallel_tasks.kraft"
        runtimes = ["python"]
        if HAS_JDK_17:
            runtimes.append("java")
        for runtime in runtimes:
            with self.subTest(runtime=runtime):
                result = subprocess.run(
                    [sys.executable, str(RUNTIME / "kraft_plus.py"), "--runtime", runtime, str(fixture)],
                    env={**os.environ, "KRAFT_NO_PAUSE": "1"},
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(
                    result.stdout,
                    "worker value 2\nworker value 2\nparent value 1\n[9, 25, 2, 2]\n",
                )

    @unittest.skipUnless(HAS_JDK_17, "JDK 17+ is not installed")
    def test_java_and_python_share_console_input_and_errors(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            script = Path(temporary_directory) / "portable_input.kraft"
            script.write_text('let name = ask "Name? "\nsay "Hello", name\n', encoding="utf-8")
            outputs = []
            for runtime in ("python", "java"):
                result = subprocess.run(
                    [sys.executable, str(RUNTIME / "kraft_plus.py"), "--runtime", runtime, str(script)],
                    input="Mira\n",
                    env={**os.environ, "KRAFT_NO_PAUSE": "1"},
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                outputs.append(result.stdout)
            self.assertEqual(outputs[0], outputs[1])
            self.assertEqual(outputs[0], "Name? Hello Mira\n")

            script.write_text("say 4 / 0\n", encoding="utf-8")
            failures = []
            for runtime in ("python", "java"):
                result = subprocess.run(
                    [sys.executable, str(RUNTIME / "kraft_plus.py"), "--runtime", runtime, str(script)],
                    env={**os.environ, "KRAFT_NO_PAUSE": "1"},
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 1)
                failures.append(result.stdout)
            self.assertEqual(failures[0], failures[1])

            script.write_text('let game = gameWindow("not supported", 10, 10)\n', encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(RUNTIME / "kraft_plus.py"), "--runtime", "java", str(script)],
                env={**os.environ, "KRAFT_NO_PAUSE": "1"},
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("only available in the Python runtime", result.stdout)

    def test_parallel_task_failures_are_reported_in_source_order(self):
        if not HAS_JDK_17:
            self.skipTest("JDK 17+ is not installed")
        with tempfile.TemporaryDirectory() as temporary_directory:
            script = Path(temporary_directory) / "parallel_error.kraft"
            script.write_text(
                "func divide(value: Int) -> Int { return 12 / value }\n"
                "let results = parallel {\n"
                "    task divide(0)\n"
                "    task divide(0)\n"
                "}\n",
                encoding="utf-8",
            )
            failures = []
            for runtime in ("python", "java"):
                result = subprocess.run(
                    [sys.executable, str(RUNTIME / "kraft_plus.py"), "--runtime", runtime, str(script)],
                    env={**os.environ, "KRAFT_NO_PAUSE": "1"},
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 1)
                failures.append(result.stdout)
            self.assertEqual(failures[0], failures[1])
            self.assertIn("task 1:", failures[0])
            self.assertIn("task 2:", failures[0])

    @unittest.skipUnless(importlib.util.find_spec("pygame"), "optional Pygame package is not installed")
    def test_pygame_draw_loop_can_close_cleanly(self):
        source = """
let window = gameWindow("Kraft+ test", 120, 80)
func frame() {
    gameClear(window, "white")
    gameRect(window, 2, 2, 20, 20, [20, 40, 60])
    gameCircle(window, 40, 40, 10, "red")
    gameText(window, "test", 4, 50, 16, "black")
    gameQuit(window)
}
gameLoop(window, frame, 60)
say "game closed"
"""
        self.assertEqual(self.run_source(source), "game closed\n")


if __name__ == "__main__":
    unittest.main()

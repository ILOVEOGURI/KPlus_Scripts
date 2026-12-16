from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
RUNTIME_DIR = PROJECT_DIR / "Kraft_Plus_Runtime"
EXAMPLES_DIR = PROJECT_DIR / "examples"
ICON_PATH = RUNTIME_DIR / "assets" / "kraftplus.ico"
DIST_DIR = PROJECT_DIR / "dist"
BUILD_DIR = PROJECT_DIR / "build"


def run_pyinstaller(arguments: list[str]) -> None:
    subprocess.run([sys.executable, "-m", "PyInstaller", *arguments], cwd=PROJECT_DIR, check=True)


def main() -> None:
    if sys.platform != "win32":
        raise OSError("Kraft+ setup executables must be built on Windows.")
    if not RUNTIME_DIR.is_dir() or not EXAMPLES_DIR.is_dir() or not ICON_PATH.is_file():
        raise FileNotFoundError("Expected Kraft_Plus_Runtime, examples, and the Kraft+ icon in the project folder.")

    DIST_DIR.mkdir(exist_ok=True)
    launcher = DIST_DIR / "KraftPlus.exe"
    if launcher.exists():
        launcher.unlink()

    java_runtime_data = str(RUNTIME_DIR / "JavaRuntime") + ";Kraft_Plus_Runtime/JavaRuntime"
    run_pyinstaller([
        "--noconfirm",
        "--clean",
        "--onefile",
        "--console",
        "--name",
        "KraftPlus",
        "--icon",
        str(ICON_PATH),
        "--add-data",
        java_runtime_data,
        str(RUNTIME_DIR / "kraft_plus.py"),
    ])

    setup_exe = DIST_DIR / "KraftPlusSetup.exe"
    if setup_exe.exists():
        setup_exe.unlink()

    runtime_data = str(RUNTIME_DIR) + ";Kraft_Plus_Runtime"
    examples_data = str(EXAMPLES_DIR) + ";examples"
    launcher_data = str(launcher) + ";."
    run_pyinstaller([
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "KraftPlusSetup",
        "--icon",
        str(ICON_PATH),
        "--add-data",
        runtime_data,
        "--add-data",
        examples_data,
        "--add-binary",
        launcher_data,
        str(PROJECT_DIR / "setup_wizard.py"),
    ])

    print(f"Created installer: {setup_exe}")


if __name__ == "__main__":
    main()

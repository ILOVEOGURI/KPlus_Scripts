from __future__ import annotations

import ctypes
import os
import shutil
import sys
import traceback
import winreg
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import tkinter as tk


EXTENSION_KEY = r"Software\Classes\.kraft"
PROGRAM_KEY = r"Software\Classes\KraftPlus.Script"
ICON_KEY = PROGRAM_KEY + r"\DefaultIcon"
BACKUP_KEY = r"Software\KraftPlus\FileAssociationBackup"


def payload_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def default_install_dir() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        raise OSError("Windows LOCALAPPDATA is not available.")
    return Path(local_app_data) / "Programs" / "KraftPlus"


def registry_default(key_path: str) -> str | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_QUERY_VALUE) as key:
            value, _ = winreg.QueryValueEx(key, "")
            return value
    except FileNotFoundError:
        return None


def register_kraft_files(install_dir: Path) -> None:
    extension_key = EXTENSION_KEY
    program_key = PROGRAM_KEY
    icon_key = ICON_KEY
    backup_key = BACKUP_KEY
    current_association = registry_default(extension_key)
    current_icon = registry_default(icon_key)

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, backup_key) as backup:
        try:
            winreg.QueryValueEx(backup, "HasPreviousAssociation")
        except FileNotFoundError:
            winreg.SetValueEx(
                backup, "HasPreviousAssociation", 0, winreg.REG_DWORD, int(current_association is not None)
            )
            if current_association is not None:
                winreg.SetValueEx(backup, "PreviousAssociation", 0, winreg.REG_SZ, current_association)
        try:
            winreg.QueryValueEx(backup, "HasPreviousIcon")
        except FileNotFoundError:
            winreg.SetValueEx(backup, "HasPreviousIcon", 0, winreg.REG_DWORD, int(current_icon is not None))
            if current_icon is not None:
                winreg.SetValueEx(backup, "PreviousIcon", 0, winreg.REG_SZ, current_icon)

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, extension_key) as extension:
        winreg.SetValueEx(extension, "", 0, winreg.REG_SZ, "KraftPlus.Script")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, program_key) as program:
        winreg.SetValueEx(program, "", 0, winreg.REG_SZ, "Kraft+ source script")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, icon_key) as icon:
        winreg.SetValueEx(icon, "", 0, winreg.REG_SZ, f'"{install_dir / "Kraft_Plus_Runtime" / "assets" / "kraftplus.ico"}",0')
    command_key = program_key + r"\shell\open\command"
    command = f'"{install_dir / "KraftPlus.exe"}" "%1"'
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, command_key) as handler:
        winreg.SetValueEx(handler, "", 0, winreg.REG_SZ, command)
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)


def install(install_dir: Path) -> None:
    payload = payload_root()
    runtime_source = payload / "Kraft_Plus_Runtime"
    examples_source = payload / "examples"
    launcher_source = payload / "KraftPlus.exe"
    for required in (runtime_source, examples_source, launcher_source):
        if not required.exists():
            raise FileNotFoundError(f"Installer payload is missing: {required}")

    install_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(runtime_source, install_dir / "Kraft_Plus_Runtime", dirs_exist_ok=True)
    shutil.copytree(examples_source, install_dir / "examples", dirs_exist_ok=True)
    shutil.copy2(launcher_source, install_dir / "KraftPlus.exe")
    register_kraft_files(install_dir)


def main() -> None:
    root = tk.Tk()
    root.title("Install Kraft+")
    root.resizable(False, False)
    root.geometry("520x255")

    folder_text = tk.StringVar(value=str(default_install_dir()))
    status_text = tk.StringVar(value="Installs the runtime, examples, and double-click support for .kraft files.")

    frame = ttk.Frame(root, padding=20)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Install Kraft+", font=("Segoe UI", 17, "bold")).pack(anchor="w")
    ttk.Label(
        frame,
        text="Choose where to install the Kraft+ runtime and examples. This setup applies only to your Windows account.",
        wraplength=475,
    ).pack(anchor="w", pady=(8, 14))

    row = ttk.Frame(frame)
    row.pack(fill="x")
    ttk.Entry(row, textvariable=folder_text).pack(side="left", fill="x", expand=True, padx=(0, 8))

    def browse() -> None:
        selected = filedialog.askdirectory(
            parent=root,
            title="Choose Kraft+ install folder",
            initialdir=folder_text.get(),
            mustexist=False,
        )
        if selected:
            folder_text.set(selected)

    ttk.Button(row, text="Browse...", command=browse).pack(side="right")
    ttk.Label(frame, textvariable=status_text, wraplength=475).pack(anchor="w", pady=14)

    def do_install() -> None:
        target = Path(folder_text.get()).expanduser()
        if not target.is_absolute():
            messagebox.showerror("Invalid folder", "Enter an absolute folder path.", parent=root)
            return
        try:
            install(target)
        except (OSError, PermissionError, winreg.error) as error:
            status_text.set("Installation failed.")
            messagebox.showerror("Kraft+ installation failed", str(error), parent=root)
            return
        messagebox.showinfo(
            "Kraft+ installed",
            "Kraft+ was installed successfully. Double-click any .kraft file to run it.",
            parent=root,
        )
        root.destroy()

    ttk.Button(frame, text="Install Kraft+", command=do_install).pack(anchor="e")
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise

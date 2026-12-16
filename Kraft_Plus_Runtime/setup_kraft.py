from __future__ import annotations

import argparse
import ctypes
import sys
import winreg
from pathlib import Path


EXTENSION_KEY = r"Software\Classes\.kraft"
PROGRAM_KEY = r"Software\Classes\KraftPlus.Script"
ICON_KEY = PROGRAM_KEY + r"\DefaultIcon"
BACKUP_KEY = r"Software\KraftPlus\FileAssociationBackup"


def _default_value(root, key_path: str) -> str | None:
    try:
        with winreg.OpenKey(root, key_path, 0, winreg.KEY_QUERY_VALUE) as key:
            value, _ = winreg.QueryValueEx(key, "")
            return value
    except FileNotFoundError:
        return None


def _delete_tree(root, key_path: str) -> None:
    try:
        with winreg.OpenKey(root, key_path, 0, winreg.KEY_READ) as key:
            subkeys, _, _ = winreg.QueryInfoKey(key)
            child_names = [winreg.EnumKey(key, index) for index in range(subkeys)]
    except FileNotFoundError:
        return
    for child_name in child_names:
        _delete_tree(root, key_path + "\\" + child_name)
    winreg.DeleteKey(root, key_path)


def _delete_if_empty(root, key_path: str) -> None:
    try:
        with winreg.OpenKey(root, key_path, 0, winreg.KEY_READ) as key:
            subkeys, values, _ = winreg.QueryInfoKey(key)
            if subkeys or values:
                return
    except FileNotFoundError:
        return
    winreg.DeleteKey(root, key_path)


def _refresh_file_associations() -> None:
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)


def install() -> None:
    if sys.platform != "win32":
        raise OSError("Kraft+ double-click file associations can only be installed on Windows.")

    project_dir = Path(__file__).resolve().parent
    interpreter = project_dir / "kraft_plus.py"
    icon = project_dir / "assets" / "kraftplus.ico"
    python_exe = Path(sys.executable).resolve()
    if not interpreter.is_file():
        raise FileNotFoundError(f"Kraft+ interpreter not found: {interpreter}")
    if not icon.is_file():
        raise FileNotFoundError(f"Kraft+ file icon not found: {icon}")

    current_association = _default_value(winreg.HKEY_CURRENT_USER, EXTENSION_KEY)
    current_icon = _default_value(winreg.HKEY_CURRENT_USER, ICON_KEY)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, BACKUP_KEY) as backup:
        try:
            winreg.QueryValueEx(backup, "HasPreviousAssociation")
        except FileNotFoundError:
            winreg.SetValueEx(backup, "HasPreviousAssociation", 0, winreg.REG_DWORD, int(current_association is not None))
            if current_association is not None:
                winreg.SetValueEx(backup, "PreviousAssociation", 0, winreg.REG_SZ, current_association)
        try:
            winreg.QueryValueEx(backup, "HasPreviousIcon")
        except FileNotFoundError:
            winreg.SetValueEx(backup, "HasPreviousIcon", 0, winreg.REG_DWORD, int(current_icon is not None))
            if current_icon is not None:
                winreg.SetValueEx(backup, "PreviousIcon", 0, winreg.REG_SZ, current_icon)

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, EXTENSION_KEY) as extension:
        winreg.SetValueEx(extension, "", 0, winreg.REG_SZ, "KraftPlus.Script")

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, PROGRAM_KEY) as program:
        winreg.SetValueEx(program, "", 0, winreg.REG_SZ, "Kraft+ source script")

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, ICON_KEY) as icon_key:
        winreg.SetValueEx(icon_key, "", 0, winreg.REG_SZ, f'"{icon}",0')

    command_key = PROGRAM_KEY + r"\shell\open\command"
    installed_launcher = project_dir.parent / "KraftPlus.exe"
    if installed_launcher.is_file():
        command = f'"{installed_launcher}" "%1"'
    else:
        command = f'"{python_exe}" "{interpreter}" "%1"'
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, command_key) as handler:
        winreg.SetValueEx(handler, "", 0, winreg.REG_SZ, command)

    _refresh_file_associations()
    print("Kraft+ scripts are now registered to run when you double-click .kraft files.")
    print(f'To undo this, run: python "{Path(__file__).resolve()}" uninstall')
    print("Command:", command)
    print("Icon:", icon)


def uninstall() -> None:
    if sys.platform != "win32":
        raise OSError("Kraft+ file associations can only be changed on Windows.")

    if _default_value(winreg.HKEY_CURRENT_USER, EXTENSION_KEY) == "KraftPlus.Script":
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, EXTENSION_KEY, 0, winreg.KEY_SET_VALUE) as extension:
                winreg.DeleteValue(extension, "")
        except FileNotFoundError:
            pass

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, BACKUP_KEY, 0, winreg.KEY_QUERY_VALUE) as backup:
                had_previous, _ = winreg.QueryValueEx(backup, "HasPreviousAssociation")
                if had_previous:
                    previous, _ = winreg.QueryValueEx(backup, "PreviousAssociation")
                    with winreg.OpenKey(
                        winreg.HKEY_CURRENT_USER,
                        EXTENSION_KEY,
                        0,
                        winreg.KEY_SET_VALUE,
                    ) as extension:
                        winreg.SetValueEx(extension, "", 0, winreg.REG_SZ, previous)
        except FileNotFoundError:
            pass

    if _default_value(winreg.HKEY_CURRENT_USER, PROGRAM_KEY) == "Kraft+ source script":
        previous_icon = None
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, BACKUP_KEY, 0, winreg.KEY_QUERY_VALUE) as backup:
                had_previous_icon, _ = winreg.QueryValueEx(backup, "HasPreviousIcon")
                if had_previous_icon:
                    previous_icon, _ = winreg.QueryValueEx(backup, "PreviousIcon")
        except FileNotFoundError:
            pass
        if previous_icon is not None:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, ICON_KEY) as icon_key:
                winreg.SetValueEx(icon_key, "", 0, winreg.REG_SZ, previous_icon)
        else:
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ICON_KEY, 0, winreg.KEY_SET_VALUE) as icon_key:
                    winreg.DeleteValue(icon_key, "")
            except FileNotFoundError:
                pass
        _delete_if_empty(winreg.HKEY_CURRENT_USER, ICON_KEY)

    _delete_tree(winreg.HKEY_CURRENT_USER, PROGRAM_KEY)
    _delete_tree(winreg.HKEY_CURRENT_USER, BACKUP_KEY)
    _delete_if_empty(winreg.HKEY_CURRENT_USER, EXTENSION_KEY)

    _refresh_file_associations()
    print("Kraft+ double-click association removed; a previous .kraft association was restored when available.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Register or remove the Windows .kraft file association.")
    parser.add_argument("action", choices=("install", "uninstall"))
    action = parser.parse_args().action
    if action == "install":
        install()
    else:
        uninstall()


if __name__ == "__main__":
    main()

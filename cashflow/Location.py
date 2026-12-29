"""Remembers which folder on this computer holds your data."""
import os
import subprocess
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
POINTER = Path.home() / ".cashflow" / "location.txt"
DEFAULT = Path.home() / "CashFlow Data"
FILE = "cashflow.db"


def current():
    """The data folder, or None if one hasn't been chosen yet."""
    if chosen := os.environ.get("CASHFLOW_DATA"):
        return Path(chosen).expanduser()
    if POINTER.exists():
        return Path(POINTER.read_text().strip())
    return POINTER.parent if (POINTER.parent / FILE).exists() else None


def check(text):
    """The folder as a full path. Raises ValueError if it can't be used."""
    if not text.strip():
        raise ValueError("Choose a folder.")
    folder = Path(text.strip()).expanduser().resolve()
    if folder == APP or APP in folder.parents:
        raise ValueError("Choose a folder outside the CashFlow code, so your data can't be "
                         "uploaded with it.")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        test = folder / ".cashflow-test"
        test.touch()
        test.unlink()
    except OSError as problem:
        raise ValueError(f"CashFlow can't save in that folder. {problem.strerror}.") from None
    return folder


def in_git(folder):
    return any((parent / ".git").exists() for parent in (folder, *folder.parents))


def remember(folder):
    POINTER.parent.mkdir(exist_ok=True)
    POINTER.write_text(str(folder))


def browse():
    """Open this computer's own folder picker. Returns a path, or None if cancelled or missing."""
    if sys.platform == "darwin":
        command = ["osascript", "-e", 'POSIX path of (choose folder with prompt "Choose a folder for your CashFlow data")']
    elif sys.platform == "win32":
        command = ["powershell", "-NoProfile", "-STA", "-Command",
                   "Add-Type -AssemblyName System.Windows.Forms; "
                   "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
                   "if ($d.ShowDialog() -eq 'OK') { $d.SelectedPath }"]
    else:
        command = ["zenity", "--file-selection", "--directory"]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() or None

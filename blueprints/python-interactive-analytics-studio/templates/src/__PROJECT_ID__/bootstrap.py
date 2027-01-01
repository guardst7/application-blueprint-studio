"""Composition root for the independently generated analytics desktop app."""

import argparse
import os
from pathlib import Path
import tkinter as tk

from .infrastructure.settings import Settings, location
from .infrastructure.sqlite_repository import SQLiteRepository
from .project import NAME, SLUG


def main():
    parser = argparse.ArgumentParser(description=NAME)
    parser.add_argument("--data-dir", type=Path, help="Use an app-owned local storage directory.")
    args = parser.parse_args()
    folder = (args.data_dir or location(SLUG)).expanduser().resolve()
    os.environ.setdefault("MPLCONFIGDIR", str(folder / "matplotlib"))
    from .ui.app import Studio

    root = tk.Tk()
    Studio(root, SQLiteRepository(folder), Settings(folder), NAME)
    root.mainloop()

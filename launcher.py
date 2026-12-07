"""The single entry point: one dashboard, one bot, saved progress."""
import sys
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# pythonw has no console streams. Some GUI-library diagnostics write to stderr
# during import (for example when Windows cannot load a private font).
if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w', encoding='utf-8')
if sys.stderr is None:
    sys.stderr = (ROOT / 'startup.log').open('a', encoding='utf-8')
import customtkinter as ctk

sys.path.insert(0, str(ROOT / "app"))
from process_lock import ProcessLock
from bot_manager import BotManager
from dashboard import Dashboard
from automation_modes import APP_NAME


def main():
    lock = ProcessLock(ROOT / "dashboard.lock")
    if not lock.acquire():
        (ROOT / "show-window.flag").touch()
        return
    ctk.set_appearance_mode('Dark')
    app = ctk.CTk()
    manager = BotManager(ROOT)
    dashboard = Dashboard(app, manager=manager)
    def start():
        if dashboard.closing:
            return
        # The guild home opens first. A tool only starts when its Start button is pressed.
        dashboard.refresh(schedule=False)
    app.after(100, start)
    try:
        app.mainloop()
    finally:
        if manager.is_running():
            manager.request_stop()
        lock.close()


if __name__ == "__main__":
    main()

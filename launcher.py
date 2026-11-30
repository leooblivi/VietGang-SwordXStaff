"""The single entry point: one dashboard, one bot, saved progress."""
import sys
from pathlib import Path
import customtkinter as ctk

ROOT = Path(__file__).resolve().parent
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
    ctk.set_appearance_mode('Light')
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

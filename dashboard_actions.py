"""Shared dashboard pause, resume and graceful shutdown actions."""
import os
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parent

class DashboardActions:
    def close(self):
        if self.closing:
            return
        try:
            if self.manager is not None:
                self.manager.request_stop()
            else:
                (ROOT / "stop.flag").touch()
        except OSError as error:
            self.notice_until = time.time() + 5
            self.status.configure(text="Chưa gửi được lệnh dừng", text_color="#a56b18")
            self.detail.configure(text=str(error)[:43])
            return
        self.closing = True
        self.pause.configure(state="disabled")
        self.resume.configure(state="disabled")
        self.status.configure(text="Đang dừng bot và lưu tiến độ…", text_color="#a56b18")
        self.detail.configure(text="Cửa sổ sẽ tự đóng khi bot dừng xong")
        self.wait_for_stop()


    def wait_for_stop(self):
        if self.manager is not None and self.manager.is_running():
            self.root.after(150, self.wait_for_stop)
        else:
            self.root.destroy()


    def open_log(self):
        try:
            os.startfile(ROOT / "rounds.log")
        except OSError:
            self.notice_until = time.time() + 5
            self.status.configure(text="Chưa mở được file log", text_color="#a56b18")


    def command(self, paused):
        if self.closing:
            return
        try:
            if paused:
                (ROOT / "pause.flag").touch()
            else:
                (ROOT / "pause.flag").unlink(missing_ok=True)
                if self.manager is not None:
                    self.manager.ensure_running()
            self.pending = paused
        except OSError as error:
            self.notice_until = time.time() + 5
            self.status.configure(text="Không gửi được lệnh", text_color="#a56b18")
            self.detail.configure(text=str(error)[:43])
        self.refresh(schedule=False)


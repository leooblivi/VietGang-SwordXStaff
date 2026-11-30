"""Start or attach to the bot without opening a terminal or resetting progress."""
import subprocess
import sys
import time
from pathlib import Path
from threading import Lock

sys.path.insert(0, str(Path(__file__).resolve().parent / "app"))
from process_lock import ProcessLock
from connection_settings import ConnectionSettings
from run_goal import RunGoal
from python_runtime import executable


class BotManager:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.process = None
        self.started_at = 0
        self._lock = Lock()
        self.scan_process = None
        self.connection = ConnectionSettings(self.directory)

    def is_running(self):
        if self.process is not None and self.process.poll() is None:
            return True
        probe = ProcessLock(self.directory / "bot.lock")
        free = probe.acquire()
        probe.close()
        return not free

    def ensure_running(self):
        with self._lock:
            if self.is_running():
                return False
            adb_path, serial = self.connection.resolve()
            (self.directory / "stop.flag").unlink(missing_ok=True)
            command = [executable(self.directory), "-u",
                       str(self.directory / "app" / "auto_pb.py"), "--target", str(RunGoal(self.directory).read()['target']),
                       "--adb", adb_path, "--debug"]
            if serial:
                command += ["--serial", serial]
            with (self.directory / "run.log").open("a", encoding="utf-8") as output, \
                 (self.directory / "error.log").open("a", encoding="utf-8") as errors:
                self.process = subprocess.Popen(command, cwd=self.directory / "app",
                                                stdout=output, stderr=errors,
                                                creationflags=subprocess.CREATE_NO_WINDOW)
            self.started_at = time.time()
            (self.directory / "run.pid").write_text(str(self.process.pid), encoding="utf-8")
            return True

    def request_stop(self):
        (self.directory / "stop.flag").touch()

    def request_profile_scan(self):
        self.connection.resolve()
        (self.directory / "scan-character.flag").touch()
        if self.scan_process is not None and self.scan_process.poll() is None:
            return
        with (self.directory / "profile-scan.log").open("a", encoding="utf-8") as output:
            self.scan_process = subprocess.Popen(
                [executable(self.directory), str(self.directory / "profile_scan.py")],
                cwd=self.directory, stdout=output, stderr=output, creationflags=subprocess.CREATE_NO_WINDOW)

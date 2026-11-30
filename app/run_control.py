"""Small file-based bridge between the bot and its desktop dashboard."""
import json
import os
import time
from pathlib import Path


class StopRequested(Exception):
    """Cooperative shutdown requested by the dashboard."""


class RunControl:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.pause_file = self.directory / "pause.flag"
        self.stop_file = self.directory / "stop.flag"
        self.status_file = self.directory / "status.json"

    def read_session(self):
        try:
            return json.loads(self.status_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def publish(self, runs, target, state, mode="running", error=None, **session):
        data = dict(pid=os.getpid(), runs=runs, target=target, state=state,
                    mode=mode, error=error, heartbeat=time.time())
        data.update(session)
        temporary = self.status_file.with_suffix(".tmp")
        try:
            temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            os.replace(temporary, self.status_file)
        except OSError:
            # A dashboard read or antivirus scan must never interrupt gameplay.
            pass

    def checkpoint(self, runs, target, state, **session):
        started = None
        if self.stop_file.exists():
            raise StopRequested()
        while self.pause_file.exists():
            if self.stop_file.exists():
                raise StopRequested()
            if started is None:
                started = time.monotonic()
            self.publish(runs, target, state, "paused", **session)
            time.sleep(0.2)
        if started is not None:
            self.publish(runs, target, state, **session)
            return time.monotonic() - started
        return 0

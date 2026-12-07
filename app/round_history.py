"""Durable round journal and statistics shared by the bot and dashboard."""
import json
import math
import os
import re
import time
from datetime import datetime
from pathlib import Path


def format_duration(seconds):
    if seconds is None:
        return "—"
    seconds = max(0, round(seconds))
    return f"{seconds // 60}p {seconds % 60:02d}s"


class RoundHistory:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.path = self.directory / "rounds.jsonl"
        self.log_path = self.directory / "rounds.log"
        self.entries = {}
        self.all_entries = {}
        self.counter_epoch = None
        self.signature = None
        self.refresh()

    def refresh(self):
        try:
            epoch = json.loads((self.directory / 'run_goal.json').read_text(encoding='utf-8')).get('counter_epoch')
        except (OSError, ValueError, AttributeError):
            epoch = None
        self.counter_epoch = epoch
        try:
            stat = self.path.stat()
            signature = (stat.st_mtime_ns, stat.st_size, epoch)
            if signature == self.signature:
                return
            entries = {}
            all_entries = {}
            with self.path.open(encoding="utf-8") as stream:
                for line in stream:
                    try:
                        row = json.loads(line)
                        number = int(row['round'])
                        all_entries[(row.get('counter_epoch'), number)] = row
                        if row.get('counter_epoch') == epoch:
                            entries[number] = row
                    except (ValueError, KeyError, TypeError):
                        continue
            self.entries = entries
            self.all_entries = all_entries
            self.signature = signature
        except FileNotFoundError:
            self.entries = {}
            self.all_entries = {}
            self.signature = None

    def summary(self, mode=None):
        def belongs(row):
            # Rows written before multiple dungeons existed belong to Núi Cơ Thần.
            return mode is None or row.get('mode', 'nui_co_than_hard') == mode
        durations = [r["duration_seconds"] for r in self.all_entries.values() if belongs(r)
                     if r.get("duration_seconds") is not None]
        recent = sorted((r for r in self.entries.values() if belongs(r)), key=lambda r: r["round"], reverse=True)[:8]
        rows = sorted(self.all_entries.values(), key=lambda r: r['completed_at'])
        cycles = []
        for previous, current in zip(rows, rows[1:]):
            if not belongs(previous) or not belongs(current):
                continue
            if previous.get('mode', 'nui_co_than_hard') != current.get('mode', 'nui_co_than_hard'):
                continue
            if current.get('counter_epoch') != previous.get('counter_epoch') or current['round'] != previous['round'] + 1:
                continue
            try:
                seconds = (datetime.fromisoformat(current['completed_at']) - datetime.fromisoformat(previous['completed_at'])).total_seconds()
            except (ValueError, TypeError):
                continue
            # Exclude long shutdown/pause gaps from the typical cycle estimate.
            if 30 <= seconds <= 900:
                cycles.append(seconds)
        cycles = cycles[-30:]
        return dict(average_seconds=sum(durations) / len(durations) if durations else None,
                    measured_rounds=len(durations), recent=recent,
                    average_cycle_seconds=sum(cycles) / len(cycles) if cycles else None,
                    cycle_samples=len(cycles))

    def reset(self):
        suffix = f".{time.time_ns()}.bak"
        for path in (self.path, self.log_path):
            if path.exists():
                path.rename(path.with_name(path.name + suffix))
        self.entries = {}
        self.all_entries = {}
        self.signature = None

    def rebuild_text_log(self):
        lines, durations = [], []
        for row in sorted(self.all_entries.values(), key=lambda row: row["completed_at"]):
            duration = row["duration_seconds"]
            if duration is not None:
                durations.append(duration)
            average = sum(durations) / len(durations) if durations else None
            lines.append(f"[{row['completed_at']}] Xong lượt #{row['round']} | "
                         f"Thời gian: {format_duration(duration)} | Trung bình: {format_duration(average)} "
                         f"({len(durations)} lượt có thời gian)\n")
        temporary = self.log_path.with_suffix(".tmp")
        temporary.write_text("".join(lines), encoding="utf-8")
        os.replace(temporary, self.log_path)

    def record(self, number, duration, completed_at=None, source="measured", mode=None):
        self.refresh()
        if number in self.entries:
            return False
        if duration is not None and (not math.isfinite(duration) or duration <= 0):
            duration = None
        row = dict(round=number, completed_at=completed_at or time.strftime("%Y-%m-%d %H:%M:%S"),
                   duration_seconds=round(duration, 3) if duration is not None else None,
                   source=source)
        if mode is not None:
            row['mode'] = mode
        if self.counter_epoch is not None:
            row['counter_epoch'] = self.counter_epoch
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        self.entries[number] = row
        self.all_entries[(self.counter_epoch, number)] = row
        stats = self.summary()
        with self.log_path.open("a", encoding="utf-8") as stream:
            stream.write(f"[{row['completed_at']}] Xong lượt #{number} | "
                         f"Thời gian: {format_duration(duration)} | "
                         f"Trung bình: {format_duration(stats['average_seconds'])} "
                         f"({stats['measured_rounds']} lượt có thời gian)\n")
        return True

    def import_legacy(self, paths):
        pattern = re.compile(r"\[([^\]]+)\].*HOAN THANH LUOT (\d+)/\S+ \(mat ([\d.]+)s\)")
        rows = {}
        for path in paths:
            with Path(path).open(encoding="utf-8", errors="replace") as stream:
                for line in stream:
                    match = pattern.search(line)
                    if match:
                        stamp, number, duration = match.groups()
                        rows[int(number)] = (stamp, float(duration))
        for number, (stamp, duration) in sorted(rows.items()):
            self.record(number, duration, stamp, "legacy_log")

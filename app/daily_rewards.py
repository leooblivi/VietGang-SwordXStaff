"""Local daily purchase ledger; a game day resets at 06:00 UTC+7."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

GAME_TIMEZONE = timezone(timedelta(hours=7))


def game_day(now=None):
    now = now or datetime.now(GAME_TIMEZONE)
    if now.tzinfo is None:
        now = now.replace(tzinfo=GAME_TIMEZONE)
    return (now.astimezone(GAME_TIMEZONE) - timedelta(hours=6)).date().isoformat()


class DailyRewards:
    def __init__(self, directory):
        self.path = Path(directory) / "daily_rewards.json"
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            self.data = dict(auto_buy=False, max_extra_per_day=2, currency=None,
                             max_daily_cost=None, days={})

    def save(self):
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary, self.path)

    def day(self, now=None):
        return self.data["days"].setdefault(game_day(now), dict(bought=0, spent=0, pending=None))

    def remaining_purchases(self, now=None):
        return max(0, self.data["max_extra_per_day"] - self.day(now)["bought"])

    def record_manual_purchase(self, count, now=None):
        entry = self.day(now)
        entry["bought"] = min(self.data["max_extra_per_day"], count)
        entry["source"] = "user_confirmed"
        entry["pending"] = None
        self.data.pop("last_message", None)
        self.save()

    def can_buy(self, currency, cost, now=None):
        day = self.day(now)
        budget = self.data.get("max_daily_cost")
        return (self.data.get("auto_buy", False) and self.remaining_purchases(now) > 0
                and day["pending"] is None and currency is not None
                and currency == self.data.get("currency")
                and ((cost is None and budget is None) or
                     (cost is not None and cost > 0 and (budget is None or cost <= budget - day["spent"]))))

    def record_claim(self, number, now=None):
        claims = self.day(now).setdefault("claimed_rounds", [])
        if number not in claims:
            claims.append(number)
            self.save()

    def begin_purchase(self, currency, cost, before_count, now=None):
        if not self.can_buy(currency, cost, now):
            return False
        self.day(now)["pending"] = dict(currency=currency, cost=cost, before_count=before_count)
        self.save()
        return True

    def confirm_purchase(self, after_count, now=None):
        day = self.day(now)
        pending = day["pending"]
        if pending is None or after_count != pending["before_count"] + 1:
            return False
        day["bought"] += 1
        day["spent"] += pending["cost"] or 0
        if pending["cost"] is None:
            day["purchases_without_cost_reading"] = day.get("purchases_without_cost_reading", 0) + 1
        day["pending"] = None
        self.data.pop("last_message", None)
        self.save()
        return True

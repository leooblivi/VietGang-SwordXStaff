# -*- coding: utf-8 -*-
"""
auto_pb.py - Tu dong chay phu ban da chon (portrait, LDPlayer, qua ADB).

Chay:  python auto_pb.py                 (khong gioi han)
       python auto_pb.py --target 50
       python auto_pb.py --test-image anh.png     (chi nhan dien 1 anh, khong tap)
"""
import argparse
import gc
import json
import os
import random
import sys
import time

import cv2
import numpy as np

from adbtools import Adb, AdbError, find_adb, log
from run_control import RunControl, StopRequested
from round_history import RoundHistory, format_duration
from result_likes import ResultLikes
from process_lock import ProcessLock
from daily_rewards import DailyRewards
from daily_purchase import DailyPurchase
from game_navigation import GameNavigation
from character_profile import CharacterProfile
from automation_modes import DEFAULT_MODE, MODES, selected_mode
from recovery_watchdog import RecoveryWatchdog
from reward_options import RewardOptions

HERE = os.path.dirname(os.path.abspath(__file__))
TPL_DIR = os.path.join(HERE, "templates")
PROGRESS_FILE = os.path.join(HERE, "progress.json")
DEBUG_DIR = os.path.join(HERE, "debug")
W, H = 900, 1600                       # canonical (portrait) device space

SCALES = (0.8, 0.85, 0.9, 0.95, 1.0, 1.05, 1.1, 1.15, 1.2)
PAD = 140                              # search padding (canonical px) around where the template was cropped
DEFAULT_THR = 0.70
THR = {                                # per-template thresholds (tuned on the demo video)
    "ghep": 0.76, "huy_ghep": 0.76, "chap_nhan": 0.88, "chuan_bi": 0.80, "huy_chuan_bi": 0.75,
    "loading": 0.62, "map_vote": 0.75, "combat_hud": 0.75, "profile": 0.75,
    "result_title": 0.70, "result_bar": 0.70, "result_back": 0.60,
    "menu_tabs": 0.85, "menu_banner": 0.72, "pb_title": 0.75,
    "unclaimed_warning": 0.88, "unclaimed_cancel": 0.88,
    "unclaimed_ok": 0.90,
    "reward_claim": 0.87, "reward_confirm": 0.90, "reward_confirm_ok": 0.88,
    "reward_received": 0.87,
    "purchase_plus": 0.88, "purchase_daily_cap": 0.88, "purchase_capacity": 0.88,
    "home_anchor": 0.92, "activity_hub_anchor": 0.93, "activity_book": 0.92,
    "daily_gifts_anchor": 0.93, "nui_co_than_hard_lobby": 0.88, "nui_co_than_family": 0.86,
    "activity_pb_label": 0.92, "root_home_tab": 0.94,
    "sea_palace_menu": 0.89, "sea_palace_family": 0.90,
    "sea_palace_normal_lobby": 0.94, "team_ready_wait": 0.90,
    "sea_palace_result": 0.88,
    "sea_palace_hard_family": 0.90,
    "sea_palace_hard_lobby": 0.94,
    "activity_pb_clear": 0.92,
}
# Fixed fallback tap positions (canonical px)
POS_RESULT_BAR = (650, 1523)
POS_RESULT_BACK = (89, 1530)
POS_CLOSE_PROFILE = (450, 1560)        # dark area under the profile card
POS_MENU_BANNER = (450, 800)


# ----------------------------------------------------------------------------- vision
class Template:
    def __init__(self, name, img, x, y):
        self.name = name
        self.img = img
        self.x, self.y = x, y
        self.h, self.w = img.shape[:2]
        g = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (3, 3), 0)
        self.scaled = []
        for s in SCALES:
            t = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
            self.scaled.append((s, t))


def load_templates(tpl_dir=TPL_DIR):
    with open(os.path.join(tpl_dir, "meta.json"), encoding="utf-8") as stream:
        meta = json.load(stream)
    out = {}
    for name, m in meta.items():
        p = os.path.join(tpl_dir, name + ".png")
        img = cv2.imread(p)
        if img is None:
            log("CANH BAO: thieu template %s" % p)
            continue
        out[name] = Template(name, img, m["x"], m["y"])
    return out


def match(gray, tpl, full_height=False):
    """Multi-scale match inside the expected ROI. Returns (score, cx, cy, w, h)."""
    cx0, cy0 = tpl.x + tpl.w / 2.0, tpl.y + tpl.h / 2.0
    best = (-1.0, cx0, cy0, tpl.w, tpl.h)
    for s, t in tpl.scaled:
        th, tw = t.shape[:2]
        x0 = int(max(0, tpl.x - PAD)); y0 = int(max(0, tpl.y - PAD))
        x1 = int(min(W, tpl.x + tpl.w + PAD)); y1 = int(min(H, tpl.y + tpl.h + PAD))
        if full_height:
            # Daily-dungeon cards move by a whole row when the game restores
            # the list's scroll position after a result. Keep the x bounds,
            # but search the complete list above its bottom navigation.
            y0, y1 = 130, 1450
        roi = gray[y0:y1, x0:x1]
        if roi.shape[0] < th or roi.shape[1] < tw:
            continue
        r = cv2.matchTemplate(roi, t, cv2.TM_CCOEFF_NORMED)
        _, mx, _, loc = cv2.minMaxLoc(r)
        if mx > best[0]:
            best = (float(mx), x0 + loc[0] + tw / 2.0, y0 + loc[1] + th / 2.0, tw, th)
    return best


class Detector:
    def __init__(self, templates):
        self.t = templates

    def detect(self, img, only=None):
        """img: canonical portrait BGR 900x1600. Returns dict name -> (score,cx,cy,w,h) for ALL templates."""
        gray = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (3, 3), 0)
        res = {}
        for n, t in self.t.items():
            if only and n not in only:
                continue
            res[n] = match(gray, t)
        if self.hit(res, 'menu_tabs') and self.hit(res, 'pb_title'):
            for name in {mode['menu_template'] for mode in MODES.values() if mode['enabled']}:
                if name in res and not self.hit(res, name):
                    res[name] = match(gray, self.t[name], full_height=True)
        # near-black loading screen (no template needed)
        dark = gray.mean() < 45 and (gray > 120).mean() < 0.01
        res["_dark"] = (1.0 if dark else 0.0, 0, 0, 0, 0)
        return res

    @staticmethod
    def hit(res, name):
        r = res.get(name)
        return r is not None and r[0] >= THR.get(name, DEFAULT_THR)

    def classify(self, res):
        """Return (state, match_tuple). Priority order matters."""
        hit = lambda n: self.hit(res, n)
        sc = lambda n: res[n][0] if n in res else -1
        if hit("reward_confirm"):
            return "reward_confirm", res["reward_confirm"]
        if hit("unclaimed_warning"):
            return "reward_warning", res["unclaimed_warning"]
        if hit("home_anchor"):
            return "game_home", res["home_anchor"]
        journal_anchors=('activity_hub_anchor','activity_pb_label','activity_pb_clear')
        if hit('activity_book'):
            for key in journal_anchors:
                if hit(key):
                    return 'activity_hub', res[key]
        if hit("daily_gifts_anchor"):
            return "daily_gifts", res["daily_gifts_anchor"]
        # popups on top of anything
        if hit("profile"):
            return "profile", res["profile"]
        # result (victory) screen
        if hit("result_title") or hit("result_bar"):
            return "result", res["result_bar"] if hit("result_bar") else res["result_title"]
        if hit('sea_palace_result') and hit('result_back'):
            return 'result', res['sea_palace_result']
        # Reward controls identify the result independently of the dungeon's
        # name or title wrapping (normal/hard can have different line breaks).
        if hit('result_back') and (hit('reward_claim') or hit('reward_received')):
            key = 'reward_claim' if hit('reward_claim') else 'reward_received'
            return 'result', res[key]
        if hit("chap_nhan"):
            return "accept", res["chap_nhan"]
        if hit("team_ready_wait"):
            return "prep_wait", res["team_ready_wait"]
        # prep room: Chuan Bi vs Huy Chuan Bi (never tap the cancel one)
        if hit("chuan_bi") or hit("huy_chuan_bi"):
            if sc("chuan_bi") >= sc("huy_chuan_bi") + 0.03 and hit("chuan_bi"):
                return "prep", res["chuan_bi"]
            if hit("huy_chuan_bi") and sc("huy_chuan_bi") > sc("chuan_bi"):
                return "prep_wait", res["huy_chuan_bi"]
        # lobby: Ghep vs Huy Ghep
        if hit("ghep") or hit("huy_ghep"):
            if hit("ghep") and sc("ghep") >= sc("huy_ghep") + 0.03:
                return "lobby", res["ghep"]
            if hit("huy_ghep") and sc("huy_ghep") > sc("ghep"):
                return "matching", res["huy_ghep"]
        for mode in MODES.values():
            if mode['enabled'] and hit(mode['menu_template']):
                return "menu", res[mode['menu_template']]
        if hit('menu_tabs') and hit('pb_title'):
            return 'menu_other', res['menu_tabs']
        if hit("map_vote"):
            return "mapvote", res["map_vote"]
        if hit("combat_hud"):
            return "combat", res["combat_hud"]
        if hit("loading") or res.get("_dark", (0,))[0] > 0.5:
            return "loading", res["loading"]
        if hit("menu_tabs"):
            return "menu_other", res["menu_tabs"]
        if hit("root_home_tab"):
            return "root_page", res["root_home_tab"]
        return "unknown", None


# ----------------------------------------------------------------------------- screen / orientation
class Screen:
    """Wraps a raw screenshot -> canonical 900x1600 portrait, remembers rotation, maps taps back."""

    def __init__(self):
        self.rot = None          # None (portrait), "cw" or "ccw"
        self.rot_known = False
        self.raw_size = None

    def _apply(self, raw, rot):
        if rot == "cw":
            raw = cv2.rotate(raw, cv2.ROTATE_90_CLOCKWISE)
        elif rot == "ccw":
            raw = cv2.rotate(raw, cv2.ROTATE_90_COUNTERCLOCKWISE)
        return raw

    def canonical(self, raw, detector=None):
        h, w = raw.shape[:2]
        self.raw_size = (w, h)
        if w <= h:
            self.rot = None
            self.rot_known = True
        elif not self.rot_known and detector is not None:
            best, bs = "cw", -1
            for r in ("cw", "ccw"):
                im = cv2.resize(self._apply(raw, r), (W, H), interpolation=cv2.INTER_AREA)
                res = detector.detect(im)
                s = max(v[0] for k, v in res.items() if k != "_dark")
                if s > bs:
                    best, bs = r, s
            self.rot = best
            self.rot_known = bs >= 0.6
            log("Man hinh ngang %dx%d -> xoay %s (diem %.2f)" % (w, h, best, bs))
        elif w > h and self.rot is None:
            self.rot = "cw"
        im = self._apply(raw, self.rot)
        return cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA)

    def to_device(self, cx, cy):
        """canonical (cx,cy) -> raw device coordinates."""
        w, h = self.raw_size
        if self.rot is None:
            return cx * w / W, cy * h / H
        rw, rh = h, w            # rotated image size
        xr, yr = cx * rw / W, cy * rh / H
        if self.rot == "cw":     # rotated(x',y') = (h-1-y, x)
            return yr, h - 1 - xr
        return w - 1 - yr, xr    # ccw: rotated(x',y') = (y, w-1-x)


# ----------------------------------------------------------------------------- progress
def load_progress():
    try:
        with open(PROGRESS_FILE, encoding="utf-8") as stream:
            return json.load(stream)
    except Exception:
        return {"runs": 0}


def save_progress(runs, target):
    tmp = PROGRESS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"runs": runs, "target": target, "updated": time.strftime("%Y-%m-%d %H:%M:%S")}, f)
    os.replace(tmp, PROGRESS_FILE)


# ----------------------------------------------------------------------------- bot
class Bot:
    def __init__(self, args, adb, det):
        self.a = args
        self.adb = adb
        self.det = det
        self.scr = Screen()
        self.runs = 0 if args.reset else load_progress().get("runs", 0)
        self.target = args.target
        self.run_open = False          # a run has started (prep/combat seen) and not yet counted
        self.awaiting_requeue = False
        self.result_step = 0
        self.last_tap = {}             # state -> time
        self.last_known = time.time()
        self.recovery_n = 0
        self.last_state = None
        self.finishing = False
        self.result_cleanup_pending = False
        self.runtime_error = None
        self.recovery = RecoveryWatchdog()
        self.last_debug = 0
        self.run_started_at = None
        self.result_likes = ResultLikes()
        self.result_liked_slots = []
        self.result_likes_complete = False
        self.result_like_wait_until = time.time() + 3
        self.reward_pending = False
        self.reward_claim_recorded = False
        self.control = RunControl(os.path.dirname(HERE))
        self.mode = selected_mode(os.path.dirname(HERE))
        self.navigation = GameNavigation(os.path.dirname(HERE), self.tap, Detector.hit, self.mode)
        self.character = CharacterProfile(os.path.dirname(HERE))
        self.history = RoundHistory(os.path.dirname(HERE))
        self.daily_rewards = DailyRewards(os.path.dirname(HERE))
        self.skip_rewards = RewardOptions(os.path.dirname(HERE)).skip_enabled()
        self.fast_mode = RewardOptions(os.path.dirname(HERE)).fast_enabled()
        self.navigation.fast_mode = self.fast_mode
        self.daily_purchase = DailyPurchase(self.daily_rewards, self.control, self.tap, Detector.hit)
        if args.reset:
            self.history.reset()
        if not args.reset and self.history.entries:
            self.runs = max(self.runs, max(self.history.entries))
        session = self.control.read_session()
        if (not args.reset and session.get("runs") == self.runs
                and session.get('selected_mode', DEFAULT_MODE) == self.mode['id']):
            self.run_open = bool(session.get("run_open", False))
            self.awaiting_requeue = bool(session.get('awaiting_requeue', False))
            self.result_step = session.get("result_step", 0)
            self.run_started_at = session.get("run_started_at")
            self.result_liked_slots = session.get("result_liked_slots", [])
            self.result_likes_complete = session.get("result_likes_complete", False)
            self.reward_pending = session.get("reward_pending", False)
            self.reward_claim_recorded = session.get("reward_claim_recorded", False)
            self.daily_purchase.context = session.get("daily_purchase")
            self.result_cleanup_pending = session.get("result_cleanup_pending", False)
        self.finishing = self.reached_target()

    @property
    def target_label(self):
        return str(self.target) if self.target > 0 else "unlimited"

    def reached_target(self):
        return self.target > 0 and self.runs >= self.target

    def session(self):
        return dict(run_open=self.run_open, awaiting_requeue=self.awaiting_requeue, result_step=self.result_step,
                    run_started_at=self.run_started_at,
                    result_liked_slots=self.result_liked_slots,
                    result_likes_complete=self.result_likes_complete,
                    reward_pending=self.reward_pending,
                    reward_claim_recorded=self.reward_claim_recorded,
                    skip_rewards=self.skip_rewards,
                    fast_mode=self.fast_mode,
                    daily_purchase=self.daily_purchase.context,
                    finishing=self.finishing,result_cleanup_pending=self.result_cleanup_pending,
                    runtime_error=self.runtime_error,
                    recovery_message=self.recovery.notice,
                    selected_mode=self.mode['id'])

    def checkpoint(self):
        paused_for = self.control.checkpoint(self.runs, self.target, self.last_state, **self.session())
        self.last_known += paused_for
        self.recovery.postpone(paused_for)
        if paused_for and self.run_open and self.run_started_at:
            self.run_started_at += paused_for
        return paused_for

    def publish_status(self, mode="running", error=None):
        if mode == 'running' and self.recovery.notice:
            mode = 'recovering'
        self.control.publish(self.runs, self.target, self.last_state, mode, error, **self.session())

    # -- actions
    def tap(self, cx, cy, w=0, h=0, why=""):
        if self.checkpoint():
            # The screen may have changed while paused. Detect again next loop.
            return False
        jx = min(10, max(2, w * 0.15)) if w else 6
        jy = min(8, max(2, h * 0.15)) if h else 6
        cx += random.uniform(-jx, jx)
        cy += random.uniform(-jy, jy)
        cx = min(max(cx, 2), W - 2)
        cy = min(max(cy, 2), H - 2)
        dx, dy = self.scr.to_device(cx, cy)
        log("TAP %-14s canonical=(%d,%d) device=(%d,%d)" % (why, cx, cy, dx, dy))
        if not self.a.dry_run:
            self.adb.tap(dx, dy)
        return True

    def can_tap(self, key, cooldown):
        return time.time() - self.last_tap.get(key, 0) >= cooldown

    def mark(self, key):
        self.last_tap[key] = time.time()

    def save_debug(self, img, tag):
        if not self.a.debug or time.time() - self.last_debug < 20:
            return
        os.makedirs(DEBUG_DIR, exist_ok=True)
        p = os.path.join(DEBUG_DIR, "%s_%s.png" % (time.strftime("%Y%m%d_%H%M%S"), tag))
        cv2.imwrite(p, img)
        self.last_debug = time.time()
        log("Da luu anh debug: %s" % p)

    # -- main step
    def step(self):
        raw = self.adb.screencap()
        img = self.scr.canonical(raw, self.det)
        res = self.det.detect(img)
        state, m = self.det.classify(res)
        now = time.time()

        if state != self.last_state:
            extra = "" if m is None else " (%.2f)" % m[0]
            log("Trang thai: %s%s | luot %d/%s" % (state, extra, self.runs, self.target_label))
            self.last_state = state
        self.publish_status()

        try:
            self.character.maybe_scan(state, img)
        except (RuntimeError, OSError, ValueError) as error:
            log("[PROFILE] Chua quet duoc nhan vat: %s" % error)

        if self.finishing and state in ("menu","menu_other","lobby","game_home","activity_hub","daily_gifts"):
            self.run_open = False
            self.result_cleanup_pending = False
            try:os.unlink(os.path.join(os.path.dirname(HERE),"pause-after-round.flag"))
            except FileNotFoundError:pass
            return "done"

        pause_after = os.path.join(os.path.dirname(HERE), "pause-after-round.flag")
        if state in ("menu", "lobby", "game_home", "activity_hub") and not self.run_open and os.path.exists(pause_after):
            self.run_open = False
            self.control.pause_file.touch()
            os.unlink(pause_after)
            self.publish_status("paused")
            log("[CONTROL] Da xong luot, tam nghi theo yeu cau.")
            return state

        recovery = self.recovery.observe(state, self.runs, now, self.reward_pending,
                                         self.det.hit(res, 'root_home_tab'), self.det.hit(res, 'huy_ghep'))
        if recovery:
            self.save_debug(img, 'recovery')
            log('[RECOVERY] %s | state=%s | luot=%d/%s' % (recovery, state, self.runs, self.target_label))
            if recovery == 'home':
                self.tap(450, 1530, 50, 35, 'phuc-hoi: ve Nha')
            elif recovery == 'cancel_matching':
                button = res['huy_ghep']
                self.tap(button[1], button[2], button[3], button[4], 'phuc-hoi: ghep lai sau 3 phut')
            elif not self.checkpoint() and not self.a.dry_run:
                self.adb.keyevent(4)
            self.publish_status()
            return state

        if state in self.recovery.NAVIGATION or state == 'lobby':
            # An abandoned/crashed round is not still active after returning to
            # the root menus. Arm counting again only after entering a new team.
            self.run_open = False
            self.run_started_at = None

        if self.navigation.handle(state, res):
            self.last_known = now
            self.publish_status()
            return state

        if state == 'lobby':
            # GameNavigation has verified the selected dungeon and difficulty.
            # A combat-looking animation just after Back from results is not
            # evidence that another round has started.
            self.awaiting_requeue = False

        if not self.finishing and not self.skip_rewards and self.daily_purchase.handle(state, img, res):
            self.publish_status()
            return state

        if state != "unknown":
            self.last_known = now
            self.recovery_n = 0
        if state in ('accept','prep','prep_wait'):
            self.awaiting_requeue = False
        if not self.finishing and not self.awaiting_requeue and state in ("prep", "prep_wait", "mapvote", "combat", "accept"):
            if not self.run_open:
                self.run_open = True
                self.run_started_at = now
                self.result_step = 0
                self.result_liked_slots = []
                self.result_likes_complete = False
                self.reward_pending = False
                self.reward_claim_recorded = False

        if state == "profile":
            if self.can_tap("profile", 2):
                self.tap(*POS_CLOSE_PROFILE, why="dong-profile"); self.mark("profile")

        elif state == "accept":
            if self.finishing:
                pass
            elif self.can_tap("accept", 2.5):
                self.tap(m[1], m[2], m[3], m[4], "Chap Nhan"); self.mark("accept")

        elif state == "prep":
            if not self.finishing and self.can_tap("prep", 3):
                self.tap(m[1], m[2], m[3], m[4], "Chuan Bi"); self.mark("prep")

        elif state == "lobby":
            if self.finishing:
                return "done"
            if self.can_tap("lobby", 3):
                self.tap(m[1], m[2], m[3], m[4], "Ghep"); self.mark("lobby")

        elif state == "result":
            self.on_result(res, m, img)

        elif state == "reward_warning":
            self.handle_reward_warning(res)

        elif state == "reward_confirm":
            if self.skip_rewards:
                self.reward_pending = False
                if self.can_tap('reward_confirm', 2.5):
                    cancel = res.get('unclaimed_cancel')
                    if self.det.hit(res, 'unclaimed_cancel'):
                        clicked = self.tap(cancel[1], cancel[2], cancel[3], cancel[4], 'Huy nhan thuong: che do bo qua')
                    else:
                        clicked = self.tap(284, 921, 200, 40, 'Huy nhan thuong: che do bo qua')
                    if clicked:self.mark('reward_confirm')
            else:
                self.reward_pending = True
                if self.can_tap("reward_confirm", 2.5) and self.det.hit(res, "reward_confirm_ok"):
                    button = res["reward_confirm_ok"]
                    if self.tap(button[1], button[2], button[3], button[4], "OK nhan thuong PB"):
                        self.mark("reward_confirm")
                        log("[REWARD] Luot %d: xac nhan dung 1 luot thuong dang co." % self.runs)

        elif state == "unknown":
            self.unknown_handler(img)

        # lobby/menu ends a cycle -> allow counting next run
        if state in ("lobby", "matching", "menu"):
            self.run_open = False if state != "matching" else self.run_open
        self.publish_status()
        return state

    def handle_reward_warning(self, res):
        self.reward_pending = not self.skip_rewards
        self.result_step = 0
        if not self.can_tap('reward_warning', 2):
            return
        if self.skip_rewards:
            if not Detector.hit(res, 'unclaimed_ok'):
                return
            button = res['unclaimed_ok']
            clicked = self.tap(button[1], button[2], button[3], button[4], 'OK roi PB: bo qua nhan thuong')
            if clicked:log('[REWARD] Luot %d: xac nhan roi PB khong nhan qua.' % self.runs)
        else:
            cancel = res.get('unclaimed_cancel')
            if Detector.hit(res, 'unclaimed_cancel'):
                clicked = self.tap(cancel[1], cancel[2], cancel[3], cancel[4], 'Huy roi PB: chua nhan thuong')
            else:
                clicked = self.tap(284, 921, 200, 40, 'Huy roi PB: chua nhan thuong')
        if clicked:self.mark('reward_warning')

    def on_result(self, res, m, img=None):
        if self.run_open:
            self.runs += 1
            self.run_open = False
            self.awaiting_requeue = True
            dur = (time.time() - self.run_started_at) if self.run_started_at else 0
            self.history.record(self.runs, dur, mode=self.mode['id'])
            save_progress(self.runs, self.target)
            if self.reached_target():
                self.finishing = True
                self.result_cleanup_pending = True
            self.publish_status()
            log("=== HOAN THANH LUOT %d/%s (mat %.0fs) | TB %s ===" %
                (self.runs, self.target_label, dur, format_duration(self.history.summary(self.mode['id'])["average_seconds"])))
            self.result_step = 0
            self.result_like_wait_until = time.time() + 3
            if self.reached_target():
                self.finishing = True
                log("Da dat muc tieu %d luot. Thoat ve sanh roi dung." % self.target)
        if self.fast_mode and not self.result_likes_complete:
            self.result_likes_complete = True
            self.publish_status()
            log('[FAST] Luot %d: bo Like de roi ket qua som.' % self.runs)
        result_cooldown = 0.5 if self.fast_mode else (0.8 if not self.result_likes_complete else 2.2)
        if not self.can_tap("result", result_cooldown):
            return
        if not self.result_likes_complete and img is not None:
            buttons = self.result_likes.targets(img, self.result_liked_slots)
            if buttons:
                _, cx, cy, width, height, slot = buttons[0]
                if self.tap(cx, cy, width, height, "Like avatar %d" % (slot + 1)):
                    self.result_liked_slots.append(slot)
                    self.mark("result")
                    self.publish_status()
                    log("[LIKE] Luot %d: da bam vi tri avatar %d (%d/4)." %
                        (self.runs, slot + 1, len(self.result_liked_slots)))
                return
            if len(self.result_liked_slots) < 4 and time.time() < self.result_like_wait_until:
                return
            self.result_likes_complete = True
            log("[LIKE] Luot %d: xong, da bam %d/4 vi tri avatar." %
                (self.runs, len(self.result_liked_slots)))
            self.publish_status()
        if self.skip_rewards:
            # Like processing above remains unchanged. Leave through Back,
            # never through the reward button at the bottom right.
            self.reward_pending = False
            back = res.get('result_back')
            if Detector.hit(res, 'result_back'):
                clicked = self.tap(back[1], back[2], back[3], back[4], 'quay lai: bo qua nhan thuong')
            else:
                clicked = self.tap(*POS_RESULT_BACK, w=30, h=30, why='quay lai: bo qua nhan thuong')
            if clicked:
                self.mark('result')
                log('[REWARD] Luot %d: bo qua nhan qua, quay ve de chay tiep.' % self.runs)
            return
        if Detector.hit(res, "reward_claim"):
            self.reward_pending = True
            button = res["reward_claim"]
            if self.tap(button[1], button[2], button[3], button[4], "Nhan Thuong"):
                self.mark("result")
                log("[REWARD] Luot %d: bam Nhan Thuong." % self.runs)
            return
        if Detector.hit(res, "reward_received"):
            self.reward_pending = False
            self.result_step = 1
            if not self.reward_claim_recorded:
                self.daily_rewards.record_claim(self.runs)
                self.reward_claim_recorded = True
                log("[REWARD] Luot %d: DA NHAN, co the ket thuc ai." % self.runs)
        elif self.reward_pending:
            # Do not leave while a claim is unresolved or an unfamiliar reward popup is open.
            return
        bar = res.get("result_bar")
        back = res.get("result_back")
        if self.result_step == 0:
            if bar and bar[0] >= THR["result_bar"]:
                clicked = self.tap(bar[1], bar[2], bar[3], bar[4], "thanh xam")
            else:
                clicked = self.tap(*POS_RESULT_BAR, w=200, h=30, why="thanh xam(fb)")
        else:
            if back and back[0] >= THR["result_back"]:
                clicked = self.tap(back[1], back[2], back[3], back[4], "mui ten quay lai")
            else:
                clicked = self.tap(*POS_RESULT_BACK, w=30, h=30, why="mui ten(fb)")
        if clicked:
            self.result_step += 1
            self.mark("result")

    def unknown_handler(self, img):
        if self.reward_pending:
            if time.time() - self.last_known > 10:
                self.save_debug(img, "reward_pending")
                self.control.pause_file.touch()
                log("[REWARD] Man nhan thuong chua ro, tam dung de tranh roi PB khi chua nhan.")
            return
        # RecoveryWatchdog handles unknown screens before navigation. Never tap
        # a result-back fallback on a root page: that opens Character instead.

    def run(self):
        log("Bat dau. Luot hien tai %d / muc tieu %s" % (self.runs, self.target_label))
        if self.reached_target() and not self.result_cleanup_pending:
            log("Da du %d/%d luot (xoa progress.json hoac dung --reset de chay lai)." % (self.runs, self.target))
            self.publish_status("complete")
            return
        errors = 0
        vision_errors = 0
        t_start = time.time()
        while True:
            self.checkpoint()
            t0 = time.time()
            try:
                st = self.step()
                errors = 0
                vision_errors = 0
                self.runtime_error = None
                if st == "done":
                    self.publish_status("complete")
                    log("XONG. Tong %d luot. Thoi gian %.1f phut." % (self.runs, (time.time() - t_start) / 60))
                    return
            except (cv2.error, MemoryError) as error:
                # No action is attempted on a failed/partial detection. Retry
                # from a new screenshot, with bounded retries under pressure.
                vision_errors += 1
                memory = isinstance(error, MemoryError) or getattr(error, 'code', None) == -4 or 'allocate' in str(error).lower()
                self.runtime_error = ('Thiếu bộ nhớ xử lý ảnh. Khởi động lại LDPlayer để giải phóng bộ nhớ.'
                                      if memory else 'Lỗi nhận diện ảnh: ' + str(error)[:180])
                log('[VISION] Loi %d/3: %s' % (vision_errors, str(error).replace('\n', ' ')[:350]))
                if vision_errors >= 3:
                    self.control.pause_file.touch()
                    self.publish_status('paused', self.runtime_error)
                    log('[VISION] Da tam dung, giu tien do %d/%s. Bam Tiep tuc sau khi xu ly.' % (self.runs, self.target_label))
                    vision_errors = 0
                else:
                    self.publish_status('recovering', self.runtime_error)
            except AdbError as e:
                errors += 1
                self.publish_status("error", str(e))
                log("Loi ADB (%d): %s" % (errors, e))
                if errors >= 3:
                    try:
                        self.adb.connect()
                        log("Da ket noi lai %s" % self.adb.serial)
                    except AdbError as e2:
                        log("Ket noi lai that bai: %s" % e2)
                if errors >= 60:
                    log("Qua nhieu loi ADB, dung.")
                    self.publish_status("stopped", str(e))
                    return
                time.sleep(3)
                continue
            if self.runtime_error:
                # Exception tracebacks (and their image arrays) have left scope.
                gc.collect()
                deadline = time.monotonic() + 3
                while time.monotonic() < deadline:
                    self.checkpoint()
                    time.sleep(0.2)
                continue
            dt = time.time() - t0
            interval=self.a.interval
            if self.fast_mode:
                # React promptly to menus/results. Poll combat less often: its
                # duration belongs to the game, and extra captures only cost RAM.
                interval=3.0 if self.last_state in ('combat','mapvote','prep_wait') else min(interval,0.5)
            time.sleep(max(0.05, random.uniform(interval * 0.8, interval * 1.3) - dt))


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Auto phu ban da chon (LDPlayer + ADB)")
    ap.add_argument("--target", type=int, default=0, help="so luot can dat; 0 = khong gioi han (mac dinh)")
    ap.add_argument("--adb", help="duong dan adb.exe (hoac dat bien moi truong ADB_PATH)")
    ap.add_argument("--serial", help="vd emulator-5554 hoac 127.0.0.1:5555")
    ap.add_argument("--interval", type=float, default=1.0, help="giay giua 2 lan chup man hinh (mac dinh 1.0)")
    ap.add_argument("--stuck-minutes", type=float, default=4.0, help="ket o man hinh la bao lau thi phuc hoi")
    ap.add_argument("--reset", action="store_true", help="bo qua progress.json, dem lai tu 0")
    ap.add_argument("--dry-run", action="store_true", help="khong tap that, chi log")
    ap.add_argument("--debug", action="store_true", help="luu anh man hinh khi bi ket vao thu muc debug/")
    ap.add_argument("--test-image", help="nhan dien 1 file anh (portrait 900x1600) roi thoat")
    args = ap.parse_args()
    if args.target < 0:
        ap.error("--target phai >= 0; 0 = khong gioi han")
    bot_lock = ProcessLock(os.path.join(os.path.dirname(HERE), "bot.lock"))
    if not args.test_image and not bot_lock.acquire():
        log("Auto PB da chay. Khong mo them bot.")
        return

    templates = load_templates()
    det = Detector(templates)

    if args.test_image:
        img = cv2.imread(args.test_image)
        scr = Screen()
        img = scr.canonical(img, det)
        res = det.detect(img)
        for n, v in sorted(res.items(), key=lambda kv: -kv[1][0]):
            print("%-14s %.3f %s" % (n, v[0], "HIT" if det.hit(res, n) else ""))
        print("=> state:", det.classify(res)[0])
        return

    adb_path = find_adb(args.adb)
    if not adb_path:
        log("Khong tim thay adb.exe. Dung --adb \"C:\\LDPlayer\\LDPlayer9\\adb.exe\" hoac dat ADB_PATH.")
        sys.exit(2)
    log("adb: %s" % adb_path)
    adb = Adb(adb_path, args.serial)
    try:
        serial = adb.connect()
        log("Thiet bi: %s" % serial)
        raw = adb.screencap()
        log("Kich thuoc man hinh: %dx%d" % (raw.shape[1], raw.shape[0]))
    except AdbError as e:
        log("LOI: %s" % e)
        sys.exit(2)

    bot = Bot(args, adb, det)
    try:
        bot.run()
    except (KeyboardInterrupt, StopRequested):
        # A closed app cannot measure the remainder of an unfinished round.
        if bot.run_open:
            bot.run_started_at = None
        save_progress(bot.runs, bot.target)
        bot.publish_status("stopped")
        log("Da dung. Luot da luu: %d/%s" % (bot.runs, bot.target_label))
    except Exception as error:
        # Keep a truthful terminal state if an unexpected failure escapes the
        # recoverable ADB/vision paths; the full traceback still goes to error.log.
        if bot.run_open:
            bot.run_started_at = None
        save_progress(bot.runs, bot.target)
        bot.runtime_error = '%s: %s' % (type(error).__name__, str(error)[:250])
        bot.publish_status('crashed', bot.runtime_error)
        log('[ERROR] Bot da dung vi loi; tien do da luu: %d/%s' % (bot.runs, bot.target_label))
        raise


if __name__ == "__main__":
    main()

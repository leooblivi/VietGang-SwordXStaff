"""Detect lack of progress across states; recover using observed controls only."""


class RecoveryWatchdog:
    NAVIGATION = {'game_home', 'root_page', 'activity_hub', 'daily_gifts', 'menu', 'menu_other'}
    ROUND = {'accept', 'prep', 'prep_wait', 'mapvote', 'combat'}
    PROTECTED = {'result', 'reward_warning', 'reward_confirm'}
    LIMITS = {'navigation': 45, 'lobby': 75, 'matching': 180, 'round': 900, 'loading': 120, 'unknown': 20}

    def __init__(self):
        self.phase = None
        self.since = 0
        self.unknown_since = None
        self.runs = None
        self.last_state = None
        self.attempts = 0
        self.notice = None
        self.progress_since = None
        self.progress_runs = None

    def postpone(self, seconds):
        self.since += seconds
        if self.progress_since is not None:
            self.progress_since += seconds
        if self.unknown_since is not None:
            self.unknown_since += seconds

    def observe(self, state, runs, now, reward_pending=False, home_visible=False, cancel_visible=False):
        if self.progress_since is None or self.progress_runs != runs:
            self.progress_since, self.progress_runs = now, runs
        if reward_pending or state in self.PROTECTED:
            self.phase = None
            self.unknown_since = None
            self.notice = None
            return None
        if state in self.NAVIGATION:
            phase = 'navigation'
        elif state in self.ROUND:
            phase = 'round'
        elif state == 'loading' and self.phase == 'round':
            phase = 'round'
        elif state == 'unknown':
            phase = self.phase or 'unknown'
        else:
            phase = state if state in self.LIMITS else 'unknown'
        if phase != self.phase or runs != self.runs:
            self.phase, self.since, self.runs = phase, now, runs
            self.attempts = 0
            self.notice = None
        if state != self.last_state:
            self.notice = None
            self.last_state = state
        if state == 'unknown':
            if self.unknown_since is None:
                self.unknown_since = now
        else:
            self.unknown_since = None
        unknown_stuck = self.unknown_since is not None and now - self.unknown_since >= 20
        no_round_progress = now - self.progress_since >= 900
        if not unknown_stuck and not no_round_progress and now - self.since < self.LIMITS[phase]:
            return None
        self.attempts += 1
        self.since = now
        if no_round_progress:
            self.progress_since = now
        if self.unknown_since is not None:
            self.unknown_since = now
        action = 'home' if home_visible else ('cancel_matching' if state == 'matching' and cancel_visible else 'back')
        self.notice = 'Đang phục hồi: %s · thử %d' % (
            {'home': 'về Nhà', 'cancel_matching': 'ghép lại đội', 'back': 'đóng màn kẹt và nhận diện lại'}[action], self.attempts)
        return action

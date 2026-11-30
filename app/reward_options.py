"""Persistent reward behavior, independent of the selected dungeon and ledger."""
import json
from pathlib import Path


class RewardOptions:
    def __init__(self, directory):
        self.path = Path(directory) / 'reward_options.json'

    def read(self):
        try:
            data=json.loads(self.path.read_text(encoding='utf-8'))
            return dict(skip_rewards=data.get('skip_rewards') is True,fast_mode=data.get('fast_mode') is True)
        except (OSError, ValueError, AttributeError):
            return dict(skip_rewards=False,fast_mode=False)

    def skip_enabled(self):
        return self.read()['skip_rewards']

    def fast_enabled(self):
        return self.read()['fast_mode']

    def save(self, skip_rewards=None, fast_mode=None):
        data=self.read()
        if skip_rewards is not None:data['skip_rewards']=bool(skip_rewards)
        if fast_mode is not None:data['fast_mode']=bool(fast_mode)
        temporary = self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps(data, indent=2), encoding='utf-8')
        temporary.replace(self.path)

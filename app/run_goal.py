"""Per-member run goal and an explicit calibration from the game's counter."""
import json
import time
from pathlib import Path
from process_lock import ProcessLock

MILESTONES=((150,'Người Bạn Tân Thủ'),(300,'Bậc Thầy Dẫn Đường'),(500,'Người Tiên Phong'))


class RunGoal:
    def __init__(self,directory):
        self.directory=Path(directory)
        self.path=self.directory/'run_goal.json'

    def read(self):
        try:
            data=json.loads(self.path.read_text(encoding='utf-8'))
            data['target']=max(0,int(data.get('target',0)))
            return data
        except (OSError,ValueError,TypeError):return {'target':0}

    def set_target(self,target):
        target=int(target)
        if target<0:raise ValueError('Mục tiêu phải từ 0 trở lên')
        data=self.read();data['target']=target
        self.write(self.path,data)

    @staticmethod
    def write(path,data):
        temporary=path.with_suffix('.tmp')
        temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        temporary.replace(path)

    def progress(self,runs):
        target=self.read()['target']
        next_milestone=next(((count,name) for count,name in MILESTONES if count>runs),None)
        return dict(current=runs,target=target,remaining=max(0,target-runs) if target else None,
                    fraction=min(1,runs/target) if target else 0,reached=bool(target and runs>=target),
                    next_milestone=next_milestone)

    def calibrate(self,current,target,evidence=None):
        if current<0 or target<0:raise ValueError('Mốc hiện tại và mục tiêu không hợp lệ')
        guard=ProcessLock(self.directory/'bot.lock')
        if not guard.acquire():raise RuntimeError('Dừng bot trước khi đồng bộ mốc trong game')
        try:
            progress_path=self.directory/'app'/'progress.json'
            status_path=self.directory/'status.json'
            previous=json.loads(progress_path.read_text(encoding='utf-8')) if progress_path.exists() else {'runs':0}
            from round_history import RoundHistory
            history=RoundHistory(self.directory)
            goal=self.read()
            # A lower game count begins a new counting period. The append-only
            # journal keeps prior periods, while current run numbers can repeat.
            epoch=goal.get('counter_epoch')
            if current < max(previous.get('runs',0),max(history.entries,default=0)):
                epoch=str(time.time_ns())
            backup=self.directory/'backups'/(time.strftime('goal-%Y%m%d-%H%M%S')+'-'+str(time.time_ns()))
            backup.mkdir(parents=True,exist_ok=False)
            for path in (progress_path,status_path,self.path):
                if path.exists():(backup/path.name).write_bytes(path.read_bytes())
            stamp=time.strftime('%Y-%m-%d %H:%M:%S')
            event=dict(previous=previous.get('runs',0),current=current,target=target,updated=stamp,
                       source='user_confirmed_game',evidence=evidence,counter_epoch=epoch)
            with (self.directory/'calibration.jsonl').open('a',encoding='utf-8') as log:
                log.write(json.dumps(event,ensure_ascii=False)+'\n')
            self.write(self.path,dict(target=target,calibrated_current=current,calibrated_at=stamp,source='user_confirmed_game',counter_epoch=epoch))
            self.write(progress_path,dict(runs=current,target=target,updated=stamp))
            self.write(status_path,dict(runs=current,target=target,state=None,mode='stopped',heartbeat=time.time(),
                    run_open=False,result_step=0,run_started_at=None,result_liked_slots=[],result_likes_complete=False,
                    reward_pending=False,reward_claim_recorded=False,daily_purchase=None,finishing=False,result_cleanup_pending=False))
            return event
        finally:guard.close()

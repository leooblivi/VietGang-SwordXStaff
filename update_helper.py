"""Run from a staged copy after the dashboard closes, then reopen the app."""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True)
    parser.add_argument('--stage',required=True)
    args=parser.parse_args()
    root,stage=Path(args.root).resolve(),Path(args.stage).resolve()
    sys.path.insert(0,str(stage))
    sys.path.insert(0,str(stage/'app'))
    from process_lock import ProcessLock
    from app_updates import apply_stage
    from python_runtime import executable
    dashboard=ProcessLock(root/'dashboard.lock');bot=ProcessLock(root/'bot.lock')
    result=root/'update_result.json'
    try:
        deadline=time.monotonic()+30
        while not dashboard.acquire():
            if time.monotonic()>deadline:raise RuntimeError('App cũ chưa đóng. Chưa thay file nào.')
            time.sleep(0.2)
        if not bot.acquire():raise RuntimeError('Bot còn chạy. Chưa thay file nào.')
        before=(root/'requirements.txt').read_bytes()
        after=(stage/'requirements.txt').read_bytes()
        if before!=after:
            process=subprocess.run([executable(root),'-m','pip','install','-r',str(stage/'requirements.txt')],
                                   capture_output=True,text=True,timeout=300,creationflags=subprocess.CREATE_NO_WINDOW)
            if process.returncode:
                raise RuntimeError('Chưa cài được thư viện mới; chương trình cũ được giữ lại. '+process.stderr[-800:])
        version,backup=apply_stage(stage,root)
        result.write_text(json.dumps(dict(ok=True,version=version,backup=str(backup)),ensure_ascii=False),encoding='utf-8')
    except Exception as error:
        result.write_text(json.dumps(dict(ok=False,error=str(error)),ensure_ascii=False),encoding='utf-8')
    finally:
        bot.close();dashboard.close()
    subprocess.Popen([executable(root,windowed=True),str(root/'start_tool.py' if (root/'start_tool.py').exists() else root/'launcher.py')],cwd=root,
                     creationflags=subprocess.CREATE_NO_WINDOW)


if __name__=='__main__':main()

"""Portable LDPlayer connection discovery and a read-only connection check."""
import json
import time
from pathlib import Path
from adbtools import Adb, AdbError, find_adb


class ConnectionSettings:
    def __init__(self,directory):
        self.directory=Path(directory)
        self.path=self.directory/'connection.json'

    def read(self):
        try:
            return json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError,ValueError):
            return dict(adb_path='',serial='')

    def save(self,adb_path='',serial=''):
        data=dict(adb_path=adb_path.strip().strip('"'),serial=serial.strip())
        temporary=self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        temporary.replace(self.path)

    def resolve(self):
        config=self.read()
        explicit=config.get('adb_path','').strip()
        if explicit and Path(explicit).name.lower()!='adb.exe':
            raise AdbError('Hãy chọn đúng file adb.exe trong thư mục LDPlayer.')
        path=explicit if explicit and Path(explicit).is_file() else (None if explicit else find_adb())
        if not path:
            raise AdbError('Chưa tìm thấy adb.exe. Mở Kết nối & thiết lập để chọn file trong thư mục LDPlayer.')
        return str(Path(path).resolve()),config.get('serial') or None

    def probe(self):
        path,serial=self.resolve()
        adb=Adb(path,serial)
        chosen=adb.connect()
        image=adb.screencap()
        h,w=image.shape[:2]
        data=dict(ok=True,adb_path=path,serial=chosen,devices=adb.devices(),width=w,height=h,
                  resolution_ok=(w,h) in ((900,1600),(1600,900)),checked_at=time.time())
        result=self.directory/'connection-status.json'
        temporary=result.with_suffix('.tmp')
        temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        temporary.replace(result)
        return data

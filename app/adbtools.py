# -*- coding: utf-8 -*-
"""ADB helpers: find adb.exe, connect to LDPlayer, screencap, tap."""
import os
import random
import shutil
import subprocess
import sys
import time

import cv2
import numpy as np

# One vision worker is enough for this screen size. Avoid per-CPU native
# workspaces in the bot, dashboard probes and profile scanner alike.
cv2.setNumThreads(1)
cv2.ocl.setUseOpenCL(False)

CANDIDATE_SERIALS = ["emulator-5554", "127.0.0.1:5555", "emulator-5556", "127.0.0.1:5557"]


def log(msg):
    print(time.strftime("[%Y-%m-%d %H:%M:%S] ") + str(msg), flush=True)


def find_adb(cli_path=None):
    """Return a path to adb. Order: --adb arg, env ADB_PATH / LDPLAYER_ADB, PATH, LDPlayer default folders."""
    cands = []
    if cli_path:
        cands.append(cli_path)
    for k in ("ADB_PATH", "LDPLAYER_ADB"):
        if os.environ.get(k):
            cands.append(os.environ[k])
    here = os.path.dirname(os.path.abspath(__file__))
    cands.append(os.path.join(here, "adb.exe"))
    for v in ("LDPlayer9", "LDPlayer4.0", "LDPlayer4", "LDPlayer", "LDPlayer3.0"):
        for drive in "CDEFGH":
            cands.append(r"%s:\%s\adb.exe" % (drive, v))
            cands.append(r"%s:\Program Files\%s\adb.exe" % (drive, v))
            cands.append(r"%s:\Program Files (x86)\%s\adb.exe" % (drive, v))
            cands.append(r"%s:\Program Files\LDPlayer\%s\adb.exe" % (drive, v))
            cands.append(r"%s:\LDPlayer\%s\adb.exe" % (drive, v))
    for c in cands:
        if c and os.path.isfile(c):
            return c
    w = shutil.which("adb")
    if w:
        return w
    return None


class AdbError(RuntimeError):
    pass


class Adb:
    def __init__(self, adb_path, serial=None):
        self.adb = adb_path
        self.serial = serial

    def _run(self, args, timeout=30, binary=False, serial=True):
        cmd = [self.adb]
        if serial and self.serial:
            cmd += ["-s", self.serial]
        cmd += args
        kw = {}
        if os.name == "nt":
            kw["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
        try:
            p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, **kw)
        except subprocess.TimeoutExpired:
            raise AdbError("adb timeout: %s" % " ".join(args))
        if p.returncode != 0 and not binary:
            raise AdbError("adb %s -> %s" % (" ".join(args), p.stderr.decode("utf-8", "ignore").strip()))
        return p.stdout if binary else p.stdout.decode("utf-8", "ignore")

    def devices(self):
        out = self._run(["devices"], serial=False)
        res = []
        for line in out.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                res.append(parts[0])
        return res

    def connect(self, serial=None):
        """Pick/connect a device. Returns serial."""
        try:
            self._run(["start-server"], serial=False)
        except AdbError as e:
            raise AdbError("Khong khoi dong duoc adb server: %s" % e)
        devs = self.devices()
        want = serial or self.serial
        if want:
            if want not in devs:
                endpoint = want if ":" in want else None
                if want.startswith("emulator-") and want[9:].isdigit():
                    endpoint = "127.0.0.1:%d" % (int(want[9:]) + 1)
                if endpoint:
                    self._run(["connect", endpoint], serial=False)
                devs = self.devices()
                if want not in devs and endpoint in devs:
                    want = endpoint
            if want not in devs:
                raise AdbError("Khong thay thiet bi %s. Dang co: %s" % (want, devs))
            self.serial = want
            return want
        if not devs:
            for s in ("127.0.0.1:5555", "127.0.0.1:5557"):
                try:
                    self._run(["connect", s], serial=False)
                except AdbError:
                    pass
            devs = self.devices()
        if not devs:
            raise AdbError("Khong co thiet bi nao. Bat ADB debugging trong LDPlayer (xem README).")
        for s in CANDIDATE_SERIALS:
            if s in devs:
                self.serial = s
                break
        else:
            self.serial = devs[0]
        if len(devs) > 1:
            log("Co nhieu thiet bi %s -> dung %s (doi bang --serial)" % (devs, self.serial))
        return self.serial

    def screencap(self):
        """Return BGR image (raw device orientation/size)."""
        data = self._run(["exec-out", "screencap", "-p"], timeout=20, binary=True)
        img = _decode(data)
        if img is None:  # old adb: fall back to shell (CRLF fix)
            data = self._run(["shell", "screencap", "-p"], timeout=20, binary=True)
            img = _decode(data.replace(b"\r\n", b"\n"))
        if img is None:
            raise AdbError("screencap that bai (khong giai ma duoc anh)")
        return img

    def tap(self, x, y):
        self._run(["shell", "input", "tap", str(int(x)), str(int(y))])

    def keyevent(self, code):
        self._run(["shell", "input", "keyevent", str(code)])


def _decode(data):
    if not data or len(data) < 100:
        return None
    arr = np.frombuffer(data, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)

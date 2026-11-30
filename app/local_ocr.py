"""Offline Windows OCR. Used only for the daily reward counter and purchase dialog."""
import json
import subprocess
import tempfile
from pathlib import Path
import cv2


class LocalOCR:
    def read(self, image):
        directory = Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory(dir=directory, prefix="ocr-") as temporary:
            path = Path(temporary) / "screen.png"
            cv2.imwrite(str(path), image)
            script = Path(__file__).with_name("read_screen.ps1").read_text(encoding="utf-8")
            command = "& {\n" + script + "\n} -ImagePath '" + str(path).replace("'", "''") + "'"
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", command], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                encoding="utf-8", errors="replace", timeout=25,
                creationflags=subprocess.CREATE_NO_WINDOW)
            if result.returncode:
                raise RuntimeError("Local OCR failed: " + result.stderr[-400:])
            return json.loads(result.stdout)

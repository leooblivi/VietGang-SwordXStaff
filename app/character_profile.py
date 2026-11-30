"""Read the player's name and extract their actual avatar locally."""
import json
import re
import time
from pathlib import Path
import cv2
from local_ocr import LocalOCR
from process_lock import ProcessLock


def own_result_slot(image):
    scores = []
    for slot in range(4):
        cx = 148 + 202 * slot
        crop = image[957:994, max(0,cx-93):min(900,cx+94)]
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, (18,70,130), (45,255,255))
        scores.append(cv2.countNonZero(mask))
    best = max(range(4), key=lambda slot: scores[slot])
    rest = max(score for slot, score in enumerate(scores) if slot != best)
    return best if scores[best] >= 35 and scores[best] > rest * 2 else None


class CharacterProfile:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.path = self.directory / "character.json"
        self.request = self.directory / "scan-character.flag"
        self.ocr = LocalOCR()
        self.last_attempt = 0

    def read(self):
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def maybe_scan(self, state, image, force=False):
        if state not in ("game_home", "activity_hub", "result"):
            return False
        needs_avatar = state == "result" and not self.read().get("avatar")
        if not force and self.path.exists() and not self.request.exists() and not needs_avatar:
            return False
        if not force and time.time() - self.last_attempt < 15:
            return False
        lock = ProcessLock(self.directory / "character-scan.lock")
        if not lock.acquire():
            return False
        try:
            self.last_attempt = time.time()
            previous = self.read()
            avatar = None
            if state == "result":
                slot = own_result_slot(image)
                if slot is None:
                    return False
                cx = 148 + 202 * slot
                crop = image[957:995, cx-93:cx+94]
                avatar = image[861:957, cx-48:cx+48].copy()
            else:
                crop = image[12:58, 132:405]
            text = self.ocr.read(cv2.resize(crop, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))["text"]
            name = " ".join(text.split()).strip()
            if not name or len(name) > 40 or not re.search(r"[\w]", name):
                return False
            if state != "result" and previous.get("name", "").casefold() == name.casefold():
                name = previous["name"]
            data = dict(name=name, source=state, scanned_at=time.time())
            if avatar is not None:
                cv2.imwrite(str(self.directory / "character-avatar.png"), avatar)
                cv2.imwrite(str(self.directory / "character-avatar-ui.png"), cv2.resize(avatar, (72,72), interpolation=cv2.INTER_AREA))
                data["avatar"] = "character-avatar-ui.png"
            elif previous.get("name") == name and previous.get("avatar"):
                data["avatar"] = previous["avatar"]
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(self.path)
            self.request.unlink(missing_ok=True)
            return True
        finally:
            lock.close()

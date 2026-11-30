"""Buy at most two daily reward chances, with local visual verification."""
import re
import time
import unicodedata
from pathlib import Path
import cv2
from adbtools import log
from daily_rewards import game_day
from local_ocr import LocalOCR


def normalize(text):
    text = text.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()


def parse_counter(text):
    match = re.search(r"(\d+)\s*/\s*2\b", text)
    return int(match[1]) if match else None


def is_purchase_text(text):
    text = normalize(text)
    return ("mua" in text and "nhan" in text and
            any(word in text for word in ("thuong", "thudng", "thddng")))


class DailyPurchase:
    def __init__(self, rewards, control, tap, hit):
        self.rewards, self.control, self.tap, self.hit = rewards, control, tap, hit
        self.ocr = LocalOCR()
        self.context = None
        self.last_check = 0
        self.directory = rewards.path.parent
        self.currency_icon = cv2.imread(str(Path(__file__).parent / "templates" / "sao_mai_icon.png"))

    def currency_matches(self, image, text):
        if "sao mai" in normalize(text):
            return True
        if self.currency_icon is None:
            return False
        roi = image[500:1000, 105:795]
        for scale in (0.75, 0.9, 1, 1.1, 1.25, 1.5):
            template = cv2.resize(self.currency_icon, None, fx=scale, fy=scale)
            if cv2.minMaxLoc(cv2.matchTemplate(roi, template, cv2.TM_CCOEFF_NORMED))[1] >= 0.86:
                return True
        return False

    def pause(self, message, image):
        debug = self.directory / "debug"
        debug.mkdir(exist_ok=True)
        cv2.imwrite(str(debug / "daily_purchase_check.png"), image)
        self.rewards.data["last_message"] = message
        self.rewards.save()
        self.control.pause_file.touch()
        log("[DAILY] " + message)
        return True

    def handle(self, state, image, res):
        if not self.rewards.data.get("auto_buy"):
            return False
        day = self.rewards.day()
        if self.context and self.context.get("day") != game_day():
            self.context = None
        if not day.get("pending") and self.rewards.remaining_purchases() == 0:
            self.context = None
            return False
        if state != "lobby" and self.context is None and not day.get("pending"):
            return False
        if time.time() - self.last_check < 1:
            return True
        self.last_check = time.time()
        try:
            return self._handle(state, image, res, day)
        except (RuntimeError, OSError, ValueError) as error:
            return self.pause("Chua doc duoc giao dien mua luot: " + str(error)[-160:], image)

    def _handle(self, state, image, res, day):
        # A visible modal can leave parts of the lobby detectable; inspect it before the counter.
        if self.context and self.context["stage"] == "opening":
            if self.hit(res, "purchase_daily_cap"):
                self.rewards.record_manual_purchase(2)
                self.context = None
                log("[DAILY] Game bao da mua du hom nay; bo qua mua them.")
                return True
            if self.hit(res, "purchase_capacity"):
                self.context = None
                self.last_check = time.time() + 15
                return False
            if time.time() - self.context["started"] < 1:
                return True
            info = self.ocr.read(image[500:1000, 105:795])
            if not is_purchase_text(info["text"]) or not self.currency_matches(image, info["text"]):
                return self.pause("Can kiem tra hop mua 1 luot bang Sao Mai; chua xac nhan mua.", image)
            text = normalize(info["text"])
            quantity = re.search(r"(?:mua|them).*?\b(\d+)\s*(?:lan|luot)", text)
            if quantity and int(quantity[1]) != 1:
                return self.pause("Hop mua khong phai 1 luot; chua xac nhan mua.", image)
            button = res.get("reward_confirm_ok") if self.hit(res, "reward_confirm_ok") else None
            if button is None:
                for word in info["words"]:
                    if normalize(word["text"]).strip() in ("ok", "mua") and word["y"] > 270:
                        button = (1, 105 + word["x"] + word["width"] / 2,
                                  500 + word["y"] + word["height"] / 2, word["width"], word["height"])
                        break
            if button is None:
                gray = cv2.cvtColor(image[500:1000, 105:795], cv2.COLOR_BGR2GRAY)
                binary = cv2.threshold(gray, 160, 255, cv2.THRESH_BINARY)[1]
                enhanced = self.ocr.read(cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR))
                for word in enhanced["words"]:
                    if normalize(word["text"]).strip() in ("ok", "mua") and word["y"] > 270:
                        button = (1, 105 + word["x"] + word["width"] / 2,
                                  500 + word["y"] + word["height"] / 2, word["width"], word["height"])
                        break
            if button is None:
                return self.pause("Chua nhan ra nut xac nhan mua Sao Mai.", image)
            price = re.search(r"(?:tieu|ton|gia)\s*(\d[\d.,]*)", text)
            cost = int(re.sub(r"\D", "", price[1])) if price else None
            before = self.context["before"]
            if not self.rewards.begin_purchase("Sao Mai", cost, before):
                return self.pause("Chinh sach mua luot khong cho phep giao dich nay.", image)
            if self.tap(button[1], button[2], button[3], button[4], "Mua 1 luot bang Sao Mai"):
                self.context = dict(day=game_day(), stage="verifying", started=time.time())
                log("[DAILY] Da bam mua 1 luot; dang kiem tra bo dem, khong bam lai.")
            else:
                day["pending"] = None
                self.rewards.save()
                self.context = None
            return True

        if state != "lobby":
            if day.get("pending") and self.context is None:
                return self.pause("Lan mua truoc bi gian doan; can doi chieu bo dem truoc khi mua tiep.", image)
            if day.get("pending") and self.context and time.time() - self.context["started"] > 10:
                return self.pause("Chua xac minh duoc ket qua mua; khong mua lap.", image)
            return True
        count = parse_counter(self.ocr.read(image[1265:1320, 280:615])["text"])
        if count is None:
            return self.pause("Chua doc duoc so luot thuong, chua mua them.", image)
        if day.get("pending"):
            if self.rewards.confirm_purchase(count):
                self.context = None
                log("[DAILY] Xac minh mua thanh cong: %d/2 luot hom nay." % day["bought"])
                return True
            if self.context is None or time.time() - self.context["started"] > 10:
                return self.pause("Bo dem chua tang dung 1 sau khi mua; khong bam lai.", image)
            return True
        if count >= 4:
            self.context = None
            return False
        if self.hit(res, "purchase_plus"):
            button = res["purchase_plus"]
            if self.tap(button[1], button[2], button[3], button[4], "Mo mua luot thuong"):
                self.context = dict(day=game_day(), stage="opening", before=count, started=time.time())
            return True
        return self.pause("Chua nhan ra dau cong mua luot thuong.", image)

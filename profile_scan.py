"""Read-only character scan; unavailable screens are deferred until Home/result."""
import argparse
import sys
from pathlib import Path
import cv2
root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / "app"))
from adbtools import Adb
from auto_pb import Detector, Screen, load_templates
from character_profile import CharacterProfile
from connection_settings import ConnectionSettings

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="source")
    parser.add_argument("--state")
    args = parser.parse_args()
    detector = Detector(load_templates())
    if args.source:
        image = cv2.imread(args.source)
        state = args.state or detector.classify(detector.detect(image))[0]
    else:
        adb = Adb(*ConnectionSettings(root).resolve())
        adb.connect()
        image = Screen().canonical(adb.screencap(), detector)
        state = detector.classify(detector.detect(image))[0]
    print("Profile scanned:", CharacterProfile(root).maybe_scan(state, image, force=True))

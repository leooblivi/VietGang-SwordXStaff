"""Find unpressed Like buttons below teammate avatars on result screens."""
from pathlib import Path
import cv2
import numpy as np


class ResultLikes:
    def __init__(self, template_path=None):
        path = template_path or Path(__file__).parent / "templates" / "result_like.png"
        template = cv2.imread(str(path))
        self.templates = [] if template is None else [
            cv2.resize(template, None, fx=scale, fy=scale)
            for scale in (0.95, 1.0, 1.05)
        ]

    def find(self, image, completed_slots=()):
        # Canonical 900x1600 image: restrict matching to the avatar button row.
        x0, y0, x1, y1 = 55, 965, 845, 1090
        roi = image[y0:y1, x0:x1]
        candidates = []
        for template in self.templates:
            height, width = template.shape[:2]
            scores = cv2.matchTemplate(roi, template, cv2.TM_CCOEFF_NORMED)
            for _ in range(4):
                _, score, _, (x, y) = cv2.minMaxLoc(scores)
                if score < 0.90:
                    break
                cx, cy = x0 + x + width / 2, y0 + y + height / 2
                # Color difference also rejects the highlighted/pressed variant.
                crop = roi[y:y + height, x:x + width]
                color_error = float(np.abs(crop.astype(np.float32) - template).mean())
                slot = int(min(range(4), key=lambda n: abs(cx - (148 + 202 * n))))
                if color_error <= 18 and slot not in completed_slots:
                    candidates.append((score, cx, cy, width, height, slot))
                scores[max(0, y - height):y + height, max(0, x - width):x + width] = -1
        selected = []
        for candidate in sorted(candidates, reverse=True):
            if all(abs(candidate[1] - other[1]) > 70 for other in selected):
                selected.append(candidate)
        return sorted(selected, key=lambda item: item[1])

    def targets(self, image, completed_slots=()):
        """Tap all four avatar positions, anchored by the visible Like row."""
        buttons = self.find(image)
        if not buttons:
            return []
        left = float(np.median([button[1] - 202 * button[5] for button in buttons]))
        cy = float(np.median([button[2] for button in buttons]))
        width, height = buttons[0][3:5]
        return [(1.0, left + 202 * slot, cy, width, height, slot)
                for slot in range(4) if slot not in completed_slots]

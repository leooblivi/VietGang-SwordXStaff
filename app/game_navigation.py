"""Navigate from Home or Journal to the selected supported dungeon."""
import time
from automation_modes import selected_mode


class GameNavigation:
    def __init__(self, directory, tap, hit, mode=None):
        self.directory, self.tap, self.hit = directory, tap, hit
        self.mode = mode
        self.last_action = 0
        self.last_action_state = None
        self.fast_mode = False

    def handle(self, state, res):
        mode = self.mode or selected_mode(self.directory)
        action = None
        if state == "game_home":
            action = (272, 1560, 40, 24, "Nhat Ky: icon thu hai")
        elif state == "root_page":
            action = (450, 1530, 50, 35, "ve Nha tu tab khac")
        elif state == "activity_hub":
            action = (250, 400, 100, 100, "PB Hang Ngay")
        elif state == "daily_gifts":
            action = (350, 1530, 100, 40, "tab Pho Ban")
        elif state in ("menu", "menu_other"):
            if self.hit(res, mode["menu_template"]):
                match = res[mode["menu_template"]]
                action = (match[1], match[2] + 40, 100, 40, mode["name"])
            else:
                # The game may still be loading a card. Never choose an arbitrary dungeon.
                return True
        elif state == "lobby" and not any(self.hit(res, key) for key in
                                         mode.get('lobby_templates', (mode['lobby_template'],))):
            if any(self.hit(res, key) for key in mode.get('family_templates', (mode['family_template'],))):
                x, y = mode['difficulty_position']
                action = (x, y, 100, 30, "chon do kho " + mode['difficulty'])
            else:
                action = (89, 1530, 35, 30, "ve danh sach pho ban")
        if action is None:
            return False
        # Screenshots can show the outgoing tab during the transition. Leave
        # time for the preceding navigation tap to settle before another one.
        forward={'root_page':{'game_home'},'game_home':{'activity_hub'},
                 'activity_hub':{'menu','menu_other'},'daily_gifts':{'menu','menu_other'}}
        cooldown=2 if self.fast_mode and state in forward.get(self.last_action_state,set()) else 5
        if time.time() - self.last_action >= cooldown:
            if self.tap(*action):
                self.last_action = time.time()
                self.last_action_state = state
        return True

"""Catalog entries bind the UI choice to observed game navigation templates."""
import json
from pathlib import Path
from process_lock import ProcessLock

APP_NAME = "VietGang SwordXStaff"
DEFAULT_MODE = "nui_co_than_hard"
MODES = {
    DEFAULT_MODE: dict(id=DEFAULT_MODE, name="Núi Cơ Thần", difficulty="Khó",
                       label="Núi Cơ Thần · Khó", category="PB Hàng Ngày",
                       enabled=True, menu_template="menu_banner",
                       lobby_template="nui_co_than_hard_lobby",
                       family_template="nui_co_than_family",
                       difficulty_position=(700, 1530)),
    "sea_palace_normal": dict(id="sea_palace_normal", name="Di Tích Cung Điện Biển",
                       difficulty="Thường", label="Di Tích Cung Điện Biển · Thường",
                       category="PB Hàng Ngày", enabled=True,
                       menu_template="sea_palace_menu",
                       lobby_template="sea_palace_normal_lobby",
                       family_template="sea_palace_family",
                       family_templates=("sea_palace_family", "sea_palace_hard_family", "sea_palace_hard_lobby"),
                       difficulty_position=(365, 1530)),
    "sea_palace_hard": dict(id="sea_palace_hard", name="Di Tích Cung Điện Biển",
                       difficulty="Khó", label="Di Tích Cung Điện Biển · Khó",
                       category="PB Hàng Ngày", enabled=True,
                       menu_template="sea_palace_menu",
                       lobby_template="sea_palace_hard_lobby",
                       lobby_templates=("sea_palace_hard_lobby", "sea_palace_hard_family"),
                       family_template="sea_palace_family",
                       family_templates=("sea_palace_family", "sea_palace_normal_lobby",
                                         "sea_palace_hard_family", "sea_palace_hard_lobby"),
                       difficulty_position=(700, 1530)),
}


def selected_mode(directory):
    try:
        mode = json.loads((Path(directory) / "settings.json").read_text(encoding="utf-8"))["mode"]
    except (OSError, ValueError, KeyError):
        mode = DEFAULT_MODE
    entry = MODES.get(mode, MODES[DEFAULT_MODE])
    return entry if entry['enabled'] else MODES[DEFAULT_MODE]


def save_mode(directory, mode):
    if mode not in MODES or not MODES[mode]["enabled"]:
        raise ValueError("Chế độ này chưa được hỗ trợ")
    guard = ProcessLock(Path(directory) / 'bot.lock')
    if not guard.acquire():
        guard.close()
        raise RuntimeError('Dừng bot trước khi đổi phụ bản để tránh đổi ải giữa lượt.')
    try:
        path = Path(directory) / "settings.json"
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(data, dict):
                data = {}
        except (OSError, ValueError):
            data = {}
        data['mode'] = mode
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        temporary.replace(path)
    finally:
        guard.close()

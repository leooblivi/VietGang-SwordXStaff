"""Catalog entries bind the UI choice to observed game navigation templates."""
import json
from pathlib import Path

APP_NAME = "VietGang SwordXStaff"
DEFAULT_MODE = "nui_co_than_hard"
MODES = {
    DEFAULT_MODE: dict(id=DEFAULT_MODE, name="Núi Cơ Thần", difficulty="Khó",
                       label="Núi Cơ Thần · Khó", category="PB Hàng Ngày",
                       enabled=True, menu_template="menu_banner",
                       lobby_template="nui_co_than_hard_lobby",
                       family_template="nui_co_than_family"),
}


def selected_mode(directory):
    try:
        mode = json.loads((Path(directory) / "settings.json").read_text(encoding="utf-8"))["mode"]
    except (OSError, ValueError, KeyError):
        mode = DEFAULT_MODE
    return MODES.get(mode, MODES[DEFAULT_MODE])


def save_mode(directory, mode):
    if mode not in MODES or not MODES[mode]["enabled"]:
        raise ValueError("Chế độ này chưa được hỗ trợ")
    path = Path(directory) / "settings.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(dict(mode=mode), ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)

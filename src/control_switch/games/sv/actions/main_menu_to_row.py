"""主菜单里把光标移到右边第 row 行（从 0 数），按 A 进去。"""

from control_switch.actions import press_until
from control_switch.games.sv import verify
from control_switch.games.sv.session import SvSession
from control_switch.games.sv.types import MenuCursor

from .main_menu_move import main_menu_move


def main_menu_to_row(sw: SvSession, row: int) -> None:
    """主菜单里把光标移到右边第 row 行（从 0 数），按 A 进去。光标原来在哪都行。"""
    config = sw.config
    main_menu_move(sw, MenuCursor("row", row))
    # A 有时被吞掉（菜单还在），隔一会儿没进去就再按一次
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: not verify.is_main_menu(s, config),
        "进主菜单的这一行",
        1,
    )

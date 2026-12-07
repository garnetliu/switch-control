"""在野外按 X 打开主菜单，认到菜单为止。"""

import time

from control_switch.actions import capture, press_until
from control_switch.games.sv import verify
from control_switch.games.sv.session import SvSession


def main_menu_open(sw: SvSession) -> None:
    """在野外按 X 打开主菜单，认到菜单、并且过 0.6 秒它还开着为止。

    按 X 有时没反应（真机上刚退回野外时按的那次被吞掉过），所以没出菜单就再按一次。
    但那一下也可能只是迟了：真机上刚收起野餐时，第一下 X 过了一秒多才生效，补按的第二下又把菜单关掉了，
    之后按的方向键在野外打开了表情菜单。所以认到菜单之后等 0.6 秒再看一次，关掉了就重新按，最多 5 轮。
    """
    config = sw.config
    rounds = 5
    for _ in range(rounds):
        press_until(
            sw,
            lambda: sw.controller.click("X", 0),
            lambda s: verify.is_main_menu(s, config),
            "主菜单",
            interval=1,
        )
        time.sleep(0.6)
        if verify.is_main_menu(capture(sw, "主菜单还开着吗"), config):
            return
    raise RuntimeError(f"主菜单打开了又关掉，试了 {rounds} 轮")

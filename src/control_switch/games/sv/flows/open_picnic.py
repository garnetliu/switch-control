"""OpenPicnic：开野餐，等桌子摆好。"""

import logging

from control_switch.clients import Switch
from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.session import Session

from ..screens import (
    DialogPrompt,
    MainMenuPicnicSelected,
    MainMenuRightColumn,
    Picnic,
)
from .open_main_menu import OpenMainMenu


class OpenPicnic(Flow[Session[BaseConfig], Switch, None]):
    """打开主菜单，光标挪到「野餐」按 A，等桌子摆好。要从野外或者主菜单开始，人不能骑着坐骑。

    光标停在上次选的地方：在左边的队伍上时先按右挪到右边那一列，再按下挪到野餐（右边那一列上下首尾相接）。
    野餐的画面约 1.4 秒就出来，桌子要 5.6 秒；桌子摆好之前按 Y 没反应，所以一直按 Y，
    「要结束野餐吗？」出来就是摆好了，按 B 关掉。这时人对着桌子，往前走一点按 A 就是桌子的菜单。
    """

    def run(self) -> None:
        logging.info("开野餐")
        controller = self._switch.controller
        OpenMainMenu(self._sw, self._switch).run()
        self.press_until(lambda: controller.click("DRIGHT", 0), MainMenuRightColumn())
        self.press_until(lambda: controller.click("DDOWN", 0), MainMenuPicnicSelected())
        self.press_until(lambda: controller.click("A", 0), Picnic())
        self.press_until(lambda: controller.click("Y", 0), DialogPrompt())
        self.press_until(lambda: controller.click("B", 0), Picnic())

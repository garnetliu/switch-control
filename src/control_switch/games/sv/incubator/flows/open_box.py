"""OpenBox：打开盒子。"""

import logging

from control_switch.flows import Flow
from control_switch.games.sv.flows import OpenMainMenu
from control_switch.games.sv.screens import MainMenuBoxSelected, MainMenuRightColumn

from ..screens import Box
from ..session import IncubatorSession


class OpenBox(Flow[IncubatorSession, int]):
    """打开主菜单，光标挪到「盒子」按 A，等到盒子画面，返回当前盒子的编号。要从野外或者主菜单开始。

    光标停在上次选的地方：在左边的队伍上时先按右挪到右边那一列，再按上挪到盒子（右边那一列上下首尾相接）。
    """

    def run(self) -> int:
        logging.info("开盒子")
        controller = self._device.controller
        OpenMainMenu(self._sw, self._device).run()
        self.press_until(lambda: controller.click("DRIGHT", 0), MainMenuRightColumn())
        self.press_until(lambda: controller.click("DUP", 0), MainMenuBoxSelected())
        box = self.press_until(lambda: controller.click("A", 0), Box())
        assert box.value is not None
        return box.value

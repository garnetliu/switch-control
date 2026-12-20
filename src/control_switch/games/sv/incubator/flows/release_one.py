"""ReleaseOne：放生光标所在格子里的宝可梦。"""

import logging

from control_switch.flows import Flow
from control_switch.games.sv.screens import DialogGone, DialogPrompt

from ..clients import IncubatorSwitch
from ..screens import ReleaseMessage, ReleaseYesSelected
from ..session import IncubatorSession
from .choose_operation import ChooseOperation


class ReleaseOne(Flow[IncubatorSession, IncubatorSwitch, None]):
    """光标在盒子第 col 列、名字是 name 的宝可梦上：操作菜单选「放生」（第 4 行），确认框选「是」，
    按 A 过「已将……放生了」「再见」的对话。宝可梦不能带着持有物，带着时「放生」不在第 4 行。
    """

    # 操作菜单里「放生」是第几行
    RELEASE_ROW = 4

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch, col: int, name: str):
        super().__init__(sw, switch)
        self._col = col
        self._name = name

    def run(self) -> None:
        controller = self._switch.controller
        ChooseOperation(self._sw, self._switch, self._col, self.RELEASE_ROW).run()
        self.press_until(lambda: controller.click("A", 0), DialogPrompt())
        # 确认框的光标默认在「否」，往上一下是「是」
        self.press_until(lambda: controller.click("DUP", 0), ReleaseYesSelected())
        self.press_until(lambda: controller.click("A", 0), ReleaseMessage(0, "放生了"))
        self.wait_for(ReleaseMessage(1, "再见"))
        self.press_until(lambda: controller.click("A", 0), DialogGone())
        logging.info(f"放生了{self._name}")

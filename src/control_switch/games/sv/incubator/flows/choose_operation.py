"""ChooseOperation：盒子里打开操作菜单，选到某一行。"""

from control_switch.flows import Flow
from control_switch.games.sv.screens import Dialog

from ..clients import IncubatorSwitch
from ..screens import OperationMenuHasItem, OperationMenuRowSelected
from ..session import IncubatorSession


class ChooseOperation(Flow[IncubatorSession, IncubatorSwitch, bool]):
    """光标在盒子第 col 列的格子上，按 A 出操作菜单，按下把光标移到第 row 行，不按 A。

    返回这只宝可梦带没带持有物（带着时菜单多一行「收回持有物」）。菜单打开时光标在第 0 行「移动」。
    """

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch, col: int, row: int):
        super().__init__(sw, switch)
        self._col = col
        self._row = row

    def run(self) -> bool:
        controller = self._switch.controller
        self.press_until(lambda: controller.click("A", 0), Dialog())
        has_item = self.read_value(OperationMenuHasItem())
        self.press_until(
            lambda: controller.click("DDOWN", 0), OperationMenuRowSelected(self._col, self._row)
        )
        return has_item

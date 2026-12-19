"""OperationMenuHasItem：盒子操作菜单是不是带着持有物的那种。"""

from control_switch.clients import Screenshot
from control_switch.screens import ValueScreen
from control_switch.types import Rect


class OperationMenuHasItem(ValueScreen[bool]):
    """value 是这只宝可梦带没带持有物：带着时操作菜单多一行「收回持有物」，一共 7 行。

    看第 6 行（从 0 数）那一条：7 行的菜单这里是「取消」的白底，白色占比 0.21；
    6 行的菜单到不了这里，是盒子的格子，占比不到 0.01。超过 WHITE_MIN 就算。
    """

    description = "操作菜单有没有「收回持有物」"
    LAST_ROW: Rect = ((0.20, 0.54), (0.95, 0.57))
    WHITE_MIN = 0.1

    def _read(self, screenshot: Screenshot) -> bool:
        return (
            screenshot.color_ratio(self.LAST_ROW, (0, 0, 225), (180, 25, 255), label="操作菜单行数")
            > self.WHITE_MIN
        )

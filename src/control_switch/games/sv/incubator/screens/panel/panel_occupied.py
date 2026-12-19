"""PanelOccupied：盒子画面右边的面板上有没有宝可梦。"""

from control_switch.clients import Screenshot
from control_switch.screens import ValueScreen
from control_switch.types import Rect


class PanelOccupied(ValueScreen[bool]):
    """value 是光标所在的格子里有没有宝可梦（蛋也算）：右边面板顶上的名字栏是黄色的就有，光标在空格上时没有面板。
    光标刚到时面板还没换，所以要连着几张一样。"""

    description = "格子里有没有宝可梦"
    NAME_BAR: Rect = ((0.70, 0.01), (0.99, 0.06))
    YELLOW_MIN = 0.5

    def _read(self, screenshot: Screenshot) -> bool:
        return (
            screenshot.color_ratio(
                self.NAME_BAR, (20, 150, 180), (35, 255, 255), label="面板名字栏"
            )
            > self.YELLOW_MIN
        )

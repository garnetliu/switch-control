"""BoxTabSelected：盒子画面左上角选中的模式。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class BoxTabSelected(Screen):
    """盒子画面左上角选中的是第 tab 个模式：0「整理」、1「持有物」、2「对战队伍」。

    选中的那个下面有一条黄线，三条线一样长，横向隔 0.122；黄色在线的那一条里占比超过 YELLOW_MIN 就是选中的。
    """

    YELLOW_MIN = 0.15
    NAMES = ("整理", "持有物", "对战队伍")
    # 按 X 换模式有一小段动画，隔 1 秒才补按，不然会多换一个
    interval = 1.0

    def __init__(self, tab: int):
        super().__init__()
        self.tab = tab
        self.description = f"盒子的「{self.NAMES[tab]}」模式"

    @staticmethod
    def _line(index: int) -> Rect:
        left = 0.049 + 0.122 * index
        return ((left, 0.052), (left + 0.117, 0.072))

    def _check(self, screenshot: Screenshot) -> bool:
        for index in range(len(self.NAMES)):
            yellow = screenshot.color_ratio(
                self._line(index), (20, 150, 180), (35, 255, 255), label="盒子模式"
            )
            if yellow > self.YELLOW_MIN:
                return index == self.tab
        return False

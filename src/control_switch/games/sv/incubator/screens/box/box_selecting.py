"""BoxSelecting：盒子里的选择模式。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class BoxSelecting(Screen):
    """选择模式（按过减号、Y，或者拿起了一整列）：底栏中间那些按键提示都没有了，只剩右边的「返回」。
    底栏中间白色像素占比低于 WHITE_MAX 就算。"""

    description = "盒子的选择模式"
    HINTS: Rect = ((0.391, 0.939), (0.791, 0.986))
    WHITE_MAX = 0.01

    def _selecting(self, screenshot: Screenshot) -> bool:
        return (
            screenshot.color_ratio(self.HINTS, (0, 0, 200), (180, 40, 255), label="底栏的按键提示")
            < self.WHITE_MAX
        )

    def _check(self, screenshot: Screenshot) -> bool:
        return self._selecting(screenshot)

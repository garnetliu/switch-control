"""PanelStatsPage：盒子画面右边面板在能力页。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class PanelStatsPage(Screen):
    """特性那一行的标签是「特性」（评定页这里是「性格」）。蛋没有能力页。"""

    description = "面板的能力页"
    LABEL: Rect = ((0.655, 0.53), (0.74, 0.585))

    def _check(self, screenshot: Screenshot) -> bool:
        return "特性" in screenshot.read_text(self.LABEL, label="能力页")

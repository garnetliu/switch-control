"""BlackScreen：黑屏。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen


class BlackScreen(Screen):
    """整屏是黑的。"""

    # 这个画面是什么：超时的报错和存图时检查过的区域旁边写的说明
    description = "黑屏"
    # 一直按 A，每按一下截一张图，没变黑马上再按
    interval = 0.0

    def _check(self, screenshot: Screenshot) -> bool:
        return screenshot.is_black()

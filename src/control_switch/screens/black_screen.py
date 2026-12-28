"""BlackScreen：黑屏。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .screen import Screen


class BlackScreen(Screen):
    """整屏是黑的。"""

    # 这个画面是什么：超时的报错和存图时检查过的区域旁边写的说明
    description = "黑屏"
    # 一直按 A，每按一下截一张图，没变黑马上再按
    interval = 0.0
    WHOLE: Rect = ((0.0, 0.0), (1.0, 1.0))
    # 亮度不超过 50 的像素占比至少 DARK_MIN，并且亮度的标准差不超过 BRIGHTNESS_STD_MAX
    DARK_MIN = 0.98
    BRIGHTNESS_STD_MAX = 10.0

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            screenshot.color_ratio(self.WHOLE, (0, 0, 0), (180, 255, 50), label=self.description)
            >= self.DARK_MIN
            and screenshot.brightness_std(self.WHOLE, label=self.description)
            <= self.BRIGHTNESS_STD_MAX
        )

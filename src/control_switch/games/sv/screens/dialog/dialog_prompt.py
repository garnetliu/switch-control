"""DialogPrompt：带「是 / 否」选择框的对话框。"""

from control_switch.clients import Screenshot
from control_switch.screens import Menu
from control_switch.types import Rect

from .dialog import Dialog


class DialogPrompt(Dialog, Menu):
    """对话框上方有「是 / 否」选择框，不管箭头在哪一项。是第 YES 项，否第 NO 项。

    「是」「否」左边各框一块，按选择箭头的颜色（黄绿色、青色的像素都够多）看箭头在哪一块：
    在一块里、不在另一块里才算在这一项。
    """

    description = "带「是 / 否」选择框的对话框"
    timeout = 10.0
    # 按键之后选择框最多几秒出来
    interval = 1.5
    ITEMS = 2
    YES = 0
    NO = 1
    YES_ARROW: Rect = ((0.7161, 0.5713), (0.7625, 0.6639))
    NO_ARROW: Rect = ((0.7161, 0.6269), (0.7625, 0.7195))
    # 黄绿色、青色的像素数占整张截图的比例
    YELLOW_MIN = 0.0002
    CYAN_MIN = 0.0001

    def _arrow_in(self, screenshot: Screenshot, rect: Rect) -> bool:
        (left, top), (right, bottom) = rect
        size = (right - left) * (bottom - top)
        label = "选择框箭头"
        return (
            screenshot.color_ratio(rect, (30, 150, 200), (48, 255, 255), label=label) * size
            > self.YELLOW_MIN
            and screenshot.color_ratio(rect, (75, 100, 150), (105, 255, 255), label=label) * size
            > self.CYAN_MIN
        )

    def _selected(self, screenshot: Screenshot) -> int | None:
        in_yes = self._arrow_in(screenshot, self.YES_ARROW)
        in_no = self._arrow_in(screenshot, self.NO_ARROW)
        if in_yes and not in_no:
            return self.YES
        if in_no and not in_yes:
            return self.NO
        return None

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._selected(screenshot) is not None

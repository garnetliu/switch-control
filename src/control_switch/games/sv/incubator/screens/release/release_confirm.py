"""ReleaseConfirm：放生的确认框。"""

from control_switch.clients import Screenshot
from control_switch.games.sv.screens import DialogPrompt
from control_switch.screens import Menu
from control_switch.types import Rect


class ReleaseConfirm(DialogPrompt, Menu):
    """「真的要放生吗」的「是 / 否」选择框，不管箭头在哪一项。是第 0 项，否第 1 项，光标默认在「否」。

    「是」「否」左边各框一块，按对话框选择箭头的颜色（黄绿色、青色的像素都够多）看箭头在哪一块：
    在一块里、不在另一块里才算在这一项。
    """

    description = "放生确认框"
    ITEMS = 2
    YES: Rect = ((0.7161, 0.5713), (0.7625, 0.6639))
    NO: Rect = ((0.7161, 0.6269), (0.7625, 0.7195))
    # 黄绿色、青色的像素数占整张截图的比例，和 Dialog 认选择箭头一样
    YELLOW_MIN = 0.0002
    CYAN_MIN = 0.0001
    # 按键之后箭头移到另一项最多几秒
    interval = 0.5

    def _arrow_in(self, screenshot: Screenshot, rect: Rect) -> bool:
        (left, top), (right, bottom) = rect
        size = (right - left) * (bottom - top)
        label = "放生确认箭头"
        return (
            screenshot.color_ratio(rect, (30, 150, 200), (48, 255, 255), label=label) * size
            > self.YELLOW_MIN
            and screenshot.color_ratio(rect, (75, 100, 150), (105, 255, 255), label=label) * size
            > self.CYAN_MIN
        )

    def _selected(self, screenshot: Screenshot) -> int | None:
        in_yes = self._arrow_in(screenshot, self.YES)
        in_no = self._arrow_in(screenshot, self.NO)
        if in_yes and not in_no:
            return 0
        if in_no and not in_yes:
            return 1
        return None

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._selected(screenshot) is not None

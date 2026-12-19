"""ReleaseYesSelected：放生确认框选着「是」。"""

from control_switch.clients import Screenshot
from control_switch.games.sv.screens import DialogPrompt
from control_switch.types import Rect


class ReleaseYesSelected(DialogPrompt):
    """「真的要放生吗」的「是 / 否」选择框，箭头在「是」上、不在「否」上。光标默认在「否」。

    「是」「否」左边各框一块，按对话框选择箭头的颜色（黄绿色、青色的像素都够多）看箭头在哪一块。
    """

    description = "放生确认选着「是」"
    YES: Rect = ((0.7161, 0.5713), (0.7625, 0.6639))
    NO: Rect = ((0.7161, 0.6269), (0.7625, 0.7195))
    # 黄绿色、青色的像素数占整张截图的比例，和 Dialog 认选择箭头一样
    YELLOW_MIN = 0.0002
    CYAN_MIN = 0.0001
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

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            super()._check(screenshot)
            and self._arrow_in(screenshot, self.YES)
            and not self._arrow_in(screenshot, self.NO)
        )

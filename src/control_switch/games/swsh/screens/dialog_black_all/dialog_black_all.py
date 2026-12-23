"""DialogBlackAll：画面下方占满左右的黑色对话框。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class DialogBlackAll(Screen):
    """战斗里的文字用的黑色对话框，从画面最左边到最右边。只看颜色，不管里面的字。"""

    description = "占满左右的黑色对话框"
    BOX: Rect = ((0.0, 0.805), (1.0, 0.965))
    # 深灰色像素的占比：有这种对话框的 0.84 以上，只在中间的黑色对话框 0.5 左右
    MIN_BLACK = 0.7
    # 第一行字
    FIRST_LINE: Rect = ((0.087, 0.815), (0.586, 0.884))

    def _check(self, screenshot: Screenshot) -> bool:
        black = screenshot.color_ratio(self.BOX, (0, 0, 15), (180, 60, 70), label=self.description)
        return black >= self.MIN_BLACK

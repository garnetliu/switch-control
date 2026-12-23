"""DialogWhite：画面下方的白色对话框。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class DialogWhite(Screen):
    """别人说话时画面下方的白色对话框，两头是半圆。只看形状，不管里面的字。

    背景也是白的时候，对话框和背景连成一块，认不出来。
    """

    description = "白色对话框"
    BOX: Rect = ((220 / 1280, 575 / 720), (1060 / 1280, 700 / 720))
    # 有对话框的 0.98 以上，没有的不到 0.3
    MIN_OVERLAP = 0.9

    def _check(self, screenshot: Screenshot) -> bool:
        return screenshot.capsule_overlap(self.BOX, label="白色对话框") >= self.MIN_OVERLAP

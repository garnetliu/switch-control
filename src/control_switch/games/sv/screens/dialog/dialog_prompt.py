"""DialogPrompt：带「是 / 否」选择框的对话框。"""

from control_switch.clients import Screenshot
from control_switch.screens import Menu
from control_switch.types import Rect

from .dialog import Dialog


class DialogPrompt(Dialog, Menu):
    """对话框上方有「是 / 否」选择框，不管箭头在哪一项。是第 YES 项，否第 NO 项。"""

    description = "带「是 / 否」选择框的对话框"
    timeout = 10.0
    # 按键之后选择框最多几秒出来
    interval = 1.5
    ITEMS = 2
    YES = 0
    NO = 1
    # 找箭头的框，从上往下是「是」「否」。箭头会左右晃；放生确认框的选择框比别的矮，两项的位置和别的差一点：
    # 箭头中心「是」在 0.590～0.618、「否」在 0.665～0.673，箭头高 0.071
    ARROW_AREAS: tuple[Rect, ...] = (
        ((0.715, 0.545), (0.78, 0.662)),
        ((0.715, 0.62), (0.78, 0.715)),
    )

    def _arrow_areas(self) -> tuple[Rect, ...]:
        return self.ARROW_AREAS

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._selected(screenshot) is not None

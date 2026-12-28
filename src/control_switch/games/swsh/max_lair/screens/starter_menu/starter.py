"""Starter：选初始宝可梦的画面。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class Starter(Screen):
    """左上角写着「按顺序选择要带去探险的宝可梦吧。」，不管轮到谁选。"""

    description = "选初始宝可梦的画面"
    HINT: Rect = ((19 / 1280, 49 / 720), (179 / 1280, 88 / 720))
    HINT_TEXT = "按顺序选择"

    def _check(self, screenshot: Screenshot) -> bool:
        text = screenshot.read_text(self.HINT, label="选初始宝可梦的提示")
        return self._match_text(text, (self.HINT_TEXT,)) is not None

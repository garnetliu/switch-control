"""CodeKeypad：输入组队密码的数字键盘。"""

from collections.abc import Mapping
from typing import ClassVar

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class CodeKeypad(Screen):
    """标题是「请输入8位密码。」的数字键盘，不管输了几位。"""

    description = "输入组队密码的键盘"
    TITLE: Rect = ((120 / 1280, 48 / 720), (420 / 1280, 86 / 720))
    TITLE_TEXT = "请输入8位密码"
    # 每个数字在第几行、第几列
    KEYS: ClassVar[Mapping[str, tuple[int, int]]] = {
        **{str(digit): divmod(digit - 1, 3) for digit in range(1, 10)},
        "0": (3, 1),
    }
    interval = 1.0

    def _check(self, screenshot: Screenshot) -> bool:
        text = screenshot.read_text(self.TITLE, label="键盘的标题")
        return self._match_text(text, (self.TITLE_TEXT,)) is not None

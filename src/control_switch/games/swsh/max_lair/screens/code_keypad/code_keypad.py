"""CodeKeypad：输入组队密码的数字键盘。"""

from collections.abc import Mapping
from pathlib import Path
from typing import ClassVar

from control_switch.clients import Screenshot, Template
from control_switch.screens import Screen
from control_switch.types import Rect


class CodeKeypad(Screen):
    """标题是「请输入8位密码。」、右下角有 A 图标的数字键盘，不管输了几位。"""

    description = "输入组队密码的键盘"
    TITLE: Rect = ((120 / 1280, 48 / 720), (420 / 1280, 86 / 720))
    TITLE_TEXT = "请输入8位密码"
    BUTTON_A_AREA: Rect = ((1115 / 1280, 655 / 720), (1180 / 1280, 714 / 720))
    # 白色主题、黑色主题的 A 图标，圆外面是透明的
    BUTTONS_A = (
        Template(Path(__file__).with_name("button_a_white.png")),
        Template(Path(__file__).with_name("button_a_dark.png")),
    )
    # 是这个图标的最低 0.94，别的画面最高 0.54
    MIN_SIMILARITY = 0.8
    # 每个数字在第几行、第几列
    KEYS: ClassVar[Mapping[str, tuple[int, int]]] = {
        **{str(digit): divmod(digit - 1, 3) for digit in range(1, 10)},
        "0": (3, 1),
    }
    # 按加号到键盘出来最慢 0.95 秒，按一个数字最慢 0.47 秒
    interval = 1

    def _check(self, screenshot: Screenshot) -> bool:
        if not any(
            screenshot.similarity(self.BUTTON_A_AREA, button, label="右下角的 A", gray=True)
            >= self.MIN_SIMILARITY
            for button in self.BUTTONS_A
        ):
            return False
        text = screenshot.read_text(self.TITLE, label="键盘的标题")
        return self._match_text(text, (self.TITLE_TEXT,)) is not None

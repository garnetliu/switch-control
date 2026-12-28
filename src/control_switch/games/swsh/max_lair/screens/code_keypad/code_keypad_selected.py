"""CodeKeypadSelected：光标在哪个数字上。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .code_keypad import CodeKeypad


class CodeKeypadSelected(CodeKeypad):
    """光标在一个数字上，并且不是 last；last 是 None 时在哪个上都算。"""

    # 「1」的上边框。选中的数字外面有一圈蓝绿色的框，深色、浅色主题都是
    FIRST_BORDER: Rect = ((372 / 1280, 380 / 720), (527 / 1280, 392 / 720))
    COLUMN_WIDTH = 187 / 1280
    ROW_HEIGHT = 64 / 720
    MIN_BORDER = 0.25

    def __init__(self, last: str | None) -> None:
        super().__init__()
        self._last = last
        self.description = "键盘的光标" if last is None else f"键盘的光标离开 {last}"

    def digit(self) -> str:
        """光标在哪个数字上。"""
        digit = self._selected(self.screenshot)
        if digit is None:
            raise RuntimeError("认出了键盘的光标，却不知道在哪个数字上")
        return digit

    def _check(self, screenshot: Screenshot) -> bool:
        return self._selected(screenshot) not in (None, self._last) and super()._check(screenshot)

    def _selected(self, screenshot: Screenshot) -> str | None:
        """从上往下找，先找到的就是：选中的数字的下边框会碰到下一行的上边框。"""
        return next(
            (digit for digit in self.KEYS if self._border(screenshot, digit) >= self.MIN_BORDER),
            None,
        )

    def _border(self, screenshot: Screenshot, digit: str) -> float:
        row, column = self.KEYS[digit]
        (left, top), (right, bottom) = self.FIRST_BORDER
        right_by, down_by = self.COLUMN_WIDTH * column, self.ROW_HEIGHT * row
        area = ((left + right_by, top + down_by), (right + right_by, bottom + down_by))
        return screenshot.color_ratio(area, (80, 90, 120), (105, 255, 255), label=f"{digit} 的边框")

"""CodeKeypadTyped：键盘上已经输了几位。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .code_keypad import CodeKeypad


class CodeKeypadTyped(CodeKeypad):
    """已经输了 count 位。看右边的「3/8」，不看输的数字：后面有闪的光标，会认成 1。"""

    # 「3/8」分两个框读：斜线左边输了几位、右边一共几位。整个一起读时读错过（「1/8」读成「178」）
    TYPED: Rect = ((911 / 1280, 252 / 720), (930 / 1280, 283 / 720))
    TOTAL: Rect = ((942 / 1280, 252 / 720), (962 / 1280, 283 / 720))
    TOTAL_TEXT = "8"
    interval = 0.2

    def __init__(self, count: int) -> None:
        super().__init__()
        self._count = count
        self.description = f"输了 {count} 位密码"

    def _check(self, screenshot: Screenshot) -> bool:
        typed = screenshot.read_text(self.TYPED, label="输了几位")
        total = screenshot.read_text(self.TOTAL, label="一共几位")
        return typed == str(self._count) and total == self.TOTAL_TEXT

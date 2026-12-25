"""CodeKeypadTyped：键盘上已经输了几位。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .code_keypad import CodeKeypad


class CodeKeypadTyped(CodeKeypad):
    """已经输了 count 位。看右边的「3/8」，不看输的数字：后面有闪的光标，会认成 1。"""

    COUNT: Rect = ((905 / 1280, 250 / 720), (965 / 1280, 285 / 720))

    def __init__(self, count: int) -> None:
        super().__init__()
        self._count = count
        self.description = f"输了 {count} 位密码"

    def _check(self, screenshot: Screenshot) -> bool:
        return screenshot.read_text(self.COUNT, label="输了几位").startswith(f"{self._count}/")

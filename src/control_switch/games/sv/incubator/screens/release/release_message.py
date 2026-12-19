"""ReleaseMessage：放生之后的对话。"""

from control_switch.clients import Screenshot
from control_switch.games.sv.screens import Dialog
from control_switch.types import Rect


class ReleaseMessage(Dialog):
    """放生之后的对话框，第 line 行（0 或 1）里有 text：第一行「已将……放生了。」，第二行「再见，……！」。"""

    LINES: tuple[Rect, Rect] = (((0.28, 0.75), (0.72, 0.81)), ((0.28, 0.81), (0.72, 0.88)))
    interval = 1.0

    def __init__(self, line: int, text: str):
        super().__init__()
        self.line = line
        self.text = text
        self.description = f"放生的对话「{text}」"

    def _check(self, screenshot: Screenshot) -> bool:
        return self.text in screenshot.read_text(self.LINES[self.line], label="放生对话")

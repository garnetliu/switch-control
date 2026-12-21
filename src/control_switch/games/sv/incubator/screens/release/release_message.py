"""ReleaseMessage：放生之后的对话。"""

from control_switch.clients import Screenshot
from control_switch.games.sv.screens import Dialog
from control_switch.types import Rect


class ReleaseMessage(Dialog):
    """放生之后的对话框，第二行「再见，……！」。"""

    description = "放生之后的对话「再见」"
    interval = 1.0
    # 对话的第二行
    SECOND_LINE: Rect = ((0.28, 0.81), (0.72, 0.88))
    # 第二行：这个位置会出现的字，遇到新的直接加进来
    SECOND_LINE_TEXTS = ("再见",)

    def _check(self, screenshot: Screenshot) -> bool:
        text = screenshot.read_text(self.SECOND_LINE, label="放生对话的第二行")
        return self._match_text(text, self.SECOND_LINE_TEXTS) is not None

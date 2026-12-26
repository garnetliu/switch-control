"""MoveList：战斗里的招式列表，不管光标在哪。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class MoveList(Screen):
    """招式上面写着「招式说明」，光标在招式上、在极巨化按钮上都有。"""

    description = "招式列表"
    HINT: Rect = ((0.875, 0.485), (1.0, 0.54))
    HINT_TEXT = "招式说明"

    def _check(self, screenshot: Screenshot) -> bool:
        text = screenshot.read_text(self.HINT, label="招式列表的提示")
        return self._match_text(text, (self.HINT_TEXT,)) is not None

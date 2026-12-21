"""ItemGiven：「让……携带了……」的对话。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class ItemGiven(Screen):
    """包包里选了「携带」之后，下面的对话写着「携带了」。"""

    description = "携带了的对话"
    DIALOG: Rect = ((0.25, 0.74), (0.75, 0.84))
    # 对话：这个位置会出现的字，遇到新的直接加进来
    DIALOG_TEXTS = ("携带了",)
    interval = 1.0

    def _has_dialog(self, screenshot: Screenshot) -> bool:
        return (
            self._match_text(screenshot.read_text(self.DIALOG, label="携带对话"), self.DIALOG_TEXTS)
            is not None
        )

    def _check(self, screenshot: Screenshot) -> bool:
        return self._has_dialog(screenshot)

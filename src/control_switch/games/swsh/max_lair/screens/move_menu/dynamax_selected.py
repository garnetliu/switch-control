"""DynamaxSelected：招式列表上，光标在极巨化按钮上。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import LargeDialogMenu
from control_switch.types import Rect

from .move_list import MoveList


class DynamaxSelected(MoveList):
    """招式列表还在，光标在左边的极巨化按钮上，不在招式上。"""

    description = "光标在极巨化按钮上"
    interval = 1.0
    ARROW_AREA: Rect = ((0.503, 0.81), (0.562, 0.94))

    def _check(self, screenshot: Screenshot) -> bool:
        score = screenshot.similarity(
            self.ARROW_AREA, LargeDialogMenu.ARROW, label=self.description
        )
        return score >= LargeDialogMenu.ARROW_MIN_SCORE and super()._check(screenshot)

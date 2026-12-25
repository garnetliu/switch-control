"""ScientistMenu：路上的研究员问换不换。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogBlackNarrow

from ..yes_no_menu import YesNoMenu


class ScientistMenu(DialogBlackNarrow, YesNoMenu):
    """「你希望交换成别的租用宝可梦吗？」，选着「是」。"""

    description = "研究员问换不换"
    TEXTS = ("你希望交换成",)

    def _check(self, screenshot: Screenshot) -> bool:
        return YesNoMenu._check(self, screenshot) and DialogBlackNarrow._check(self, screenshot)

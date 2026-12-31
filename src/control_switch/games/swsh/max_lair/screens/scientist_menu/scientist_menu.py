"""ScientistMenu：路上的研究员问换不换。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogBlackNarrow

from ..dialog_side_menu import DialogSideMenu


class ScientistMenu(DialogBlackNarrow, DialogSideMenu):
    """「你希望交换成别的租用宝可梦吗？」。"""

    description = "研究员问换不换"
    ITEMS = 2
    TEXTS = ("你希望交换成",)

    def _check(self, screenshot: Screenshot) -> bool:
        return self._has_menu(screenshot) and self._has_dialog(screenshot)

"""LeaveNoneMenu：问是不是一只都不带走。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogBlackNarrow

from .dialog_side_menu import DialogSideMenu


class LeaveNoneMenu(DialogBlackNarrow, DialogSideMenu):
    """「不带宝可梦回去了，/ 你确定吗？」。"""

    description = "问是不是不带宝可梦回去"
    ITEMS = 2
    # 按 B 之后平均 0.53 秒弹出来，太快补按 B 会把它关掉
    interval = 1.5
    TEXTS = ("不带宝可梦回去",)

    def _check(self, screenshot: Screenshot) -> bool:
        return self._has_menu(screenshot) and self._has_dialog(screenshot)

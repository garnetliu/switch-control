"""LeaveNoneMenu：问是不是一只都不带走。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogBlackNarrow

from .yes_no_menu import YesNoMenu


class LeaveNoneMenu(DialogBlackNarrow, YesNoMenu):
    """「不带宝可梦回去了，/ 你确定吗？」，选着「是」。"""

    description = "问是不是不带宝可梦回去"
    # 按 B 之后平均 0.53 秒弹出来，太快补按 B 会把它关掉
    interval = 1.5
    TEXTS = ("不带宝可梦回去",)

    def _check(self, screenshot: Screenshot) -> bool:
        return YesNoMenu._check(self, screenshot) and DialogBlackNarrow._check(self, screenshot)

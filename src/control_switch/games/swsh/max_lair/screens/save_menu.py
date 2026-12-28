"""SaveMenu：进组队页面之前问要不要保存。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogBlack

from .yes_no_menu import YesNoMenu


class SaveMenu(DialogBlack, YesNoMenu):
    """「要保存目前为止的冒险记录吗？」，选着「是」。"""

    description = "问要不要保存"
    TEXTS = ("要保存目前为止的",)
    # 和 BossMenu、OreCount 一起等，三个要一样
    interval = 0.3

    def _check(self, screenshot: Screenshot) -> bool:
        return YesNoMenu._check(self, screenshot) and DialogBlack._check(self, screenshot)

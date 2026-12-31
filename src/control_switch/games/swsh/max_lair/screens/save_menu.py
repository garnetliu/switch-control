"""SaveMenu：进组队页面之前问要不要保存。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogBlack

from .dialog_side_menu import DialogSideMenu


class SaveMenu(DialogBlack, DialogSideMenu):
    """「要保存目前为止的冒险记录吗？」。"""

    description = "问要不要保存"
    ITEMS = 2
    TEXTS = ("要保存目前为止的",)
    # 和 BossMenu、OreCount 一起等，三个要一样
    interval = 0.3

    def _check(self, screenshot: Screenshot) -> bool:
        return self._has_menu(screenshot) and self._has_dialog(screenshot)

"""RecordBossMenu：首领的记录满了，研究员问要删掉哪一条。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogWhite

from .dialog_side_menu import DialogSideMenu


class RecordBossMenu(DialogWhite, DialogSideMenu):
    """「请问旧记录里面 / 有哪条是可以删除的吗？」，记下的 3 只首领和「还是先算了」，箭头默认在第一只上。

    在首领上按 A 直接就删了，不会再问一次。
    """

    description = "问要删掉哪条首领的记录"
    ITEMS = 4
    TEXT_AREAS = (
        ((262 / 1280, 585 / 720), (1020 / 1280, 638 / 720)),
        ((262 / 1280, 638 / 720), (1020 / 1280, 690 / 720)),
    )
    TEXTS = ("请问旧记录里面", "有哪条是可以删除的吗")
    # 「还是先算了」是第几项
    CANCEL = 3

    def _check(self, screenshot: Screenshot) -> bool:
        return self._has_menu(screenshot) and self._has_dialog(screenshot)

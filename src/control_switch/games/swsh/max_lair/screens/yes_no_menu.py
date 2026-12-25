"""YesNoMenu：对话框上面的「是 / 否」菜单，选着「是」。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogMenu
from control_switch.types import Rect


class YesNoMenu(DialogMenu):
    """「是 / 否」菜单的箭头在「是」上。只看菜单，下面是哪种对话框由子类再继承。"""

    ITEMS = 2
    FIRST_ARROW: Rect = ((844 / 1280, 463 / 720), (895 / 1280, 511 / 720))
    FIRST_TEXT: Rect = ((886 / 1280, 468 / 720), (1043 / 1280, 504 / 720))
    ROW_HEIGHT = 40 / 720

    def _check(self, screenshot: Screenshot) -> bool:
        return self._selected(screenshot) == 0

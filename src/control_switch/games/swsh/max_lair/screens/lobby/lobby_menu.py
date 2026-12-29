"""LobbyMenu：组队页面右边的菜单。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import LargeDialogMenu
from control_switch.types import Rect

from .lobby import Lobby


class LobbyMenu(Lobby, LargeDialogMenu):
    """组队页面右边的菜单，第 0 项是 FIRST_ITEM，箭头在哪一项都算。每种状态的菜单第 0 项位置一样。"""

    ITEMS = 3
    # 箭头一直左右晃，晃到最右边时箭头尖在 809 附近，框要装得下
    FIRST_ARROW: Rect = ((750 / 1280, 484 / 720), (816 / 1280, 544 / 720))
    FIRST_TEXT: Rect = ((850 / 1280, 494 / 720), (1170 / 1280, 534 / 720))
    ROW_HEIGHT = 57 / 720
    # 第 0 项写着什么
    FIRST_ITEM: str

    def _check(self, screenshot: Screenshot) -> bool:
        if self._selected(screenshot) is None or not super()._check(screenshot):
            return False
        text = screenshot.read_text(self.FIRST_TEXT, label=f"{self.description}的第 1 项")
        return self._match_text(text, (self.FIRST_ITEM,)) is not None

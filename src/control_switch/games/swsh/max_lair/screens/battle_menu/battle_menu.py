"""BattleMenu：轮到自己时的战斗菜单。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.games.swsh.screens import DialogMenu
from control_switch.types import Rect


class BattleMenu(DialogMenu):
    """画面右下角的「战斗 / 宝可梦 / 逃走」，自己倒下时第一项是「助威」。不管箭头在哪一项。"""

    description = "战斗菜单"
    # 样子和对话框菜单的一样，大一圈
    ARROW = Template(Path(__file__).with_name("battle_menu_arrow.png"))
    ITEMS = 3
    # 箭头左右晃，实测占 x 999～1052、y 494～544（720p），四周留 5 像素
    FIRST_ARROW: Rect = ((994 / 1280, 489 / 720), (1057 / 1280, 549 / 720))
    FIRST_TEXT: Rect = ((0.815, 0.685), (0.895, 0.76))
    ROW_HEIGHT = 77.5 / 720
    # 要一字不差：只有两个字，错一个就会认成别的菜单
    FIRST_ITEM_TEXTS = ("战斗", "助威")

    def _check(self, screenshot: Screenshot) -> bool:
        if not super()._check(screenshot):
            return False
        text = self._normalize(screenshot.read_text(self.FIRST_TEXT, label=self.description))
        return any(item in text for item in self.FIRST_ITEM_TEXTS)

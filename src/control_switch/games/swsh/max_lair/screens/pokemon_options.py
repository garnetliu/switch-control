"""PokemonOptions：在抓到的宝可梦上按 A 弹出的菜单。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogMenu
from control_switch.types import Rect


class PokemonOptions(DialogMenu):
    """在第一只上弹出的「选择 / 查看能力 / 取消」。不管选着哪一项。"""

    description = "「选择 / 查看能力 / 取消」"
    # 菜单是淡入的
    stable_count = 3
    # 太快补按会选中「选择」
    interval = 2.0
    ITEMS = 3
    # 「查看能力」是第几项
    VIEW = 1
    VIEW_TEXT = "查看能力"
    FIRST_ARROW: Rect = ((930 / 1280, 283 / 720), (981 / 1280, 331 / 720))
    FIRST_TEXT: Rect = ((960 / 1280, 288 / 720), (1114 / 1280, 331 / 720))
    ROW_HEIGHT = 40 / 720

    def _check(self, screenshot: Screenshot) -> bool:
        if not super()._check(screenshot):
            return False
        text = screenshot.read_text(self._row(self.FIRST_TEXT, self.VIEW), label=self.description)
        return self._match_text(text, (self.VIEW_TEXT,)) is not None

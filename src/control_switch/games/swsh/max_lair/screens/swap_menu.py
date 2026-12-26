"""SwapMenu：抓到之后问要不要换成它。"""

import re

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import LargeDialogMenu
from control_switch.types import Rect


class SwapMenu(LargeDialogMenu):
    """右下角是「我想替换同行宝可梦 / 维持现状继续前进」，左边是队伍里的四只，第一行是自己。有 20 秒倒计时。"""

    description = "抓到之后问换不换"
    # 刚出来时左边的四只还在动
    stable_for = 0.5
    ITEMS = 2
    # 箭头左右晃，实测占 x 676～730、y 545～595（720p），四周留 5 像素
    FIRST_ARROW: Rect = ((671 / 1280, 540 / 720), (735 / 1280, 600 / 720))
    FIRST_TEXT: Rect = ((0.56, 0.765), (0.90, 0.83))
    ROW_HEIGHT = 57 / 720
    SWAP_TEXT = "我想替换同行宝可梦"
    PLAYERS = 4
    # 第一行血条下面的「218/218」，和每往下一行移多少
    FIRST_HP: Rect = ((0.21, 0.353), (0.335, 0.402))
    HP_ROW_HEIGHT = 0.0889

    def hps(self) -> tuple[float | None, ...]:
        """四只的血量比例，从上往下，没读到的是 None。"""
        return tuple(self._read_hp(row) for row in range(self.PLAYERS))

    def _read_hp(self, row: int) -> float | None:
        (left, top), (right, bottom) = self.FIRST_HP
        down = self.HP_ROW_HEIGHT * row
        area = (left, top + down), (right, bottom + down)
        found = re.search(r"(\d+)\s*/\s*(\d+)", self.screenshot.read_text(area, label="血量"))
        if found is None:
            return None
        hp, limit = int(found[1]), int(found[2])
        return hp / limit if 0 < limit and hp <= limit else None

    def _check(self, screenshot: Screenshot) -> bool:
        if not super()._check(screenshot):
            return False
        text = screenshot.read_text(self.FIRST_TEXT, label=self.description)
        return self._match_text(text, (self.SWAP_TEXT,)) is not None

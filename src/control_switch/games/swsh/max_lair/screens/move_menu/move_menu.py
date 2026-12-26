"""MoveMenu：在招式列表上选招式。"""

import re

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import LargeDialogMenu
from control_switch.types import Rect

from .move_list import MoveList


class MoveMenu(MoveList, LargeDialogMenu):
    """画面右下角的招式，光标在一个招式上。极巨化之后换成极巨招式，也是这个画面。

    一共 4 行，招式不满 4 个的靠下排：只有「变身」的百变怪，「变身」在第 3 行（从 0 数）。
    """

    description = "招式列表，光标在招式上"
    ITEMS = 4
    # 按 A 到列表和光标画出来不到 1 秒，按早了会直接选中招式
    interval = 3.0
    FIRST_ARROW: Rect = ((0.635, 0.59), (0.70, 0.69))
    ROW_HEIGHT = 0.0975
    FIRST_PP: Rect = ((0.885, 0.613), (0.972, 0.676))
    # 极巨化按钮上半部分的标志，能极巨化时是白色：能的时候 0.26 以上，还不能的不到 0.003
    DYNAMAX_MARK: Rect = ((0.575, 0.80), (0.61, 0.84))
    MIN_DYNAMAX_MARK = 0.1

    def row(self, index: int, count: int) -> int:
        """一共 count 个招式时，第 index 个在第几行。"""
        return self.ITEMS - count + index

    def pp(self, count: int) -> tuple[int | None, ...]:
        """一共 count 个招式时，每个还剩多少 PP，没读到的是 None。"""
        return tuple(self._read_pp(self.row(index, count)) for index in range(count))

    def has_one_move(self) -> bool:
        """只有最下面一行有招式。"""
        *others, last = self.pp(self.ITEMS)
        return last is not None and all(left is None for left in others)

    def can_dynamax(self) -> bool:
        """现在能不能极巨化。"""
        mark = self.screenshot.color_ratio(
            self.DYNAMAX_MARK, (0, 0, 200), (180, 50, 255), label="极巨化按钮"
        )
        return mark > self.MIN_DYNAMAX_MARK

    def _read_pp(self, row: int) -> int | None:
        """写的是「2/5」，前面会多读出标点，例如「. 0/5」。

        「0/5」的「/」会读成数字，例如「075」；「0」会读成字母 o 或者 9，剩下的比上限多就是 0。
        """
        text = self.screenshot.read_text(self._row(self.FIRST_PP, row), label="PP")
        text = re.sub("[Oo]", "0", text)
        if re.match(r"\D*0", text):
            return 0
        found = re.search(r"(\d+)\s*/\s*(\d+)", text)
        if found is None:
            return None
        left, limit = int(found[1]), int(found[2])
        return left if left <= limit else 0

    def _check(self, screenshot: Screenshot) -> bool:
        return self._selected(screenshot) is not None and super()._check(screenshot)

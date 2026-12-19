"""BoxOccupied：盒子里哪些格子有宝可梦。"""

from control_switch.clients import Screenshot
from control_switch.screens import ValueScreen
from control_switch.types import Rect

from ...config import IncubatorConfig


class BoxOccupied(ValueScreen[tuple[tuple[int, int], ...]]):
    """value 是有宝可梦或蛋的格子 (行, 列)，偶数行从左到右、奇数行从右到左，按这个顺序挨个走光标最少。

    看每一格中间一块（避开光标箭头的位置）颜色的标准差：空格是一片纯色，不超过 7；有宝可梦或蛋的至少 77。
    超过 SPREAD_MIN 算有。光标停着的格子会变黄，读之前先把光标移到格子外面。
    """

    description = "盒子里有宝可梦的格子"
    SPREAD_MIN = 30.0

    @staticmethod
    def _cell(row: int, col: int) -> Rect:
        """第 row 行第 col 列格子中间那一块：相邻两格横向隔 0.0656、纵向隔 0.1167。"""
        left, top = 0.242 + 0.0656 * col, 0.213 + 0.1167 * row
        return ((left, top), (left + 0.046, top + 0.07))

    def _read(self, screenshot: Screenshot) -> tuple[tuple[int, int], ...]:
        occupied: list[tuple[int, int]] = []
        for row in range(IncubatorConfig.box_rows):
            columns = range(IncubatorConfig.box_columns)
            for col in columns if row % 2 == 0 else reversed(columns):
                spread = screenshot.color_spread(self._cell(row, col), label="格子有没有占")
                if spread > self.SPREAD_MIN:
                    occupied.append((row, col))
        return tuple(occupied)

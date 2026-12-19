"""OperationMenuRowSelected：盒子操作菜单选中的那一行。"""

from functools import cache
from pathlib import Path

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class OperationMenuRowSelected(Screen):
    """光标在盒子第 col 列的格子上按 A 出来的操作菜单，选中的是第 row 行。

    行：移动、查看能力、携带持有物、标记、放生、取消；宝可梦带着持有物时「携带持有物」后面多一行「收回持有物」。
    菜单上下位置固定，左右跟着格子的列走，每往右一列移 0.0656。选中那行左边有个尖朝右的箭头，
    每一行框住箭头（第 0 行中心在 0.222，每行隔 0.0556，框比行距高，相邻两行的框有重叠），
    在框里比箭头的模板，取最像并且超过 MIN_SCORE 的那一行。
    """

    # 盒子光标的箭头转成尖朝右
    ARROW = Path(__file__).with_name("menu_arrow.png")
    MIN_SCORE = 0.8
    ROWS = 7
    # 两下方向键之间：菜单的光标没有动画，按下去下一张图就动了
    interval = 0.5

    def __init__(self, col: int, row: int):
        super().__init__()
        self.col = col
        self.row = row
        self.description = f"操作菜单选中第 {row} 行"

    @staticmethod
    @cache
    def _arrow(path: Path) -> Screenshot:
        return Screenshot(path.read_bytes())

    def _rect(self, row: int) -> Rect:
        """第 row 行找箭头的框：箭头会左右晃 12 像素左右（1080p），框比箭头宽 25 像素、高 10 像素。"""
        center = 0.222 + 0.0556 * row
        return (
            (0.303 + 0.0656 * self.col, center - 0.040),
            (0.350 + 0.0656 * self.col, center + 0.040),
        )

    def _check(self, screenshot: Screenshot) -> bool:
        arrow = self._arrow(self.ARROW)
        best: tuple[float, int] | None = None
        for row in range(self.ROWS):
            score = screenshot.template_score(self._rect(row), arrow, label="操作菜单箭头")
            if score >= self.MIN_SCORE and (best is None or score > best[0]):
                best = (score, row)
        return best is not None and best[1] == self.row

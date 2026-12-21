"""OperationMenu：盒子里按 A 出来的操作菜单。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Menu
from control_switch.types import Rect


class OperationMenu(Menu):
    """光标在盒子第 col 列的格子上按 A 出来的操作菜单，不管选中哪一行。

    行：移动、查看能力、携带持有物、标记、放生、取消；宝可梦带着持有物时「携带持有物」后面多一行「收回持有物」。
    菜单上下位置固定，左右跟着格子的列走，每往右一列移 0.0656。选中那行左边有个尖朝右的箭头，
    每一行框住箭头（第 0 行中心在 0.222，每行隔 0.0556，框比行距高，相邻两行的框有重叠），
    在框里比箭头的模板，取最像并且超过 MIN_SCORE 的那一行；有一行找得到箭头就是这个菜单。
    """

    # 盒子光标的箭头转成尖朝右
    ARROW = Template(Path(__file__).with_name("menu_arrow.png"))
    # 选中的那一行 0.995，别的行和别的画面最高 0.919
    MIN_SCORE = 0.96
    ITEMS = 7
    # 按键之后菜单出来、箭头移到下一行最多几秒
    interval = 0.5
    # 第 6 行（从 0 数）那一条：7 行的菜单这里是「取消」的白底，白色占比 0.21；
    # 6 行的菜单到不了这里，是盒子的格子，占比不到 0.01。超过 WHITE_MIN 就是 7 行
    LAST_ROW: Rect = ((0.20, 0.54), (0.95, 0.57))
    WHITE_MIN = 0.1

    def __init__(self, col: int):
        super().__init__()
        self.col = col
        self.description = "操作菜单"

    def has_item(self) -> bool:
        """这只宝可梦带没带持有物：带着时菜单多一行「收回持有物」，一共 7 行。"""
        white = self.screenshot.color_ratio(
            self.LAST_ROW, (0, 0, 225), (180, 25, 255), label="操作菜单行数"
        )
        return white > self.WHITE_MIN

    def items(self) -> int:
        """带着持有物 7 行，不带 6 行。"""
        return self.ITEMS if self.has_item() else self.ITEMS - 1

    def _rect(self, row: int) -> Rect:
        """第 row 行找箭头的框：箭头会左右晃 12 像素左右（1080p），框比箭头宽 25 像素、高 10 像素。"""
        center = 0.222 + 0.0556 * row
        return (
            (0.303 + 0.0656 * self.col, center - 0.040),
            (0.350 + 0.0656 * self.col, center + 0.040),
        )

    def _selected(self, screenshot: Screenshot) -> int | None:
        """箭头在第几行，找不到是 None。"""
        best: tuple[float, int] | None = None
        for row in range(self.ITEMS):
            score = screenshot.similarity(self._rect(row), self.ARROW, label="操作菜单箭头")
            if score >= self.MIN_SCORE and (best is None or score > best[0]):
                best = (score, row)
        return None if best is None else best[1]

    def _check(self, screenshot: Screenshot) -> bool:
        return self._selected(screenshot) is not None

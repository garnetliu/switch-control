"""DialogMenu：剑盾的菜单，选中的那一项左边有黑色的「>」。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Menu
from control_switch.types import Rect


class DialogMenu(Menu):
    """剑盾的菜单。每个菜单的位置、宽度不一样，由具体的画面类写：第 0 项的两个框和每项隔多高。"""

    # 黑色的「>」，带一圈白边，透明的地方不比
    ARROW = Template(Path(__file__).with_name("menu_arrow.png"))
    # 选中的那一项 0.88 以上，别的位置和别的画面不到 0.4
    ARROW_MIN_SCORE = 0.7

    # 第 0 项找箭头的框，要装得下箭头左右晃到的位置
    FIRST_ARROW: Rect
    # 第 0 项写字的框，正好一行字
    FIRST_TEXT: Rect
    # 每往下一项，两个框往下移多少
    ROW_HEIGHT: float

    def _arrow_areas(self) -> tuple[Rect, ...]:
        return tuple(self._row(self.FIRST_ARROW, item) for item in range(self.ITEMS))

    def _check(self, screenshot: Screenshot) -> bool:
        """有一项找得到箭头就是这个菜单。"""
        return self._selected(screenshot) is not None

    def _selected_text(self, screenshot: Screenshot) -> str:
        """箭头所在那一项的字，找不到箭头是空字符串。"""
        selected = self._selected(screenshot)
        if selected is None:
            return ""
        return screenshot.read_text(self._text_area(selected), label=f"{self.description}选中的项")

    def _text_area(self, item: int) -> Rect:
        """第 item 项写字的框。"""
        return self._row(self.FIRST_TEXT, item)

    def _row(self, first: Rect, item: int) -> Rect:
        """第 0 项的框 first 移到第 item 项。"""
        (left, top), (right, bottom) = first
        down = self.ROW_HEIGHT * item
        return (left, top + down), (right, bottom + down)

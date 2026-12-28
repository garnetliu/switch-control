"""TargetMenu：选招式打谁、给谁用。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import LargeDialogMenu
from control_switch.screens import Screen
from control_switch.types import Rect


class TargetMenu(Screen):
    """选完招式之后选对象：上面一张对手的卡片，下面一排自己和队友的四张，选中的左边有光标。

    对象是一组的招式（例如广域防守，自己和队友全体），这一组每张都有光标。
    """

    description = "选招式的对象"
    # 最慢 0.79 秒出来，补按早了会直接选中对象
    interval = 1.0
    # 每张卡片左边找光标的范围：对手、自己和队友从左到右
    ARROWS: tuple[Rect, ...] = (
        ((0.346, 0.34), (0.41, 0.455)),
        ((0.0, 0.533), (0.055, 0.648)),
        ((0.2262, 0.533), (0.2902, 0.648)),
        ((0.4614, 0.533), (0.5254, 0.648)),
        ((0.6966, 0.533), (0.7606, 0.648)),
    )
    # 每张卡片上看底色的范围，顺序同 ARROWS
    CARDS: tuple[Rect, ...] = (
        ((0.458, 0.36), (0.548, 0.435)),
        ((0.103, 0.553), (0.193, 0.628)),
        ((0.3382, 0.553), (0.4282, 0.628)),
        ((0.5734, 0.553), (0.6634, 0.628)),
        ((0.8086, 0.553), (0.8986, 0.628)),
    )
    # 能选的卡片是白底，选中的是黑底，占 0.6 以上；不能选的是半透明的灰底
    MIN_CARD = 0.3

    def cursors(self) -> tuple[int, ...]:
        """光标在哪几张卡片上：0 是对手，1 到 4 是自己和队友。"""
        return self._cursors(self.screenshot)

    def is_selectable(self) -> bool:
        """光标在的卡片能不能选。"""
        card = self.CARDS[self.cursors()[0]]
        white = self.screenshot.color_ratio(card, (0, 0, 240), (180, 12, 255), label="能选的卡片")
        black = self.screenshot.color_ratio(card, (0, 0, 0), (180, 255, 40), label="能选的卡片")
        return max(white, black) > self.MIN_CARD

    def _check(self, screenshot: Screenshot) -> bool:
        return bool(self._cursors(screenshot))

    def _cursors(self, screenshot: Screenshot) -> tuple[int, ...]:
        arrow, min_score = LargeDialogMenu.ARROW, LargeDialogMenu.ARROW_MIN_SCORE
        return tuple(
            index
            for index, area in enumerate(self.ARROWS)
            if screenshot.similarity(area, arrow, label="选对象的光标") >= min_score
        )

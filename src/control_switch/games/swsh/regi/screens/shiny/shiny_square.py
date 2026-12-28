"""ShinySquare：方块闪光。"""

from control_switch.clients import Screenshot

from ...types import Blob
from .shiny import Shiny


class ShinySquare(Shiny):
    """方块闪光：对手身上横着几条白色的光带，光带上下两边是紫色的光。

    方块有大有小、转的角度也不一样，和别的亮块分不开，所以看光带。
    """

    description = "方块闪光"
    # 光带最短多长，占画面高度的比例；长至少是高的几倍
    MIN_LENGTH = 0.3
    MIN_ASPECT = 7
    PURPLE = ((110, 40, 120), (155, 255, 255))
    # 光带上面、下面各看多高（占画面高度的比例），两边平均至少多少是紫色
    GLOW_HEIGHT = 0.012
    MIN_PURPLE = 0.4

    def _check(self, screenshot: Screenshot) -> bool:
        return any(
            self._is_streak(blob) and self._has_purple_glow(screenshot, blob)
            for blob in self._bright_blobs(screenshot)
        )

    def _is_streak(self, blob: Blob) -> bool:
        return blob.width >= self.MIN_LENGTH and blob.width >= self.MIN_ASPECT * blob.height

    def _has_purple_glow(self, screenshot: Screenshot, streak: Blob) -> bool:
        (left, top), (right, bottom) = streak.rect
        above = ((left, top - self.GLOW_HEIGHT), (right, top))
        below = ((left, bottom), (right, bottom + self.GLOW_HEIGHT))
        ratios = [
            screenshot.color_ratio(side, *self.PURPLE, label="光带边上的紫光")
            for side in (above, below)
        ]
        return sum(ratios) / len(ratios) >= self.MIN_PURPLE

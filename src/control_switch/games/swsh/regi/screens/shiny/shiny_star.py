"""ShinyStar：星星闪光。"""

from control_switch.clients import Screenshot

from ...types import Blob
from .shiny import Shiny


class ShinyStar(Shiny):
    """星星闪光：对手周围有几颗黄色的实心五角星。"""

    description = "星星闪光"
    MIN_STARS = 2
    # 一颗星星的宽、高，占画面高度的比例
    STAR_SIZE = (0.03, 0.16)
    # 宽和高差不多：短的至少是长的多少
    MIN_SQUARENESS = 0.8
    # 五个尖连成五边形，边往里凹，星星占五边形的多少
    CORNERS = 5
    FILL = (0.65, 0.9)
    YELLOW = ((18, 20, 200), (38, 255, 255))
    # 外接框里黄色占多少：中间发白，尖和尖之间是背景，下雨时只有 0.17
    MIN_YELLOW = 0.12

    def _check(self, screenshot: Screenshot) -> bool:
        stars = [
            blob
            for blob in self._bright_blobs(screenshot)
            if self._is_star(blob)
            and screenshot.color_ratio(blob.rect, *self.YELLOW, label="黄色的星星")
            >= self.MIN_YELLOW
        ]
        return len(stars) >= self.MIN_STARS

    def _is_star(self, blob: Blob) -> bool:
        short, long = sorted((blob.width, blob.height))
        return (
            self.STAR_SIZE[0] <= short
            and long <= self.STAR_SIZE[1]
            and short >= self.MIN_SQUARENESS * long
            and blob.corners == self.CORNERS
            and self.FILL[0] <= blob.fill <= self.FILL[1]
        )

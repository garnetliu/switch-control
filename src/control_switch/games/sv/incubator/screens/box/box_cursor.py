"""BoxCursor：盒子画面里光标停在哪一格。"""

from functools import cache
from pathlib import Path

from control_switch.clients import Screenshot
from control_switch.screens import ValueScreen
from control_switch.types import Rect

from ...config import IncubatorConfig
from ...types import Cursor


class BoxCursor(ValueScreen[Cursor]):
    """光标停稳了，value 是它的位置。

    光标是一个空心的倒三角箭头，能停的位置都是固定的。每个位置框住箭头上下晃动的范围，
    在框里找箭头的模板，取最像并且超过 MIN_SCORE 的位置；拿起、放下、移动的动画中间箭头会消失，这时读不出来。
    """

    description = "盒子的光标"
    # 箭头的模板（从 1080p 截图上裁下来的缩成 720p），透明的地方不比
    ARROW = Path(__file__).with_name("cursor_arrow.png")
    MIN_SCORE = 0.8

    @staticmethod
    @cache
    def _arrow(path: Path) -> Screenshot:
        return Screenshot(path.read_bytes())

    @staticmethod
    @cache
    def _places() -> tuple[tuple[Cursor, Rect], ...]:
        """每个光标能停的位置和找箭头的框：比箭头宽 6 像素、高 17 像素（1080p）。
        盒子相邻两格横向隔 0.0656、纵向隔 0.1167，队伍每一行和盒子每一行一样高。"""
        config = IncubatorConfig
        party = [
            (
                Cursor("party", row, 0),
                ((0.1445, 0.1685 + 0.1167 * row), (0.1872, 0.2435 + 0.1167 * row)),
            )
            for row in range(config.party_rows)
        ]
        slots = [
            (
                Cursor("slots", row, col),
                (
                    (0.2453 + 0.0656 * col, 0.1685 + 0.1167 * row),
                    (0.2880 + 0.0656 * col, 0.2435 + 0.1167 * row),
                ),
            )
            for row in range(config.box_rows)
            for col in range(config.box_columns)
        ]
        # 盒子名、「一览」、「搜寻」
        others = [
            (Cursor("other", 0, 0), ((0.4086, 0.0755), (0.4513, 0.1505))),
            (Cursor("other", 1, 0), ((0.3015, 0.7894), (0.3442, 0.8644))),
            (Cursor("other", 2, 0), ((0.5148, 0.7894), (0.5575, 0.8644))),
        ]
        return (*party, *slots, *others)

    def _locate(self, screenshot: Screenshot) -> Cursor | None:
        """这一张图上光标在哪，找不到箭头返回 None。"""
        arrow = self._arrow(self.ARROW)
        best: tuple[float, Cursor] | None = None
        for cursor, rect in self._places():
            score = screenshot.template_score(rect, arrow, label="盒子光标")
            if score >= self.MIN_SCORE and (best is None or score > best[0]):
                best = (score, cursor)
        return None if best is None else best[1]

    def _read(self, screenshot: Screenshot) -> Cursor | None:
        return self._locate(screenshot)

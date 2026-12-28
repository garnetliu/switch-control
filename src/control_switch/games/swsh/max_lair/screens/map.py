"""Map：路线图。"""

from collections.abc import Mapping
from typing import ClassVar, NamedTuple

from control_switch.clients import Screenshot
from control_switch.types import Hsv, Rect

from ..types import MapType
from .type_icons import TypeIcons


class MapRow(NamedTuple):
    """一张图上读到的第 2 层或者第 3 层。"""

    # 四个节点的属性，从左到右，没读到的是空字符串
    types: tuple[str, ...]
    # 按四个标签的高低看是哪种路线图，第 2 层的才准；四个没有都读到是 None
    map_type: MapType | None


class Map(TypeIcons):
    """左上角有一排红心（还剩几条命）的路线图。开场时镜头从起点往上扫到首领，再回到起点。

    这里只读第 2、3 层，下面的位置是真机上量的，都写成占画面宽、高的比例。
    """

    description = "路线图"
    HEARTS: Rect = ((0.02, 0.035), (0.14, 0.07))
    MIN_RED = 0.1
    # 红色的色相跨过 OpenCV 的两头
    REDS: ClassVar[tuple[tuple[Hsv, Hsv], ...]] = (
        ((0, 150, 150), (8, 255, 255)),
        ((172, 150, 150), (180, 255, 255)),
    )

    # 路线图到这里为止，再往下是一条黑边
    BOTTOM = 0.958

    # 第 2、3 层四个标签在哪四列
    COLUMNS = ((0.15, 0.23), (0.385, 0.475), (0.62, 0.70), (0.85, 0.92))
    # 同一层后面三个标签在最左边那个往上、往下多少以内
    ROW_ABOVE = 0.08
    ROW_BELOW = 0.17
    # 第 2 层最高和最低的标签差多少，三种路线图不一样
    SECOND_HEIGHTS: ClassVar[Mapping[MapType, float]] = {"2x2": 0.127, "2x3": 0.167, "3x2": 0.058}

    def row(self) -> MapRow:
        """这张图上的第 2 层或者第 3 层，看不出是哪一层。最左边的标签没找到时不找后面三个，算四个都没读到。"""
        (left, right), *others = self.COLUMNS
        labels = [self._label(((left, 0.0), (right, self.BOTTOM)))]
        _, position = labels[0]
        if position is None:
            return MapRow(("",) * len(self.COLUMNS), None)
        top = max(position[1] - self.ROW_ABOVE, 0.0)
        bottom = min(position[1] + self.ROW_BELOW, self.BOTTOM)
        labels += [self._label(((left, top), (right, bottom))) for left, right in others]
        heights = [position[1] for _, position in labels if position]
        map_type = None
        if len(heights) == len(self.COLUMNS):
            height = max(heights) - min(heights)
            map_type = min(
                self.SECOND_HEIGHTS, key=lambda kind: abs(self.SECOND_HEIGHTS[kind] - height)
            )
        return MapRow(tuple(type_id for type_id, _ in labels), map_type)

    def _check(self, screenshot: Screenshot) -> bool:
        red = sum(
            screenshot.color_ratio(self.HEARTS, lower, upper, label="路线图的红心")
            for lower, upper in self.REDS
        )
        return red >= self.MIN_RED

"""读路线图第 2 层，判断地图类型。"""

from typing import Any, cast

import cv2

from control_switch.types import Rect
from control_switch.verify import ImageChecker

from .game_config import GameConfig
from .map import MapType
from .session import LairSession


def classify_map_type(config: GameConfig, spread: float) -> MapType:
    """第 2 层四个标签里最高和最低的间距（占画面高度的比例）最接近哪种地图类型。"""
    closest = min(config.path_types, key=lambda standard: abs(standard - spread))
    return cast(MapType, config.path_types[closest])


class LabelFinder:
    """在画面的一块区域里找路线图上的属性标签（图标加文字）。"""

    # 一列里最多找几个标签：第 1、2、3 层
    MAX_LABELS_PER_COLUMN = 3

    def __init__(self, sw: LairSession):
        self._sw = sw

    def icon_height(self, image: ImageChecker) -> int:
        """这张画面上属性图标的高度（像素）。"""
        return max(int(icon.shape[0]) for icon in self._icons(image).values())

    def _icons(self, image: ImageChecker) -> dict[str, Any]:
        """和这张画面一样大小的属性图标。"""
        return self._sw.data.type_icons(image.bgr.shape[0])

    def find(self, image: ImageChecker, rect: Rect) -> list[tuple[str, int]]:
        """区域里所有过线的标签：(属性, 相对区域顶边的纵坐标)，按匹配度从高到低。"""
        return [(type_id, y) for type_id, _, y in self.locate(image, rect)]

    def locate(self, image: ImageChecker, rect: Rect) -> list[tuple[str, int, int]]:
        """区域里所有过线的标签：(属性, 图标左边缘相对区域左边的横坐标, 相对区域顶边的纵坐标)，按匹配度从高到低。

        每个属性图标只匹配一次，从匹配结果里取出多个峰值：取一个最高点，把它上下一个图标高度内
        的结果清掉，再取下一个。不同属性在同一高度上都过线时，留匹配度高的那个。
        """
        config = self._sw.config
        area = cv2.inRange(
            image.crop(rect, "hsv", label="路线图属性标签"),
            config.label_icon_lower,
            config.label_icon_upper,
        )
        candidates: list[tuple[float, str, int, int, int]] = []
        for type_id, icon in self._icons(image).items():
            icon_height = icon.shape[0]
            if area.shape[0] < icon_height or area.shape[1] < icon.shape[1]:
                continue
            result = cv2.matchTemplate(area, icon, cv2.TM_CCOEFF_NORMED)
            for _ in range(self.MAX_LABELS_PER_COLUMN):
                _, score, _, location = cv2.minMaxLoc(result)
                if score < config.label_icon_score:
                    break
                x, y = int(location[0]), int(location[1])
                candidates.append((float(score), type_id, x, y, icon_height))
                result[max(0, y - icon_height) : y + icon_height + 1, :] = -1.0
        found: list[tuple[str, int, int, int]] = []
        for _, type_id, x, y, icon_height in sorted(candidates, reverse=True):
            if all(abs(y - other) > icon_height for _, _, other, _ in found):
                found.append((type_id, x, y, icon_height))
            if len(found) == self.MAX_LABELS_PER_COLUMN:
                break
        return [(type_id, x, y) for type_id, x, y, _ in found]


class MapTypeReader:
    """在一帧里读全第 2 层的四个属性标签，按纵向间距判断地图类型。

    镜头移动很快，一帧识别得越久截到的帧越少，所以分两步找：
    先只在最左一列找标签，上下找满整个画面；找到了，再以它的高度为准，
    在往上 label_rise、往下 label_drop（占画面高度的比例）的一条里找另外三列。四列都是第 2 层的才算数，只看这一帧，不跨帧累计。
    seed 里第 2、3 层每列有哪些属性是已知的，用它逐个判断标签属于第几层。
    """

    def __init__(self, sw: LairSession):
        self._sw = sw
        self._finder = LabelFinder(sw)
        self._allowed: dict[int, list[set[str]]] = {2: [], 3: []}
        if sw.game.maps is not None:
            rentals = sw.data.rental_pokemon()
            for row in (2, 3):
                nodes = sw.game.maps["rows"].get(str(row), [])
                self._allowed[row] = [set(rentals[node["encounter"]]["type_ids"]) for node in nodes]
        # 读出地图类型的那一帧实际找标签的范围：最左一列，加上另外三列的窄条；存判定截图时画出来
        self.rects: tuple[Rect, ...] = ()

    def update(self, image: ImageChecker) -> MapType | None:
        """吃一帧画面；这一帧里第 2 层四列都读到时返回地图类型，否则返回 None。"""
        config = self._sw.config
        height = image.bgr.shape[0]
        columns = config.rects.path_columns
        rise = round(config.label_rise * height)
        drop = round(config.label_drop * height)
        left, right = config.rects.path_first_column
        first: Rect = ((left, 0.0), (right, 1.0))
        for type_id, y in self._finder.find(image, first):
            top = max(y - rise, 0)
            bottom = min(y + drop + self._finder.icon_height(image), height)
            labels = [(0, type_id, y)]
            strips: list[Rect] = []
            for col, (left, right) in enumerate(columns[1:], start=1):
                rect = ((left, top / height), (right, bottom / height))
                strips.append(rect)
                labels.extend(
                    (col, other, top + y2) for other, y2 in self._finder.find(image, rect)
                )
            second = self._second_row(labels, height)
            if len(second) < 4:
                continue
            self.rects = (first, *strips)
            ys = [y for _, y in second.values()]
            return classify_map_type(config, (max(ys) - min(ys)) / height)
        return None

    def _second_row(
        self, labels: list[tuple[int, str, int]], height: int
    ) -> dict[int, tuple[str, int]]:
        """从这一帧的标签里挑出第 2 层的：{列: (属性, 纵坐标)}。

        先按 seed 里这一列第 2、3 层允许的属性逐个判断层号；两层都可能的，
        看它离已经确定的哪一层更近（同一层的高度差不超过 row_max_spread）；
        哪层都不可能或者判断不了的，只丢这一个标签。
        """
        gap = self._sw.config.row_max_spread * height
        known: dict[int, list[int]] = {2: [], 3: []}
        unsure: list[tuple[int, str, int]] = []
        rows: list[tuple[int, int, str, int]] = []
        for col, type_id, y in labels:
            possible = {
                row
                for row in (2, 3)
                if col < len(self._allowed[row]) and type_id in self._allowed[row][col]
            }
            if len(possible) == 1:
                row = possible.pop()
                known[row].append(y)
                rows.append((row, col, type_id, y))
            elif possible:
                unsure.append((col, type_id, y))
        for col, type_id, y in unsure:
            near = [
                row
                for row in (2, 3)
                if known[row] and abs(y - sorted(known[row])[len(known[row]) // 2]) <= gap
            ]
            if len(near) == 1:
                rows.append((near[0], col, type_id, y))
        second = [(col, type_id, y) for row, col, type_id, y in rows if row == 2]
        if not second:
            return {}
        # 同一列有两个都判成第 2 层时，留离第 2 层中间高度最近的
        ys = sorted(y for _, _, y in second)
        middle = ys[len(ys) // 2]
        frame: dict[int, tuple[str, int]] = {}
        for col, type_id, y in second:
            # 离第 2 层中间高度太远的，多半是别的层读错了属性，不要
            if abs(y - middle) > gap:
                continue
            if col not in frame or abs(y - middle) < abs(frame[col][1] - middle):
                frame[col] = (type_id, y)
        return frame

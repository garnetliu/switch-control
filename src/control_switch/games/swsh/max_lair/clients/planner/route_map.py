"""RouteMap：路线图上节点之间怎么连。"""

from collections.abc import Mapping
from itertools import pairwise
from typing import ClassVar

from ...types import MapType


class RouteMap:
    """一种类型的路线图：起点、三层节点、首领。一条路线写成三层各走第几列，从 0 开始。"""

    # 第 1 层、第 2 层的每个节点能走到下一层的哪几列；第 3 层都走到首领
    _LINKS: ClassVar[Mapping[MapType, tuple[tuple[tuple[int, ...], ...], ...]]] = {
        "2x3": (((0, 1), (1, 2, 3)), ((0, 1, 2), (0, 1, 2), (2, 3), (2, 3))),
        "3x2": (((0, 1, 2), (2, 3)), ((0, 1), (0, 1), (0, 1), (1, 2, 3))),
        "2x2": (((0, 1), (2, 3)), ((0, 1), (1, 2, 3), (1, 2, 3), (1, 2, 3))),
    }

    def __init__(self, map_type: MapType):
        self._links = self._LINKS[map_type]

    def paths(self) -> list[tuple[int, int, int]]:
        """全部路线，靠左的在前。"""
        to_second, to_third = self._links
        return [
            (first, second, third)
            for first in range(len(to_second))
            for second in to_second[first]
            for third in to_third[second]
        ]

    def forks(self, path: tuple[int, ...]) -> tuple[int, int, int]:
        """走 path 这条路线时，起点、第 1 层、第 2 层的岔路口各有几条路能选。"""
        to_second, to_third = self._links
        return len(to_second), len(to_second[path[0]]), len(to_third[path[1]])

    @staticmethod
    def positions(path: tuple[int, ...]) -> list[str]:
        """一条路线依次经过的节点和路，写法和 PokemonData.events 的位置一样。"""
        nodes = [f"{row}-{col}" for row, col in enumerate((0, *path, 0))]
        return [place for start, end in pairwise(nodes) for place in (start, f"{start}>{end}")]

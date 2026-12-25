"""ReadMap：开场时看画面读路线图，选好路线。"""

import logging
import time
from collections.abc import Sequence

from control_switch.clients import Memory, ScreenMismatchError, Screenshot, WaitTimeoutError
from control_switch.flows import Flow

from ..clients import MaxLairSwitch, Planner, Reader
from ..screens import DialogBossFound, Fork, Map
from ..session import MaxLairSession
from ..types import TYPE_NAMES, MapType, Node, Route


class ReadMap(Reader[Route], Flow[MaxLairSession, MaxLairSwitch, None]):
    """从选完首发开始，看着镜头从起点往上扫到首领、再回到起点，读每个节点的属性，选好路线，记进 main.toml。

    往上扫时依次读第 2 层、第 3 层，停在首领上读首领，回到起点、到了岔路口再读第 1 层。
    没读到路线图是哪种的抛 ScreenMismatchError。
    已经有路线图的（按 seed 算好的、上一局用了 keep path 的）不读。
    """

    ONE_READER = True

    def __init__(self, sw: MaxLairSession, switch: MaxLairSwitch):
        Flow.__init__(self, sw, switch)
        Reader.__init__(self, switch, sw.run_file)
        # 第 2、3 层四个节点的属性，从左到右，没读到的是空字符串
        self._second = [""] * len(Map.COLUMNS)
        self._third = [""] * len(Map.COLUMNS)
        # 首领的属性，镜头还没停在首领上是 None，停了但没读到是空字符串
        self._boss_type: str | None = None
        self._map_type: MapType | None = None

    def run(self) -> None:
        run_file = self._sw.run_file
        if run_file.route is None and (route := self.read()) is not None:
            run_file.save_route(route)
            logging.info("看画面读完了路线图")

    def _read_memory(self, memory: Memory) -> Route:
        """读得到 seed 的选首发时就算好了，到这里还没有路线图的是没读到 seed，看画面读。"""
        return self._read_screen()

    def _read_screen(self) -> Route:
        map_, boss_found, fork = Map(), DialogBossFound(), Fork()
        # 出错时存下来看哪里读错了
        screenshots: list[Screenshot] = []
        deadline = time.monotonic() + fork.timeout
        # 不用 wait_for：岔路口出现之前，每张路线图都要读
        while True:
            screenshot = self._grab()
            if map_.matches(screenshot):
                screenshots.append(screenshot)
                if fork.matches(screenshot):
                    break
                if not self._boss_type and boss_found.matches(screenshot):
                    self._boss_type = boss_found.boss_type()
                elif self._boss_type is None:
                    # 停过首领之后镜头往回走，看到的都读过了，不再读
                    self._read_layers(map_)
            if time.monotonic() >= deadline:
                raise WaitTimeoutError(
                    f"等了 {fork.timeout} 秒，没有等到：{fork.description}",
                    fork.description,
                    [*screenshots, screenshot],
                )
            self._sw.pause(self._sw.config.capture_interval)
        if self._map_type is None:
            raise ScreenMismatchError("没有读到路线图是哪种", map_.description, screenshots)
        # PyCharm 排除 None 之后把 MapType 认成 str，这一句不让它检查
        # noinspection PyTypeChecker
        return self._route(self._map_type, fork.first_types())

    def _read_layers(self, map_: Map) -> None:
        """读这张图上的第 2 层或者第 3 层。"""
        row = map_.row()
        # 先看到的是第 2 层；同一个位置的属性有一个不一样，就是到了第 3 层
        if any(self._third) or any(
            new and old and new != old for new, old in zip(row.types, self._second, strict=True)
        ):
            self._third = self._merge(self._third, row.types)
        else:
            self._second = self._merge(self._second, row.types)
            if row.map_type is not None:
                self._map_type = row.map_type

    @staticmethod
    def _merge(layer: Sequence[str], types: Sequence[str]) -> list[str]:
        """这一层加上刚读到的：读到几个写几个，没读到的留着原来的。"""
        return [new or old for new, old in zip(types, layer, strict=True)]

    def _route(self, map_type: MapType, first: tuple[str, ...]) -> Route:
        """读到的路线图，和按节点的属性选的路线。没读到的节点属性是空字符串。"""
        types = (first, self._second, self._third)
        data = self._sw.pokemon
        boss = data.find_boss(self._sw.run_file.round_boss)
        return Route(
            seed=None,
            map_type=map_type,
            layout=None,
            boss_type=TYPE_NAMES.get(self._boss_type or ""),
            path=Planner(data).choose_path(boss, map_type, types),
            nodes=tuple(tuple(Node(TYPE_NAMES.get(name, "")) for name in row) for row in types),
        )

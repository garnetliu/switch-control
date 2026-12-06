"""run_plan.select_route：开场镜头里选路线，看 sw.has_memory 和有没有 seed 决定按 seed 还是按画面。

读地图的两个类（run_plan 模块里的 MapTypeReader、RouteMapReader）换成假的，哪个被用了、哪个不该用都看得出来。
开场镜头的截图函数换成一个交几张假画面的函数。
"""

import importlib
from collections.abc import Callable
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from control_switch.games.swsh.lair.screen_readers import ScreenMap
from control_switch.games.swsh.lair.session import LairSession

run_plan: ModuleType = importlib.import_module("control_switch.games.swsh.lair.run_plan")

SessionFactory = Callable[..., LairSession]
PrepareRun = Callable[..., Any]


class FakeMapTypeReader:
    """代替 MapTypeReader（按 seed 的那条路）：每帧都认出来是 2x2，记下用过。"""

    used = 0

    def __init__(self, sw: object) -> None:
        FakeMapTypeReader.used += 1

    def update(self, image: object) -> str | None:
        return "2x2"


class FakeRouteMapReader:
    """代替 RouteMapReader（按画面的那条路）：读到 2x2，每层的属性都是 steel，记下用过。"""

    used = 0

    def __init__(self, sw: object) -> None:
        FakeRouteMapReader.used += 1

    def update(self, image: object) -> str | None:
        return "2x2"

    def result(self) -> ScreenMap:
        types: dict[str, list[str | None]] = {
            "1": ["steel"] * 2,
            "2": ["steel"] * 4,
            "3": ["steel"] * 4,
        }
        return ScreenMap(type="2x2", types=types)  # type: ignore[arg-type]


@pytest.fixture
def readers_used(monkeypatch: pytest.MonkeyPatch) -> type[FakeRouteMapReader]:
    """两个读地图的类换成假的，用过的次数清零。返回按画面的那个类（按 seed 的用 FakeMapTypeReader.used 看）。"""
    FakeMapTypeReader.used = 0
    FakeRouteMapReader.used = 0
    monkeypatch.setattr(run_plan, "MapTypeReader", FakeMapTypeReader)
    monkeypatch.setattr(run_plan, "RouteMapReader", FakeRouteMapReader)
    return FakeRouteMapReader


def scan(sw: LairSession, on_frame: Callable[[Any], object]) -> Any:
    """代替开场镜头的截图函数：交一帧给 on_frame，返回「路线图出现时那一帧」（能存图的假对象）。"""
    on_frame(object())
    return SimpleNamespace(save=lambda path: Path(path).write_bytes(b"picture"))


def test_select_route_without_memory_reads_whole_map_by_screen(
    make_lair_session_without_memory: SessionFactory, readers_used: type[FakeRouteMapReader]
) -> None:
    """没破解：用按画面的 RouteMapReader，不碰 MapTypeReader；选了路线，返回 True，maps 的类型是画面上的 2x2。"""
    sw = make_lair_session_without_memory()
    sw.game.boss = "tapu-lele"
    assert run_plan.select_route(sw, scan) is True
    assert readers_used.used == 1
    assert FakeMapTypeReader.used == 0
    assert sw.game.maps is not None
    assert sw.game.maps["type"] == "2x2"
    assert sw.game.maps["route"][0] == [0, 0]
    assert sw.game.maps["route"][-1] == [4, 0]


def test_select_route_with_memory_but_no_seed_reads_by_screen(
    make_lair_session: SessionFactory, readers_used: type[FakeRouteMapReader]
) -> None:
    """能读内存但没有 seed（game.seed 是 None）：同样按画面读整张图，不碰 MapTypeReader，返回 True。"""
    sw = make_lair_session()
    sw.game.seed = None
    sw.game.boss = "tapu-lele"
    assert run_plan.select_route(sw, scan) is True
    assert readers_used.used == 1
    assert FakeMapTypeReader.used == 0


def test_select_route_with_memory_and_seed_only_checks_map_type(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    readers_used: type[FakeRouteMapReader],
) -> None:
    """能读内存、有 seed：只用 MapTypeReader 对一下地图类型，不碰 RouteMapReader；类型和 seed 算的一样（2x2）、
    已经有路线：返回 False，路线不变。
    """
    sw = make_lair_session()
    prepare_run(sw)
    assert sw.game.maps is not None
    route = [list(node) for node in sw.game.maps["route"]]
    assert run_plan.select_route(sw, scan) is False
    assert FakeMapTypeReader.used == 1
    assert readers_used.used == 0
    assert sw.game.maps["route"] == route

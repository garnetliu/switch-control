"""lair/run_plan.py：在大厅菜单读 seed，把这一局要做的选择一次算好写进状态文件（任务 11）。

放在 steps 目录里是为了用这里 conftest 的 starters（路上的事件表换成固定的一份）。
游戏里的数据都走 readers：用 monkeypatch 换掉 readers 模块上的 read_seed、read_rentals。
基准 seed 的图：2x2，布局 4，首发流氓熊猫，路线 斧牙龙 → 龟足巨铠 → 狃拉；首领 tapu-lele 时三关都不换
（期望值是改动前 upstream.plan_swaps 算出来的）；选「不指定」时首领按 seed 算是 moltres，首发电蜘蛛，
路线 (1,1) → (2,2) → (3,2)，三关也都不换。
"""

import importlib
import logging
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from control_switch.device import Devices
from control_switch.games.swsh.lair.game_state import GameState
from control_switch.games.swsh.lair.lair import Lair
from control_switch.games.swsh.lair.session import LairSession
from control_switch.games.swsh.lair.snapshot import Choice
from control_switch.settings import build_settings


def run_plan_module() -> ModuleType:
    """lair/run_plan.py 这个模块（用到的时候才导入，实现没做时只有用到它的用例失败）。"""
    return importlib.import_module("control_switch.games.swsh.lair.run_plan")


readers: ModuleType = importlib.import_module("control_switch.games.swsh.lair.readers")

SEED = 3076008315599927110
SessionFactory = Callable[..., LairSession]
Starters = Callable[..., Lair]

ROUTE = [[0, 0], [1, 1], [2, 2], [3, 1], [4, 0]]
THREE_KEEPS = [("catch", False), ("catch", False), ("catch", False)]


class FakeReads:
    """代替 readers.read_seed、readers.read_rentals：记下被调用的函数名，seed 是基准 seed。"""

    def __init__(self) -> None:
        self.seed = SEED
        self.calls: list[str] = []

    def read_seed(self, sw: object) -> int:
        self.calls.append("read_seed")
        return self.seed

    def read_rentals(self, sw: object) -> list[str]:
        self.calls.append("read_rentals")
        raise AssertionError("开局算整局时不读选宝可梦界面上的三只")


@pytest.fixture
def reads(monkeypatch: pytest.MonkeyPatch) -> FakeReads:
    fake = FakeReads()
    monkeypatch.setattr(readers, "read_seed", fake.read_seed)
    monkeypatch.setattr(readers, "read_rentals", fake.read_rentals)
    return fake


def logged(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records]


@pytest.fixture
def sw_without_memory(
    lair_root: Path, make_screen: Callable[..., Any], controller: Any
) -> LairSession:
    """没有 memory 的机器（settings 里 memory 是 none）上的 LairSession，has_memory 是 False。"""
    devices = Devices(make_screen([b"img"]), controller, None)
    sw = LairSession(build_settings({"memory": "none"}), devices)
    assert sw.has_memory is False
    return sw


def test_plan_run_without_memory_only_logs_and_leaves_state_unchanged(
    sw_without_memory: LairSession, reads: FakeReads, caplog: pytest.LogCaptureFixture
) -> None:
    """不能读内存：只记一行日志「读不了内存，开局不算整局」，game.planned、seed、地图都不变，一次内存都不读。"""
    caplog.set_level(logging.DEBUG)
    sw = sw_without_memory
    sw.game.planned = [("catch", True)]
    run_plan_module().plan_run(sw, "tapu-lele")
    assert reads.calls == []
    assert sw.game.planned == [("catch", True)]
    assert sw.game.seed is None
    assert sw.game.maps is None
    assert "读不了内存，开局不算整局" in logged(caplog)


def test_plan_run_reads_seed_once_and_stores_whole_run_plan_and_saves(
    make_lair_session: SessionFactory,
    starters: Starters,
    reads: FakeReads,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """能读内存、不沿用：读一次 seed（不读租借），game.candidates 是算出来的前 3 只，rental_pool、
    maps（2x2、布局 4、路线）、lock_pokemon_index（首发第 1 位）、planned（三关都不换）都设好，并且存档；
    日志里列出整局的选择（沿用原来那行「按 seed 推的三关换法」的文字）。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    lair = starters(sw)
    run_plan_module().plan_run(sw, "tapu-lele")
    assert reads.calls == ["read_seed"]
    assert sw.game.seed == SEED
    assert sw.game.boss == "tapu-lele"
    assert sw.game.candidates == ["pangoro", "galvantula", "maractus"]
    assert sw.game.rental_pool == lair.candidates()
    assert sw.game.lock_pokemon_index == 0
    assert sw.game.maps is not None
    assert sw.game.maps["type"] == "2x2"
    assert sw.game.maps["layout"] == 4
    assert sw.game.maps["route"] == ROUTE
    assert sw.game.planned == THREE_KEEPS
    saved = GameState(sw.config, sw.game.state_file)
    assert saved.planned == THREE_KEEPS
    assert saved.candidates == ["pangoro", "galvantula", "maractus"]
    assert saved.lock_pokemon_index == 0
    assert saved.maps is not None
    assert saved.maps["route"] == ROUTE
    assert any("按 seed 推的三关换法：不换、不换、不换" in message for message in logged(caplog))


def test_plan_run_keeps_locked_run_without_recalculating(
    make_lair_session: SessionFactory,
    starters: Starters,
    reads: FakeReads,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """锁定了这张图、首领和 seed 都对得上：读一次 seed，不重算，planned、地图、首发都不变，
    日志是「锁定了这张图，沿用上一局的选择」。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    starters(sw)
    run_plan_module().plan_run(sw, "tapu-lele")
    sw.game.lock_path = True
    sentinel: list[Choice] = [("scientist", True), ("catch", True)]
    sw.game.planned = list(sentinel)
    maps_before = sw.game.maps
    reads.calls.clear()
    run_plan_module().plan_run(sw, "tapu-lele")
    assert reads.calls == ["read_seed"]
    assert sw.game.planned == sentinel
    assert sw.game.maps is maps_before
    assert sw.game.lock_pokemon_index == 0
    assert "锁定了这张图，沿用上一局的选择" in logged(caplog)


def test_plan_run_with_unspecified_boss_computes_boss_from_seed(
    make_lair_session: SessionFactory,
    starters: Starters,
    reads: FakeReads,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """boss 是 None（选的是不指定）：首领按 seed 算（基准 seed 是 moltres），记进 game.boss，
    日志照原来的「选的是不指定，按 seed 算这一局的首领是…」；首发第 2 位电蜘蛛，路线 (1,1) → (2,2) → (3,2)，
    planned 三关都不换。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    starters(sw)
    run_plan_module().plan_run(sw, None)
    assert sw.game.boss == "moltres"
    assert sw.game.lock_pokemon_index == 1
    assert sw.game.maps is not None
    assert sw.game.maps["route"] == [[0, 0], [1, 1], [2, 2], [3, 2], [4, 0]]
    assert sw.game.planned == THREE_KEEPS
    assert any("选的是不指定，按 seed 算这一局的首领是" in message for message in logged(caplog))

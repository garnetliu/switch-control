"""steps.battle 在没破解的机器上（没有 seed）读到对手之后：对手记进路线图这一关，第 4 场首领不知道时记进 game.boss。"""

import importlib
from collections.abc import Callable
from types import ModuleType
from typing import Any

import pytest

from control_switch.games.swsh.lair.map import Maps
from control_switch.games.swsh.lair.readers import TeamStatus
from control_switch.games.swsh.lair.session import LairSession

module: ModuleType = importlib.import_module("control_switch.games.swsh.lair.steps.battle")
readers: ModuleType = importlib.import_module("control_switch.games.swsh.lair.readers")

SessionFactory = Callable[..., LairSession]
TEAM = ["pangoro", "maractus", "galvantula", "cofagrigus"]


@pytest.fixture
def opponent(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """readers.read_team 给 TEAM 四只满血，readers.read_opponent 给 opponent[0]。"""
    monkeypatch.setattr(
        readers,
        "read_team",
        lambda sw: TeamStatus(team=[(name, 1.0) for name in TEAM], own_pp=[10, 10, 10, 10]),
    )
    holder = ["fraxure"]
    monkeypatch.setattr(readers, "read_opponent", lambda sw: holder[0])
    return holder


def screen_maps(encounter: str = "") -> Maps:
    """没破解读出来的路线图：节点只有属性，encounter 是空的（或 encounter）；路线 (1,0) → (2,1) → (3,2)，走到第 1 个节点。"""
    rows: Any = {
        row: [{"col": col, "type": "normal", "encounter": encounter} for col in range(4)]
        for row in ("1", "2", "3")
    }
    return Maps(
        type="2x2",
        layout=None,
        rows=rows,
        route=[[0, 0], [1, 0], [2, 1], [3, 2], [4, 0]],
        current_index=1,
    )


def test_create_war_records_opponent_into_route_map_stage(
    make_lair_session_without_memory: SessionFactory, opponent: list[str]
) -> None:
    """没有 seed、不是第 4 场：读到的对手写进路线图这一关（第 1 层第 1 列）的 encounter，其他节点不动。"""
    sw = make_lair_session_without_memory()
    sw.game.team = [(name, 1.0) for name in TEAM]
    sw.game.num_caught = 0
    sw.game.maps = screen_maps()
    module._create_war(sw)
    rows = sw.game.maps["rows"]
    assert rows["1"][0]["encounter"] == "fraxure"
    assert [node["encounter"] for node in rows["1"][1:]] == ["", "", ""]
    assert all(node["encounter"] == "" for node in rows["2"] + rows["3"])


def test_create_war_does_not_overwrite_encounter_already_recorded(
    make_lair_session_without_memory: SessionFactory, opponent: list[str]
) -> None:
    """路线图这一关的 encounter 已经有了（能读内存的按 seed 算好的）：读到的对手不改它。"""
    sw = make_lair_session_without_memory()
    sw.game.team = [(name, 1.0) for name in TEAM]
    sw.game.num_caught = 0
    sw.game.maps = screen_maps(encounter="slowbro")
    module._create_war(sw)
    assert sw.game.maps["rows"]["1"][0]["encounter"] == "slowbro"


def test_create_war_records_boss_when_unknown_in_fourth_battle(
    make_lair_session_without_memory: SessionFactory, opponent: list[str]
) -> None:
    """第 4 场、game.boss 是空字符串（选的是「不指定」）：读到的对手记进 game.boss；路线图不动。"""
    opponent[0] = "yveltal"
    sw = make_lair_session_without_memory()
    sw.game.team = [(name, 1.0) for name in TEAM]
    sw.game.num_caught = 3
    sw.game.boss = ""
    sw.game.maps = screen_maps()
    module._create_war(sw)
    assert sw.game.boss == "yveltal"
    assert all(node["encounter"] == "" for nodes in sw.game.maps["rows"].values() for node in nodes)


def test_create_war_keeps_known_boss_in_fourth_battle(
    make_lair_session_without_memory: SessionFactory, opponent: list[str]
) -> None:
    """第 4 场、game.boss 已知：game.boss 不改。"""
    opponent[0] = "yveltal"
    sw = make_lair_session_without_memory()
    sw.game.team = [(name, 1.0) for name in TEAM]
    sw.game.num_caught = 3
    sw.game.boss = "xerneas"
    sw.game.maps = screen_maps()
    module._create_war(sw)
    assert sw.game.boss == "xerneas"

"""lair/run_plan.py 里没破解的机器（has_memory 是 False，没有 seed）按画面算的部分，
和两种机器分流的函数：plan_run 的首领、plan_starter、plan_route_by_screen、decide_catch、decide_scientist、
seen_pokemon、scoring_boss。

首领是 tapu-lele（lair_root 设的）；game.boss 是空字符串表示首领还不知道，算分时当成水君（suicune）。
租借宝可梦对首领的分（Scorer.starter_score，用现有的 Scorer 跑出来的）：
tapu-lele：pangoro 3.64、rhydon 4.14、maractus 3.08；suicune：pangoro 3.41、rhydon 2.53、maractus 5.33。
"""

import importlib
import logging
from collections.abc import Callable
from types import ModuleType
from typing import Any

import pytest

from control_switch.games.swsh.lair import upstream
from control_switch.games.swsh.lair.plan import paths
from control_switch.games.swsh.lair.screen_readers import ScreenMap
from control_switch.games.swsh.lair.session import LairSession

run_plan: ModuleType = importlib.import_module("control_switch.games.swsh.lair.run_plan")

SessionFactory = Callable[..., LairSession]
SHOWN = ["pangoro", "rhydon", "maractus"]
TEAM = ["pangoro", "maractus", "galvantula", "cofagrigus"]
UNKNOWN = "不知道"


def messages(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records]


# ---------------------------------------------------------------- 首领


def test_assumed_boss_is_suicune_and_unknown_boss_is_empty_string() -> None:
    """选「不指定」时算分当成水君，game.boss 用空字符串表示还不知道首领。"""
    assert run_plan.ASSUMED_BOSS == "suicune"
    assert run_plan.UNKNOWN_BOSS == ""


def test_scoring_boss_is_game_boss_when_known_and_suicune_when_unknown(
    make_lair_session_without_memory: SessionFactory,
) -> None:
    """scoring_boss：game.boss 是 yveltal 就是 yveltal；是空字符串（不知道）就是 suicune，game.boss 本身不变。"""
    sw = make_lair_session_without_memory()
    sw.game.boss = "yveltal"
    assert run_plan.scoring_boss(sw) == "yveltal"
    sw.game.boss = ""
    assert run_plan.scoring_boss(sw) == "suicune"
    assert sw.game.boss == ""


@pytest.mark.parametrize(("boss", "recorded"), [("yveltal", "yveltal"), (None, "")])
def test_plan_run_without_memory_records_boss_and_leaves_rest_unchanged(
    make_lair_session_without_memory: SessionFactory, boss: str | None, recorded: str
) -> None:
    """plan_run 没破解：指定了首领 game.boss 就是它（不管存档里原来是谁），选「不指定」记成空字符串；
    seed、地图、整局的选择都不变。
    """
    sw = make_lair_session_without_memory()
    sw.game.boss = "tapu-lele"
    sw.game.planned = [("catch", True)]
    run_plan.plan_run(sw, boss)
    assert sw.game.boss == recorded
    assert sw.game.seed is None
    assert sw.game.maps is None
    assert sw.game.planned == [("catch", True)]


# ---------------------------------------------------------------- plan_starter


def test_plan_starter_with_memory_does_nothing(
    make_lair_session: SessionFactory,
) -> None:
    """plan_starter 能读内存：首发开局已经按 seed 选好了，这里什么都不改（候选、选中的下标、队伍、整局的选择）。"""
    sw = make_lair_session()
    sw.game.candidates = ["a", "b", "c"]
    sw.game.lock_pokemon_index = 2
    sw.game.team = [("a", 0.5)]
    sw.game.planned = [("catch", True)]
    run_plan.plan_starter(sw, SHOWN)
    assert sw.game.candidates == ["a", "b", "c"]
    assert sw.game.lock_pokemon_index == 2
    assert sw.game.team == [("a", 0.5)]
    assert sw.game.planned == [("catch", True)]


def test_plan_starter_without_memory_selects_highest_and_records_state(
    make_lair_session_without_memory: SessionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """plan_starter 没破解、首领 tapu-lele：选 rhydon（4.14，第 2 只）；候选记成读到的三只，lock_pokemon_index 是 1，
    game.team 是 [("rhydon", 1.0)]（第一场战斗开始前就有自己），整局的选择清空；日志写三只的分数。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session_without_memory()
    sw.game.boss = "tapu-lele"
    sw.game.planned = [("catch", True)]
    run_plan.plan_starter(sw, SHOWN)
    assert sw.game.candidates == SHOWN
    assert sw.game.lock_pokemon_index == 1
    assert sw.game.team == [("rhydon", 1.0)]
    assert sw.game.planned == []
    text = "\n".join(messages(caplog))
    for score in ("3.64", "4.14", "3.08"):
        assert score in text


def test_plan_starter_without_memory_scores_unknown_boss_as_suicune(
    make_lair_session_without_memory: SessionFactory,
) -> None:
    """plan_starter 没破解、首领不知道（game.boss 是空字符串）：按水君算，选 maractus（5.33，第 3 只）；game.boss 不变。"""
    sw = make_lair_session_without_memory()
    sw.game.boss = ""
    run_plan.plan_starter(sw, SHOWN)
    assert sw.game.lock_pokemon_index == 2
    assert sw.game.team == [("maractus", 1.0)]
    assert sw.game.boss == ""


def test_plan_starter_without_memory_skips_unreadable_card(
    make_lair_session_without_memory: SessionFactory,
) -> None:
    """plan_starter 没破解：第 1 格认不出（""），在 pangoro 和 rhydon 里选 rhydon（第 3 只）。"""
    sw = make_lair_session_without_memory()
    sw.game.boss = "tapu-lele"
    run_plan.plan_starter(sw, ["", "pangoro", "rhydon"])
    assert sw.game.lock_pokemon_index == 2
    assert sw.game.team == [("rhydon", 1.0)]


def test_plan_starter_without_memory_selects_first_and_own_is_unknown_when_nothing_readable(
    make_lair_session_without_memory: SessionFactory,
) -> None:
    """plan_starter 没破解：三只都认不出：选第一只（下标 0），自己是谁不知道，game.team 是 [("不知道", 1.0)]。"""
    sw = make_lair_session_without_memory()
    sw.game.boss = "tapu-lele"
    run_plan.plan_starter(sw, ["", "", ""])
    assert sw.game.lock_pokemon_index == 0
    assert sw.game.team == [(UNKNOWN, 1.0)]


def test_plan_starter_without_memory_clears_rental_pool(
    make_lair_session_without_memory: SessionFactory,
) -> None:
    """plan_starter 没破解：没有 seed 算出的六只租借，rental_pool 清空（不留上一局按 seed 算的）。"""
    sw = make_lair_session_without_memory()
    sw.game.rental_pool = ["a", "b", "c", "d", "e", "f"]
    run_plan.plan_starter(sw, SHOWN)
    assert sw.game.rental_pool == []


# ---------------------------------------------------------------- fill_missing_layout


def maps_without_layout() -> Any:
    return {
        "type": "2x2",
        "layout": None,
        "rows": {},
        "route": [[0, 0]],
        "current_index": 0,
    }


def test_fill_missing_layout_with_memory_and_seed_fills_layout_from_seed(
    make_lair_session: SessionFactory,
) -> None:
    """能读内存、有 seed（基准 seed，布局 4）：旧存档里路线图没有布局编号，按 seed 补上 4。"""
    sw = make_lair_session()
    sw.game.seed = 3076008315599927110
    sw.game.maps = maps_without_layout()
    run_plan.fill_missing_layout(sw)
    assert sw.game.maps is not None
    assert sw.game.maps["layout"] == 4


def test_fill_missing_layout_without_memory_leaves_layout_unknown(
    make_lair_session_without_memory: SessionFactory,
) -> None:
    """没破解：算不出布局，布局还是 None。"""
    sw = make_lair_session_without_memory()
    sw.game.maps = maps_without_layout()
    run_plan.fill_missing_layout(sw)
    assert sw.game.maps is not None
    assert sw.game.maps["layout"] is None


def test_fill_missing_layout_keeps_existing_layout(make_lair_session: SessionFactory) -> None:
    """已经有布局编号：不改。"""
    sw = make_lair_session()
    sw.game.seed = 3076008315599927110
    maps = maps_without_layout()
    maps["layout"] = 2
    sw.game.maps = maps
    run_plan.fill_missing_layout(sw)
    assert maps["layout"] == 2


# ---------------------------------------------------------------- plan_route_by_screen


def screen_map(map_type: str, target: tuple[tuple[int, int], ...]) -> ScreenMap:
    """target 经过的三个节点是 steel（对 tapu-lele 和水君平均分都最高），其余是 fighting（对 tapu-lele 最低）。
    第 1 层第 2 个节点没读到（None）。
    """
    types: dict[str, list[str | None]] = {
        "1": ["fighting", None],
        "2": ["fighting"] * 4,
        "3": ["fighting"] * 4,
    }
    for row, col in target:
        types[str(row)][col] = "steel"
    return ScreenMap(type=map_type, types=types)  # type: ignore[arg-type]


@pytest.mark.parametrize("map_type", ["2x2", "2x3", "3x2"])
def test_plan_route_by_screen_selects_best_route_and_writes_maps(
    make_lair_session_without_memory: SessionFactory, map_type: str
) -> None:
    """plan_route_by_screen：只有 paths() 里第 4 条路线的三个节点是 steel，选的就是这一条：
    route 是 [[0,0], 这三个节点, [4,0]]；maps 的类型是画面上的，每层节点的属性是读到的（没读到的是 ""），
    encounter 都是空的，layout 是 None，current_index 是 0。
    """
    target = paths(map_type)[3]
    sw = make_lair_session_without_memory()
    sw.game.boss = "tapu-lele"
    run_plan.plan_route_by_screen(sw, screen_map(map_type, target))
    maps = sw.game.maps
    assert maps is not None
    assert maps["type"] == map_type
    assert maps["route"] == [[0, 0], *([row, col] for row, col in target), [4, 0]]
    assert maps["current_index"] == 0
    assert maps["layout"] is None
    assert [node["type"] for node in maps["rows"]["1"]] == [
        "fighting" if (1, 0) not in target else "steel",
        "",
    ]
    assert all(node["encounter"] == "" for nodes in maps["rows"].values() for node in nodes)
    assert [len(maps["rows"][row]) for row in ("1", "2", "3")] == [2, 4, 4]


def test_plan_route_by_screen_logs_score_of_chosen_route(
    make_lair_session_without_memory: SessionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """plan_route_by_screen：日志写「按画面算」和路线分（6 × 钢属性的平均分 = 26.83）。"""
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session_without_memory()
    sw.game.boss = "tapu-lele"
    run_plan.plan_route_by_screen(sw, screen_map("2x2", paths("2x2")[3]))
    assert any("按画面算" in m and "26.83" in m for m in messages(caplog))
    assert sw.game.route_score == pytest.approx(26.83, abs=0.01)


def test_plan_route_by_screen_records_boss_type_in_maps(
    make_lair_session_without_memory: SessionFactory,
) -> None:
    """plan_route_by_screen：读到的首领属性（ScreenMap.boss，这里是 flying）记进 game.maps。
    假设的键名是 maps["boss_type"]（约定只说「写进 game.maps」，没写键名）。
    """
    sw = make_lair_session_without_memory()
    sw.game.boss = "tapu-lele"
    seen = screen_map("2x3", paths("2x3")[3])
    run_plan.plan_route_by_screen(sw, ScreenMap(type=seen.type, types=seen.types, boss="flying"))
    maps: Any = sw.game.maps
    assert maps["boss_type"] == "flying"


def test_plan_run_without_memory_clears_old_boss_records_when_boss_changes(
    make_lair_session_without_memory: SessionFactory,
) -> None:
    """plan_run 没破解：配置的首领从 xerneas 换成 yveltal 时，上一只首领的记录要清掉：
    lock_results、caught_total、shinies 都是空的（和能读内存时 check_keep 清的一样）。
    """
    sw = make_lair_session_without_memory()
    sw.game.boss = "xerneas"
    sw.game.lock_results = [True, False]
    sw.game.caught_total = 5
    sw.game.shinies = [{"time": "t", "round": 1, "stage": 1, "pokemon": "x"}]  # type: ignore[list-item]
    run_plan.plan_run(sw, "yveltal")
    assert sw.game.boss == "yveltal"
    assert sw.game.lock_results == []
    assert sw.game.caught_total == 0
    assert sw.game.shinies == []


# ---------------------------------------------------------------- decide_catch：两种机器分流


def screen_team(sw: LairSession, hps: list[float], own: str = "pangoro") -> None:
    sw.game.team = [(name, hp) for name, hp in zip([own, *TEAM[1:]], hps)]


def test_decide_catch_without_memory_decides_by_screen(
    make_lair_session_without_memory: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """没破解：decide_catch 按 game.team 里读到的队伍和血量现算（刚抓到 rhydon 比 pangoro 强，换），
    分是 upstream.decide_catch_now 的；不调要 Walker 的 walker_now；日志写「按画面算」。
    """
    caplog.set_level(logging.DEBUG)

    def forbid(*args: object) -> object:
        raise AssertionError("没破解不该按 seed 推")

    monkeypatch.setattr(run_plan, "walker_now", forbid)
    sw = make_lair_session_without_memory()
    sw.game.boss = "tapu-lele"
    screen_team(sw, [1.0] * 4)
    decision = run_plan.decide_catch(sw, "rhydon")
    assert decision.take is True
    assert decision.scores["换"] == pytest.approx(9.087723295557533)
    assert decision.scores["不换"] == pytest.approx(8.585583058900703)
    assert any("按画面算" in m for m in messages(caplog))


def test_decide_catch_with_memory_decides_by_seed_not_by_screen(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """能读内存：decide_catch 走按 seed 的（算不出来按不换），不调 upstream.decide_catch_now。"""

    def forbid(*args: object) -> object:
        raise AssertionError("能读内存不该按画面算")

    monkeypatch.setattr(upstream, "decide_catch_now", forbid)
    sw = make_lair_session()
    screen_team(sw, [1.0] * 4)
    assert run_plan.decide_catch(sw, "rhydon").take is False


@pytest.mark.parametrize(("own_hp", "take"), [(0.2, True), (0.9, False)])
def test_decide_catch_without_memory_treats_unknown_own_as_unreadable_caught(
    make_lair_session_without_memory: SessionFactory, own_hp: float, take: bool
) -> None:
    """没破解、自己是谁不知道（game.team[0] 是「不知道」）：算不了换成 rhydon 之后的分，
    按读不出刚抓到的是谁：自己血最少（0.2，队友 0.9）才换，自己 0.9、队友 0.5 不换。
    """
    sw = make_lair_session_without_memory()
    sw.game.boss = "tapu-lele"
    hps = [own_hp, 0.9, 0.9, 0.9] if take else [own_hp, 0.5, 0.9, 0.9]
    screen_team(sw, hps, own=UNKNOWN)
    decision = run_plan.decide_catch(sw, "rhydon")
    assert decision.take is take
    assert decision.scores == {}


# ---------------------------------------------------------------- decide_scientist：两种机器分流


def test_decide_scientist_without_memory_swaps_and_own_becomes_unknown(
    make_lair_session_without_memory: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """没破解、自己是 pyukumuku（最弱）：换；换了以后自己是谁不知道（own_after 是「不知道」），记进决定（record），
    没有预期的整个队伍（expected_team 是 None）；不调 walker_by_seed；日志写「按画面算」。
    """
    caplog.set_level(logging.DEBUG)

    def forbid(*args: object) -> object:
        raise AssertionError("没破解不该按 seed 推")

    monkeypatch.setattr(run_plan, "walker_by_seed", forbid)
    sw = make_lair_session_without_memory()
    sw.game.boss = "tapu-lele"
    screen_team(sw, [1.0] * 4, own="pyukumuku")
    choice = run_plan.decide_scientist(sw)
    assert choice.take is True
    assert choice.own_after == UNKNOWN
    assert choice.record is True
    assert choice.expected_team is None
    assert any("按画面算" in m for m in messages(caplog) + [choice.who])


def test_decide_scientist_without_memory_declines_when_own_is_strongest(
    make_lair_session_without_memory: SessionFactory,
) -> None:
    """没破解、自己是 copperajah（最强）：不换，own_after 是 None。"""
    sw = make_lair_session_without_memory()
    sw.game.boss = "tapu-lele"
    screen_team(sw, [1.0] * 4, own="copperajah")
    choice = run_plan.decide_scientist(sw)
    assert choice.take is False
    assert choice.own_after is None


def test_decide_scientist_without_memory_declines_when_own_is_unknown(
    make_lair_session_without_memory: SessionFactory,
) -> None:
    """没破解、自己是谁不知道（上一次研究员换过、还没打下一场）：不换。"""
    sw = make_lair_session_without_memory()
    screen_team(sw, [1.0] * 4, own=UNKNOWN)
    assert run_plan.decide_scientist(sw).take is False


def test_decide_scientist_with_memory_does_not_decide_by_screen(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """能读内存：decide_scientist 走按 seed 的，不调 upstream.decide_scientist_now 和 guess_scientist_offer。"""

    def forbid(*args: object) -> object:
        raise AssertionError("能读内存不该按画面算")

    monkeypatch.setattr(upstream, "decide_scientist_now", forbid)
    monkeypatch.setattr(upstream, "guess_scientist_offer", forbid)
    sw = make_lair_session()
    screen_team(sw, [1.0] * 4, own="pyukumuku")
    assert run_plan.decide_scientist(sw).take is False


# ---------------------------------------------------------------- seen_pokemon


def test_seen_pokemon_collects_candidates_team_caught_and_route_opponents(
    make_lair_session_without_memory: SessionFactory,
) -> None:
    """seen_pokemon：选宝可梦界面的三只、现在的队伍、抓到的、路线图上已经记着的对手；空字符串和「不知道」不算。"""
    sw = make_lair_session_without_memory()
    sw.game.candidates = ["pangoro", "rhydon", ""]
    sw.game.team = [(UNKNOWN, 1.0), ("maractus", 1.0)]
    sw.game.caught = ["fraxure"]
    sw.game.maps = {
        "type": "2x2",
        "layout": None,
        "rows": {"1": [{"col": 0, "type": "", "encounter": "slowbro"}]},
        "route": [],
        "current_index": 0,
    }  # type: ignore[typeddict-item]
    assert run_plan.seen_pokemon(sw) == {"pangoro", "rhydon", "maractus", "fraxure", "slowbro"}

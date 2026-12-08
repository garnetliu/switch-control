"""steps.path：处理冒险路上的分支（背包客、研究员、树果、岔路口），直到进入战斗，返回 "battle"。

认分支的画面用真机截图（tests/images：出现了、遇到了背包客、遇到了研究员、树果、要走哪条路、
背包客的道具面板和消失、树果的对话结束、研究员问换不换和问话消失）。
岔路口光标在两列之间移动的画面没有截图，用假截图（conftest 的 fake_images）：
光标区域里白色占比高的那一列就是光标所在的列。
选好首发和路线之后的状态用 prepare_run 按 seed 算出来（基准 seed，2x2 的图，布局 4，
路线 (1,1) → (2,2) → (3,1)）；需要的地方把 route 改成别的。路上的事件表在临时目录里。
"""

import importlib
import json
import logging
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any, cast

import pytest

from control_switch.config import BaseConfig
from control_switch.device import Controller
from control_switch.games.swsh.lair import upstream
from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.next_columns import next_columns
from control_switch.games.swsh.lair.session import LairSession
from control_switch.games.swsh.lair.snapshot import Choice
from control_switch.verify import ImageChecker

module: ModuleType = importlib.import_module("control_switch.games.swsh.lair.steps.path")
path = module.path

IMAGES = Path(__file__).resolve().parents[4] / "images"
BATTLE = (IMAGES / "路线上的界面-出现了.jpg").read_bytes()
BACKPACKER = (IMAGES / "路线上的界面-遇到了背包客.jpg").read_bytes()
BACKPACKER_PANEL = (IMAGES / "背包客的道具面板.jpg").read_bytes()
BACKPACKER_GONE = (IMAGES / "背包客的道具面板消失.jpg").read_bytes()
BERRY = (IMAGES / "路线上的界面-树果.jpg").read_bytes()
BERRY_DONE = (IMAGES / "树果的对话结束.jpg").read_bytes()
SCIENTIST = (IMAGES / "路线上的界面-遇到了研究员.jpg").read_bytes()
RESEARCHER_ASK = (IMAGES / "研究员问换不换.jpg").read_bytes()
RESEARCHER_GONE = (IMAGES / "研究员问话消失.jpg").read_bytes()
FORK = (IMAGES / "路线上的界面-要走哪条路.jpg").read_bytes()

RECTS = GameConfig.rects
SessionFactory = Callable[..., LairSession]
PrepareRun = Callable[..., Any]
ImageFactory = Any

MAP_TYPE = "2x2"
LAYOUT = 4


def plain(images: ImageFactory) -> bytes:
    """什么字也读不到的画面。"""
    return images.add()


def fork_screen(images: ImageFactory, column: int | None, node: tuple[int, int] = (0, 0)) -> bytes:
    """岔路口：黑色中间面板写「要走哪条路？」，光标在第 column 列上（None 是看不到光标）。node 是出发的节点。"""
    ratios: dict[Any, float] = {}
    if column is not None:
        columns = next_columns(MAP_TYPE, *node)
        rect = RECTS.path_cursors[MAP_TYPE][node][columns.index(column)]
        ratios[(rect, GameConfig.cursor_white_lower)] = 0.1
    return images.add(texts={RECTS.black_center_line1: "要走哪条路？"}, ratios=ratios)


def prepared(sw: LairSession, prepare_run: PrepareRun, route: list[list[int]] | None = None) -> Any:
    """选好首发和路线，返回 sw.game.maps；route 不是 None 时把选的路线换成它，current_index 是 0。"""
    prepare_run(sw)
    maps = sw.game.maps
    assert maps is not None
    if route is not None:
        maps["route"] = route
    maps["current_index"] = 0
    return maps


def events(sw: LairSession) -> dict[str, list[str]]:
    """事件表里这张图（2x2，布局 4）记着的事件。"""
    return sw.data.lair_events(MAP_TYPE, LAYOUT)


# ---------------------------------------------------------------- path：整个步骤


def test_path_returns_battle_when_battle_screen_is_shown(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, controller: Any
) -> None:
    """第一张截图就是「×××出现了」：返回 "battle"，一个键都没按。"""
    sw = make_lair_session([BATTLE])
    prepared(sw, prepare_run)
    assert path(sw) == "battle"
    assert controller.pressed == []


def test_path_handles_backpacker_and_records_it_as_event_before_fork(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, controller: Any
) -> None:
    """遇到了背包客：等道具面板出现，按 A 拿默认道具，等面板消失，然后进入战斗；按过的键是 A，
    事件表里起点 0-0 记的是 ["backpacker"]（没走过岔路，记在这个节点上）。
    """
    sw = make_lair_session([BACKPACKER, BACKPACKER_PANEL, BACKPACKER_GONE, BATTLE])
    prepared(sw, prepare_run)
    assert path(sw) == "battle"
    assert controller.pressed == ["A"]
    assert events(sw)["0-0"] == ["backpacker"]


def test_path_handles_berry_and_records_it_as_event_before_fork(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, controller: Any
) -> None:
    """遇到树果：一直按 A 到文字框里没有「树果」（按一次还有就再按），然后进入战斗；按过的键是 A、A，
    事件表里 0-0 记的是 ["berry"]。
    """
    sw = make_lair_session([BERRY, BERRY, BERRY_DONE, BATTLE])
    prepared(sw, prepare_run)
    assert path(sw) == "battle"
    assert controller.pressed == ["A", "A"]
    assert events(sw)["0-0"] == ["berry"]


def test_path_handles_scientist_without_known_event_by_not_swapping(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    controller: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """遇到研究员、算不出队伍（walker_by_seed 返回 None）：等「希望交换成」的画面，按 B 不换，等问话消失，进入战斗；
    决定不记进 choices，事件表里 0-0 记的是 ["scientist"]。
    """
    monkeypatch.setattr(
        importlib.import_module("control_switch.games.swsh.lair.run_plan"),
        "walker_by_seed",
        lambda sw: None,
    )
    sw = make_lair_session([SCIENTIST, RESEARCHER_ASK, RESEARCHER_GONE, BATTLE])
    prepared(sw, prepare_run)
    sw.game.team = [("pangoro", 1.0)]
    assert path(sw) == "battle"
    assert controller.pressed == ["B"]
    assert sw.game.choices == []
    assert events(sw)["0-0"] == ["scientist"]


def test_path_forks_then_records_events_before_and_after_fork_separately(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, controller: Any
) -> None:
    """先遇到背包客，再到岔路口（光标本来就在要去的第 0 列，按 A 确认），再遇到树果（按两次 A 对话才结束），
    最后进入战斗：按过的键是 A、A、A、A；current_index 走到 1；事件表里 0-0 记 ["backpacker"]（选岔路之前），
    0-0>1-0 记 ["berry"]（选岔路之后）；岔路口的路线图存了一张。
    """
    sw = make_lair_session(
        [
            BACKPACKER,
            BACKPACKER_PANEL,
            BACKPACKER_GONE,
            FORK,
            FORK,
            BERRY,
            BERRY,
            BERRY_DONE,
            BATTLE,
        ]
    )
    maps = prepared(sw, prepare_run, [[0, 0], [1, 0], [2, 0], [3, 0], [4, 0]])
    assert path(sw) == "battle"
    assert controller.pressed == ["A", "A", "A", "A"]
    assert maps["current_index"] == 1
    assert events(sw)["0-0"] == ["backpacker"]
    assert events(sw)["0-0>1-0"] == ["berry"]
    assert (sw.log.directory / "maps" / f"{MAP_TYPE}-{LAYOUT}-0.jpg").exists()


def test_path_fills_in_layout_from_seed_when_old_state_has_none(
    make_lair_session: SessionFactory, prepare_run: PrepareRun
) -> None:
    """旧存档的 maps 里没有 layout：path 开始时按 seed 补上（基准 seed 的布局是 4）。"""
    sw = make_lair_session([BATTLE])
    maps = prepared(sw, prepare_run)
    cast(dict[str, Any], maps).pop("layout")
    path(sw)
    assert maps["layout"] == LAYOUT


def test_path_raises_timeout_error_when_no_known_screen_appears(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, fake_images: ImageFactory
) -> None:
    """路线上的界面一直认不出来：抛 TimeoutError，报错里有「路线上的界面」。"""
    sw = make_lair_session([plain(fake_images)])
    prepared(sw, prepare_run)
    with pytest.raises(TimeoutError, match="路线上的界面"):
        path(sw)


# ---------------------------------------------------------------- 背包客、树果


def test_handle_backpacker_raises_timeout_error_when_panel_never_appears(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, fake_images: ImageFactory
) -> None:
    """遇到了背包客之后蓝色道具面板一直不出现：抛 TimeoutError，报错里有「背包客的道具面板」。"""
    sw = make_lair_session([BACKPACKER, plain(fake_images)])
    prepared(sw, prepare_run)
    with pytest.raises(TimeoutError, match="背包客的道具面板$"):
        path(sw)


def test_handle_backpacker_raises_timeout_error_when_panel_never_disappears(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, controller: Any
) -> None:
    """按 A 拿了道具之后面板一直不消失：抛 TimeoutError，报错里有「背包客的道具面板消失」，按过 A。"""
    sw = make_lair_session([BACKPACKER, BACKPACKER_PANEL])
    prepared(sw, prepare_run)
    with pytest.raises(TimeoutError, match="背包客的道具面板消失"):
        path(sw)
    assert controller.pressed == ["A"]


def test_handle_berry_raises_timeout_error_when_dialog_never_ends(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, controller: Any
) -> None:
    """按 A 之后文字框里一直有「树果」：抛 TimeoutError，报错里有「树果的对话结束」，按的都是 A。"""
    sw = make_lair_session([BERRY])
    prepared(sw, prepare_run)
    with pytest.raises(TimeoutError, match="树果的对话结束"):
        path(sw)
    assert set(controller.pressed) == {"A"}


# ---------------------------------------------------------------- 研究员


def scientist_state(sw: LairSession, prepare_run: PrepareRun) -> None:
    """路线改成 (1,1) → (2,3)，第一关抓了不换（choices 是 [False]）：路线上记着下一个事件是研究员，
    研究员实际给 oranguru，改动前的代码算出来是不换。
    """
    maps = prepared(sw, prepare_run, [[0, 0], [1, 1], [2, 3], [3, 1], [4, 0]])
    maps["current_index"] = 2
    sw.game.choices = [False]
    sw.game.team = [(name, 1.0) for name in ["pangoro", "maractus", "galvantula", "cofagrigus"]]
    # 开局算好的选择清掉：研究员这里按当时的队伍算（换不换由 decide_scientist 定，用例可以替换它）
    sw.game.planned = []


def test_handle_scientist_keeps_pokemon_and_warns_when_next_event_is_not_scientist(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    controller: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """路线上没记着这个研究员（算出来下一个事件不是研究员）：日志里有警告，按 B 不换，决定不记进 choices，
    队伍不变，预期队伍不记（None，因为推不出来）。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session([RESEARCHER_ASK, RESEARCHER_GONE])
    prepared(sw, prepare_run)
    sw.game.team = [("pangoro", 1.0)]
    module._handle_scientist(sw)
    assert controller.pressed == ["B"]
    assert sw.game.choices == []
    assert sw.game.team == [("pangoro", 1.0)]
    assert any("路线上没记着这个研究员" in record.getMessage() for record in caplog.records)
    assert sw.game.expected_team is None


def test_handle_scientist_declines_and_records_choice_when_decision_is_not_to_swap(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, controller: Any
) -> None:
    """路线上记着这个研究员、按 seed 推出来不换：按 B，决定 False 记进 choices（前面还有第一关的 False），队伍不变；
    自己不换时按 seed 会有一个队友被 NPC 换走（这个场景里第一关被 NPC 拿走的 fraxure（第 4 格）再被换成 slowbro），
    预期队伍记的是换走之后的四只（期望值是 Walker.scientist(False) 实际跑出来的）。
    """
    sw = make_lair_session([RESEARCHER_ASK, RESEARCHER_GONE])
    scientist_state(sw, prepare_run)
    module._handle_scientist(sw)
    assert controller.pressed == ["B"]
    assert sw.game.choices == [False, False]
    assert sw.game.team[0] == ("pangoro", 1.0)
    assert sw.game.expected_team == ["pangoro", "maractus", "galvantula", "slowbro"]


def test_handle_scientist_swaps_without_checking_screen_when_decision_is_to_swap(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    controller: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """开局算好的是换、画面是真实的「你希望交换成别的租用宝可梦吗？」（上面没有要换成哪只的名字）：按 A，
    决定 True 记进 choices，自己这只换成按 seed 算的 oranguru、满血，状态存盘；
    日志里没有「对不上」，也没有「画面上」。

    预期队伍按 seed 推：第一关抓到 fraxure 后自己没换（choices 是 [False]），按 seed 是第 4 格的队友拿走了
    fraxure，但 game.team 还是上一场战斗开始时读到的旧队伍（第 4 格是 cofagrigus）。
    预期队伍的第 4 格要是 fraxure，不能带着 game.team 里的旧队友。
    （期望值是 Walker 推 replay([False]) 再 scientist(True) 实际跑出来的。）
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session([RESEARCHER_ASK, RESEARCHER_GONE])
    scientist_state(sw, prepare_run)
    # 开局算好的这一项是换（任务 11 起研究员照开局算好的做，不再每次现算）
    sw.game.planned = [("catch", False), ("scientist", True), ("catch", False), ("catch", False)]
    assert sw.game.team[3] == ("cofagrigus", 1.0)
    module._handle_scientist(sw)
    assert controller.pressed == ["A"]
    assert sw.game.choices == [False, True]
    assert sw.game.team[0] == ("oranguru", 1.0)
    assert sw.game.expected_team == ["oranguru", "maractus", "galvantula", "fraxure"]
    assert "oranguru" in sw.game.state_file.read_text(encoding="utf-8")
    messages = [record.getMessage() for record in caplog.records]
    assert not any("对不上" in message or "画面上" in message for message in messages)


def test_handle_scientist_decides_on_seed_team_not_on_stale_game_team(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """game.team 是上一场战斗开始时读的旧队伍（第 4 格是 cofagrigus），按 seed 抓完之后那格已经被 NPC 换成 fraxure：
    交给 upstream.decide_scientist 做决定的队伍是按 seed 推的（第 4 格 fraxure），不是 game.team。
    """
    seen: list[list[str]] = []

    def record(
        scorer: upstream.Scorer,
        walker: upstream.Walker,
        hps: Sequence[float] | None = None,
        lives: int = 4,
    ) -> tuple[bool, dict[str, float]]:
        seen.append(list(walker.team))
        return False, {"不换": 2.0, "换": 1.0}

    monkeypatch.setattr(upstream, "decide_scientist", record)
    sw = make_lair_session([RESEARCHER_ASK, RESEARCHER_GONE])
    scientist_state(sw, prepare_run)
    assert sw.game.team[3] == ("cofagrigus", 1.0)
    module._handle_scientist(sw)
    assert seen == [["pangoro", "maractus", "galvantula", "fraxure"]]


def test_handle_scientist_logs_both_scores_from_decision(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """decide_scientist 返回的两边的分（这里换 7.25、不换 8.75）都写进日志。"""
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(
        upstream,
        "decide_scientist",
        lambda scorer, walker, hps=None, lives=4: (False, {"换": 7.25, "不换": 8.75}),
    )
    sw = make_lair_session([RESEARCHER_ASK, RESEARCHER_GONE])
    scientist_state(sw, prepare_run)
    module._handle_scientist(sw)
    messages = [record.getMessage() for record in caplog.records]
    assert any("7.25" in message and "8.75" in message for message in messages)


def test_handle_scientist_declines_with_real_scores_in_scientist_state(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """不替换 decide_scientist，用真的算分：scientist_state 里换成 oranguru 的队伍分 6.96、
    不换（第 4 格被换成 slowbro）的队伍分 8.02，日志里是这两个分。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session([RESEARCHER_ASK, RESEARCHER_GONE])
    scientist_state(sw, prepare_run)
    module._handle_scientist(sw)
    messages = [record.getMessage() for record in caplog.records]
    assert any("6.96" in message and "8.02" in message for message in messages)


# 研究员：照开局算好的做。scientist_state 里第一关已经抓了不换（choices 是 [False]），
# 研究员实际给 oranguru，不换时第 4 格的 fraxure 会被 NPC 换成 slowbro，换的话第 4 格仍是 fraxure
SCIENTIST_PLAN: list[Choice] = [
    ("catch", False),
    ("scientist", False),
    ("catch", False),
    ("catch", False),
]


def fail_if_called(*args: Any, **kwargs: Any) -> Any:
    raise AssertionError("不该重算")


def forbid_recalculation(monkeypatch: pytest.MonkeyPatch) -> None:
    """upstream.decide_scientist、upstream.plan_choices 换成一调用就报错的函数：用来确认照开局算好的做、没有重算。"""
    monkeypatch.setattr(upstream, "decide_scientist", fail_if_called)
    monkeypatch.setattr(upstream, "plan_choices", fail_if_called)


def messages_of(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records]


def test_handle_scientist_uses_planned_swap_without_recalculating_when_hp_is_full(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    controller: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """这一项是 ("scientist", True)（和现算的不换不一样）、队伍满血、命数没少：照用换，不调 decide_scientist 和
    plan_choices，按 A；决定记进 choices，自己换成 oranguru、满血，预期队伍照旧记进 expected_team
    （第 4 格是 fraxure），planned 不变。
    """
    sw = make_lair_session([RESEARCHER_ASK, RESEARCHER_GONE])
    scientist_state(sw, prepare_run)
    planned: list[Choice] = [
        ("catch", False),
        ("scientist", True),
        ("catch", False),
        ("catch", False),
    ]
    sw.game.planned = list(planned)
    forbid_recalculation(monkeypatch)
    module._handle_scientist(sw)
    assert controller.pressed == ["A"]
    assert sw.game.choices == [False, True]
    assert sw.game.team[0] == ("oranguru", 1.0)
    assert sw.game.expected_team == ["oranguru", "maractus", "galvantula", "fraxure"]
    assert sw.game.planned == planned


def test_handle_scientist_uses_planned_decline_and_records_expected_team(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    controller: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """这一项是 ("scientist", False)：按 B，不调 decide_scientist 和 plan_choices，预期队伍是第 4 格被 NPC
    换成 slowbro 的四只（同不换时按 seed 推出来的）。
    """
    sw = make_lair_session([RESEARCHER_ASK, RESEARCHER_GONE])
    scientist_state(sw, prepare_run)
    sw.game.planned = list(SCIENTIST_PLAN)
    forbid_recalculation(monkeypatch)
    module._handle_scientist(sw)
    assert controller.pressed == ["B"]
    assert sw.game.choices == [False, False]
    assert sw.game.expected_team == ["pangoro", "maractus", "galvantula", "slowbro"]


@pytest.mark.parametrize(
    "planned",
    [
        pytest.param([("catch", False), ("catch", True)], id="event_is_catch"),
        pytest.param([("catch", False)], id="used_up"),
    ],
)
def test_handle_scientist_recalculates_from_now_when_planned_does_not_match(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    controller: Any,
    caplog: pytest.LogCaptureFixture,
    planned: list[Choice],
) -> None:
    """对不上（这一项是抓到而这里遇到的是研究员，或者 planned 用完了）：日志写明，从现在重算
    （按 seed 推的队伍，不用 game.team），planned 里从现在起的部分换成重算的（研究员不换、抓不换、抓不换，
    改动前的代码算出来的），前面已经用过的不动，这一次用重算的第一项：按 B。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session([RESEARCHER_ASK, RESEARCHER_GONE])
    scientist_state(sw, prepare_run)
    sw.game.planned = list(planned)
    module._handle_scientist(sw)
    assert controller.pressed == ["B"]
    assert sw.game.choices == [False, False]
    assert sw.game.planned == [
        ("catch", False),
        ("scientist", False),
        ("catch", False),
        ("catch", False),
    ]
    assert any("重算" in message for message in messages_of(caplog))


def test_handle_scientist_logs_hp_and_lives_when_hurt_but_keeps_planned_if_same(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    controller: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """命数少了（倒下 1 次）、队伍满血：用当时的血量和命数重算这一项，结论和开局算的一样（不换），
    照做，planned 不变，日志里没有「按当前血量重算」。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session([RESEARCHER_ASK, RESEARCHER_GONE])
    scientist_state(sw, prepare_run)
    sw.game.planned = list(SCIENTIST_PLAN)
    sw.game.faints = [1]
    module._handle_scientist(sw)
    assert controller.pressed == ["B"]
    assert sw.game.planned == SCIENTIST_PLAN
    assert not any("按当前血量重算" in message for message in messages_of(caplog))


def test_handle_scientist_follows_recalculated_choice_and_replans_the_rest_when_hp_changes_it(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    controller: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """自己上一场开始时只剩 0.1 血、只剩 1 条命（倒下 3 次），开局算好的是不换（满血时换 6.96、不换 8.02）：
    按当前血量重算，换了之后第 1 格是满血的 oranguru 换 6.96，不换时自己是 0.1 血 × 1 条命，不换 4.74，
    结论变成换。照重算的做（按 A，自己换成 oranguru），日志写「按当前血量重算，不换改成换」，
    重算后面的选择（后面的仍按满血算：抓换、抓不换，改动前的代码算出来的）：
    planned 是 抓不换、研究员换、抓换、抓不换。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session([RESEARCHER_ASK, RESEARCHER_GONE])
    scientist_state(sw, prepare_run)
    sw.game.planned = list(SCIENTIST_PLAN)
    sw.game.faints = [3]
    sw.game.team = [
        ("pangoro", 0.1),
        ("maractus", 1.0),
        ("galvantula", 1.0),
        ("cofagrigus", 1.0),
    ]
    module._handle_scientist(sw)
    assert controller.pressed == ["A"]
    assert sw.game.choices == [False, True]
    assert sw.game.team[0] == ("oranguru", 1.0)
    assert sw.game.planned == [
        ("catch", False),
        ("scientist", True),
        ("catch", True),
        ("catch", False),
    ]
    assert any("按当前血量重算，不换改成换" in message for message in messages_of(caplog))


def test_handle_scientist_matches_hp_to_pokemon_after_npc_took_one_in_seed_team(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    controller: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """上一关抓了不换，按 seed 是第 4 格的队友拿走了 fraxure，而 game.team 还是上一场开始时读的旧队伍
    （第 4 格 cofagrigus 只剩 0.1 血）。残血的 cofagrigus 已经不在队伍里，换上来的 fraxure 是满血：
    队伍全部满血，照开局算好的不换（按 B），不重算（decide_scientist、plan_choices 一调用就报错）。
    """
    sw = make_lair_session([RESEARCHER_ASK, RESEARCHER_GONE])
    scientist_state(sw, prepare_run)
    sw.game.planned = list(SCIENTIST_PLAN)
    sw.game.team = [
        ("pangoro", 1.0),
        ("maractus", 1.0),
        ("galvantula", 1.0),
        ("cofagrigus", 0.1),
    ]
    forbid_recalculation(monkeypatch)
    module._handle_scientist(sw)
    assert controller.pressed == ["B"]
    assert sw.game.planned == SCIENTIST_PLAN


def test_handle_scientist_replans_when_route_has_no_scientist_but_one_appears(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    controller: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """路线上这一段没记着研究员（walker 的下一个事件是抓），实际却遇到了一个（路上多了一个）：这一项和实际对不上，
    日志写明「对不上」，planned 里已经用过的第 1 项不动，从 len(choices) 起换成按 seed 推到现在重算的结果；
    这个多出来的研究员按 B 不换，不记进 choices，预期队伍是 None。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session([RESEARCHER_ASK, RESEARCHER_GONE])
    prepared(sw, prepare_run, [[0, 0], [1, 1], [2, 2], [3, 1], [4, 0]])
    maps = sw.game.maps
    assert maps is not None
    maps["current_index"] = 2
    sw.game.choices = [False]
    sw.game.team = [(name, 1.0) for name in ["pangoro", "maractus", "galvantula", "fraxure"]]
    placeholder: list[Choice] = [("catch", False), ("scientist", True), ("scientist", True)]
    sw.game.planned = list(placeholder)
    module._handle_scientist(sw)
    # 重算的结果：按 seed 推到现在（第一关抓了不换），后面两关都不换（改动前的代码算出来的）
    assert sw.game.planned == [("catch", False), ("catch", False), ("catch", False)]
    assert controller.pressed == ["B"]
    assert sw.game.choices == [False]
    assert sw.game.expected_team is None
    assert any("对不上" in record.getMessage() for record in caplog.records)


def test_handle_scientist_raises_timeout_error_when_question_never_appears(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, fake_images: ImageFactory
) -> None:
    """研究员问「希望交换成…」的画面一直不出现：抛 TimeoutError，报错里有「研究员问换不换」。"""
    sw = make_lair_session([plain(fake_images)])
    prepared(sw, prepare_run)
    sw.game.team = [("pangoro", 1.0)]
    with pytest.raises(TimeoutError, match="研究员问换不换"):
        module._handle_scientist(sw)


def test_handle_scientist_raises_timeout_error_when_question_never_disappears(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, controller: Any
) -> None:
    """按了 B 之后问话一直不消失：抛 TimeoutError，报错里有「研究员问话消失」。"""
    sw = make_lair_session([RESEARCHER_ASK])
    prepared(sw, prepare_run)
    sw.game.team = [("pangoro", 1.0)]
    with pytest.raises(TimeoutError, match="研究员问话消失"):
        module._handle_scientist(sw)
    assert controller.pressed == ["B"]


# ---------------------------------------------------------------- 岔路口


def test_handle_fork_moves_cursor_right_by_pushing_stick_then_confirms(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """光标在第 0 列、路线要去第 1 列：往右推左摇杆一次（+stick_max），光标到了就按 A，current_index 加 1。"""
    sw = make_lair_session([fork_screen(fake_images, 0), fork_screen(fake_images, 1)])
    maps = prepared(sw, prepare_run)
    module._handle_fork(sw)
    assert controller.sticks == [("LEFT", Controller.STICK_MAX, 0, BaseConfig.stick_tick)]
    assert controller.pressed == ["A"]
    assert maps["current_index"] == 1


def test_handle_fork_moves_cursor_left_by_pushing_stick_the_other_way(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """光标在第 1 列、路线要去第 0 列：往左推（-stick_max）。"""
    sw = make_lair_session([fork_screen(fake_images, 1), fork_screen(fake_images, 0)])
    prepared(sw, prepare_run, [[0, 0], [1, 0], [2, 0], [3, 0], [4, 0]])
    module._handle_fork(sw)
    assert controller.sticks == [("LEFT", -Controller.STICK_MAX, 0, BaseConfig.stick_tick)]


def test_handle_fork_raises_runtime_error_when_route_has_no_next_node(
    make_lair_session: SessionFactory, prepare_run: PrepareRun
) -> None:
    """当前已经是路线上的最后一个节点：抛 RuntimeError，报错里有「路线规划里没有下一个节点」。"""
    sw = make_lair_session()
    maps = prepared(sw, prepare_run)
    maps["current_index"] = len(maps["route"]) - 1
    with pytest.raises(RuntimeError, match="路线规划里没有下一个节点"):
        module._handle_fork(sw)


def test_handle_fork_raises_runtime_error_when_target_column_is_not_reachable(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, controller: Any
) -> None:
    """路线上下一个节点的列，不在当前节点能走到的列里（起点只能走到第 0、1 列）：抛 RuntimeError，
    报错里有「不在当前节点能走到的」，没按键。
    """
    sw = make_lair_session()
    prepared(sw, prepare_run, [[0, 0], [1, 3], [2, 0], [3, 0], [4, 0]])
    with pytest.raises(RuntimeError, match="不在当前节点能走到的"):
        module._handle_fork(sw)
    assert controller.pressed == []
    assert controller.sticks == []


def test_handle_fork_raises_timeout_error_when_cursor_never_visible(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, fake_images: ImageFactory
) -> None:
    """岔路口一直看不到光标：抛 TimeoutError，报错里有「岔路口光标」。"""
    sw = make_lair_session([fork_screen(fake_images, None)])
    prepared(sw, prepare_run)
    with pytest.raises(TimeoutError, match="岔路口光标$"):
        module._handle_fork(sw)


def test_handle_fork_raises_timeout_error_when_cursor_never_moves(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """推了摇杆光标也一直不动：抛 TimeoutError，报错里有「岔路口光标移动」，推的都是 +stick_max，没按 A。"""
    sw = make_lair_session([fork_screen(fake_images, 0)])
    prepared(sw, prepare_run)
    with pytest.raises(TimeoutError, match="岔路口光标移动"):
        module._handle_fork(sw)
    assert controller.sticks
    assert set(controller.sticks) == {("LEFT", Controller.STICK_MAX, 0, BaseConfig.stick_tick)}
    assert controller.pressed == []


def test_handle_fork_raises_runtime_error_when_cursor_keeps_missing_the_target(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """3 个选项的岔路口（2x2 的 (2,1) 能走到第 1、2、3 列），目标是第 3 列：每次推完光标都回到第 1 列和第 2 列之间
    来回跳，推满 3 次还没到：抛 RuntimeError，报错里有「岔路口光标移了 3 次，还是没到第 4 列」。
    """
    node = (2, 1)
    # 第一帧光标在第 1 列，之后每推一次看一帧：换到第 2 列、回到第 1 列、又换到第 2 列
    frames = [fork_screen(fake_images, column, node) for column in (1, 2, 1, 2)]
    sw = make_lair_session(frames)
    maps = prepared(sw, prepare_run, [[0, 0], [1, 0], [2, 1], [3, 3], [4, 0]])
    maps["current_index"] = 2
    with pytest.raises(RuntimeError, match="岔路口光标移了 3 次，还是没到第 4 列"):
        module._handle_fork(sw)
    assert len(controller.sticks) == 3
    assert controller.pressed == []


# ---------------------------------------------------------------- _save_map、_record_events


def test_save_map_saves_picture_once_per_node(
    make_lair_session: SessionFactory, prepare_run: PrepareRun
) -> None:
    """_save_map：存到日志目录（sw.log.directory）下的 maps/类型-布局-节点序号.jpg；同一个文件已经有了就不再写（内容不变）。"""
    sw = make_lair_session()
    prepared(sw, prepare_run)
    target = sw.log.directory / "maps" / f"{MAP_TYPE}-{LAYOUT}-0.jpg"
    module._save_map(sw, ImageChecker(FORK))
    assert target.exists()
    first = target.read_bytes()
    module._save_map(sw, ImageChecker(BATTLE))
    assert target.read_bytes() == first


def test_save_map_does_nothing_when_layout_is_unknown(
    make_lair_session: SessionFactory, prepare_run: PrepareRun
) -> None:
    """maps 里没有 layout：_save_map 什么都不存。"""
    sw = make_lair_session()
    maps = prepared(sw, prepare_run)
    cast(dict[str, Any], maps).pop("layout")
    module._save_map(sw, ImageChecker(FORK))
    assert not (sw.log.directory / "maps").exists()


def table_on_disk(sw: LairSession) -> dict[str, Any]:
    """事件表文件现在的内容。"""
    return json.loads((sw.config.data_dir / "lair_event_LUT.json").read_text(encoding="utf-8"))


def test_record_events_with_fork_records_both_node_and_segment(
    make_lair_session: SessionFactory, prepare_run: PrepareRun
) -> None:
    """走了岔路：起点 0-0 记选岔路之前的事件，0-0>1-1（起点到路线上下一个节点）记选岔路之后的事件，都写进文件。"""
    sw = make_lair_session()
    maps = prepared(sw, prepare_run)
    maps["current_index"] = 1
    module._record_events(sw, [0, 0], True, ["backpacker"], ["berry", "scientist"])
    saved = table_on_disk(sw)[MAP_TYPE][str(LAYOUT)]
    assert saved["0-0"] == ["backpacker"]
    assert saved["0-0>1-1"] == ["berry", "scientist"]


def test_record_events_without_fork_records_only_the_node(
    make_lair_session: SessionFactory, prepare_run: PrepareRun
) -> None:
    """没走岔路：只记起点这个节点的事件，不记一段路的。"""
    sw = make_lair_session()
    prepared(sw, prepare_run)
    module._record_events(sw, [0, 0], False, ["berry"], [])
    saved = table_on_disk(sw)[MAP_TYPE][str(LAYOUT)]
    assert saved["0-0"] == ["berry"]
    assert saved["0-0>1-1"] == []


def test_record_events_does_nothing_when_layout_is_unknown(
    make_lair_session: SessionFactory, prepare_run: PrepareRun
) -> None:
    """maps 里没有 layout：什么都不记，事件表文件不变。"""
    sw = make_lair_session()
    maps = prepared(sw, prepare_run)
    cast(dict[str, Any], maps).pop("layout")
    before = table_on_disk(sw)
    module._record_events(sw, [0, 0], False, ["berry"], [])
    assert table_on_disk(sw) == before

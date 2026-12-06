"""control_switch.games.swsh.lair.upstream：选首发、路线、换不换、研究员换不换。

用 src/control_switch/games/swsh/data/ 里真实的数据和基准 seed 3076008315599927110（extra 为 0）。
首领是 tapu-lele，路线是 ((1, 0), (2, 1), (3, 2))，路上的事件手写在 EVENTS 里（不读 lair_event_LUT.json，
那个文件每跑一局就会变）。队伍是「选的首发 + 三个队友」：
  首发选界面第 0 只：pangoro、maractus、galvantula、cofagrigus
  首发选界面第 2 只：maractus、cofagrigus、galvantula、pangoro
期望值取自搬迁前 swsh.lair.upstream 的运行结果。
"""

import json
import shutil
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from control_switch.games.swsh.lair import upstream
from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.game_data import GameData
from control_switch.games.swsh.lair.lair import Lair
from control_switch.games.swsh.lair.plan import Path as Route
from control_switch.games.swsh.lair.plan import paths
from control_switch.games.swsh.lair.snapshot import Choice

BOSS = "tapu-lele"
ROUTE: Route = ((1, 0), (2, 1), (3, 2))
EVENTS = {
    "0-0>1-0": ["scientist"],
    "1-0>2-1": ["backpacker"],
    "2-1": ["berry"],
    "2-1>3-2": ["scientist", "backpacker"],
}
# 上面的事件排出来的先后：研究员、抓、背包客、抓、研究员、背包客、抓
WalkerFactory = Callable[..., upstream.Walker]
SCHEDULE = ["scientist", "catch", "backpacker", "catch", "scientist", "backpacker", "catch"]


def team_of(lair: Lair, starter: int) -> list[str]:
    """选了界面上第 starter 只之后的队伍：自己在第一个。"""
    return [lair.candidates()[starter], *lair.teammates(starter)]


@pytest.fixture(scope="module")
def scorer(fixed_data: GameData) -> upstream.Scorer:
    """首领是 tapu-lele 的 Scorer，算过的结果缓存着，整个文件共用。"""
    return upstream.Scorer(fixed_data, BOSS)


@pytest.fixture
def make_walker(lair0: Lair, fixed_data: GameData) -> WalkerFactory:
    """返回一个函数：按首发下标和事件建 Walker，每次都是从头开始的新的。"""

    def factory(starter: int = 0, events: dict[str, list[str]] | None = None) -> upstream.Walker:
        return upstream.Walker(
            lair0,
            fixed_data,
            BOSS,
            ROUTE,
            team_of(lair0, starter),
            EVENTS if events is None else events,
        )

    return factory


# ---- Scorer ----


def test_scorer_rentals_are_all_rental_pokemon(scorer: upstream.Scorer) -> None:
    """Scorer：rentals 是租借宝可梦的全部 226 只，boss 是传进去的首领。"""
    assert len(scorer.rentals) == 226
    assert scorer.boss == BOSS


def test_scorer_matchup_without_teammates(scorer: upstream.Scorer) -> None:
    """Scorer.matchup：rhydon 单独对 tapu-lele。"""
    assert scorer.matchup("rhydon", BOSS) == pytest.approx(15.608202790985501)


def test_scorer_matchup_with_teammates(scorer: upstream.Scorer) -> None:
    """Scorer.matchup：带三个具体的队友，分数比单独的低。"""
    result = scorer.matchup("rhydon", BOSS, ("starmie", "scyther", "chansey"))
    assert result == pytest.approx(3.980923155884079)


def test_scorer_matchup_ditto_attacker(scorer: upstream.Scorer) -> None:
    """Scorer.matchup：自己是百变怪时先变成对手。"""
    assert scorer.matchup("ditto", BOSS) == pytest.approx(14.081122383484857)


def test_scorer_matchup_ditto_defender(scorer: upstream.Scorer) -> None:
    """Scorer.matchup：对手是百变怪时，对手变成自己。"""
    assert scorer.matchup("rhydon", "ditto") == pytest.approx(22.33322141344429)


def test_scorer_matchup_is_cached(scorer: upstream.Scorer) -> None:
    """Scorer.matchup：同样的参数第二次算，直接用缓存里的值，结果一样。"""
    assert scorer.matchup("rhydon", BOSS) == scorer.matchup("rhydon", BOSS)


def test_scorer_average_matchup(scorer: upstream.Scorer) -> None:
    """Scorer.average_matchup：rhydon 对 tapu-lele，队友按全部租借宝可梦的平均。"""
    assert scorer.average_matchup("rhydon", BOSS) == pytest.approx(4.142522617426305)


def test_scorer_average_matchup_ditto_attacker(scorer: upstream.Scorer) -> None:
    """Scorer.average_matchup：自己是百变怪时先变成对手。"""
    assert scorer.average_matchup("ditto", BOSS) == pytest.approx(3.547680584776616)


def test_scorer_average_matchup_ditto_defender(scorer: upstream.Scorer) -> None:
    """Scorer.average_matchup：对手是百变怪时，对手变成自己。"""
    assert scorer.average_matchup("rhydon", "ditto") == pytest.approx(8.113624641188673)


def test_scorer_starter_score_is_average_matchup_against_boss(
    scorer: upstream.Scorer, lair0: Lair
) -> None:
    """Scorer.starter_score：选宝可梦界面三只的首发分，等于各自对首领的 average_matchup。"""
    scores = [scorer.starter_score(name) for name in lair0.candidates()[:3]]
    assert scores == pytest.approx([3.6403823807694753, 2.82147919829738, 3.081226759853311])
    assert scores[0] == scorer.average_matchup("pangoro", BOSS)


def test_scorer_route_score_weights_stages_one_two_three(scorer: upstream.Scorer) -> None:
    """Scorer.route_score：三关对手的分按 1、2、3 的权重加起来。"""
    assert scorer.route_score(["swoobat", "fraxure", "beartic"]) == pytest.approx(16.42741140417926)


def test_scorer_route_score_depends_on_order(scorer: upstream.Scorer) -> None:
    """Scorer.route_score：对手的顺序倒过来，分数不一样（权重不同）。"""
    assert scorer.route_score(["beartic", "fraxure", "swoobat"]) == pytest.approx(
        16.420495341790577
    )


def test_scorer_route_score_needs_exactly_three_opponents(scorer: upstream.Scorer) -> None:
    """Scorer.route_score：对手不是三个时抛 ValueError（zip 要求一样长）。"""
    with pytest.raises(ValueError):
        scorer.route_score(["swoobat", "fraxure"])


def test_scorer_team_score_counts_own_fully_and_teammates_half(scorer: upstream.Scorer) -> None:
    """Scorer.team_score：自己的相性算满，三个队友打五折。"""
    team = ["pangoro", "maractus", "galvantula", "cofagrigus"]
    assert scorer.team_score(team) == pytest.approx(8.585583058900703)
    expected = scorer.average_matchup("pangoro", BOSS) + 0.5 * sum(
        scorer.average_matchup(name, BOSS) for name in team[1:]
    )
    assert scorer.team_score(team) == pytest.approx(expected)


def test_scorer_team_score_changes_when_own_pokemon_changes(scorer: upstream.Scorer) -> None:
    """Scorer.team_score：换了自己那只（第一个），分数变。"""
    assert scorer.team_score(["glalie", "rhydon", "ditto", "starmie"]) == pytest.approx(
        8.54533599240588
    )


# ---- schedule_of ----


def test_schedule_of_lists_events_in_order_with_catch_before_each_node() -> None:
    """schedule_of：每个节点（起点除外）前面一次 catch，路上的事件按先后排，树果不算。"""
    assert upstream.schedule_of(ROUTE, EVENTS) == SCHEDULE


def test_schedule_of_without_events_is_three_catches() -> None:
    """schedule_of：路上没有事件时只有三次 catch。"""
    assert upstream.schedule_of(ROUTE, {}) == ["catch", "catch", "catch"]


def test_schedule_of_ignores_berry() -> None:
    """schedule_of：只有树果的路线，排出来还是三次 catch。"""
    assert upstream.schedule_of(ROUTE, {"2-1": ["berry"]}) == ["catch", "catch", "catch"]


def test_schedule_of_other_path_puts_events_at_their_positions() -> None:
    """schedule_of：另一条路线 ((1,1),(2,3),(3,3))，起点的背包客在最前面，最后一段路的研究员在最后。"""
    path: Route = ((1, 1), (2, 3), (3, 3))
    events = {"3-3>4-0": ["scientist"], "0-0": ["backpacker"]}
    assert upstream.schedule_of(path, events) == [
        "backpacker",
        "catch",
        "catch",
        "catch",
        "scientist",
    ]


# ---- Walker ----


def test_walker_initial_state(make_walker: WalkerFactory) -> None:
    """Walker：开始时路线上三关的对手、事件先后、队伍，还没抓到过。"""
    walker = make_walker()
    assert walker.opponents == ["swoobat", "tauros", "torkoal"]
    assert walker.schedule == SCHEDULE
    assert (walker.index, walker.caught) == (0, 0)
    assert walker.team == ["pangoro", "maractus", "galvantula", "cofagrigus"]


def test_walker_without_events_reads_table_for_map_type_and_layout(
    tmp_path: Path, lair0: Lair
) -> None:
    """Walker：events 不给时按 seed 算出的地图类型（2x2）和布局（4）取 lair_event_LUT.json 里的事件。

    用临时目录里一份写好的表，不读仓库里会变的那份。
    """
    directory = tmp_path / "swsh"
    shutil.copytree(GameConfig.data_dir, directory)
    table = {"2x2": {"4": {"0-0>1-0": ["backpacker"], "2-1>3-2": ["scientist"]}}}
    (directory / "lair_event_LUT.json").write_text(json.dumps(table), encoding="utf-8")

    class TmpConfig(GameConfig):
        data_dir = directory

    data = GameData(TmpConfig())
    walker = upstream.Walker(lair0, data, BOSS, ROUTE, team_of(lair0, 0))
    assert walker.schedule == ["backpacker", "catch", "catch", "scientist", "catch"]


def test_walker_copy_is_independent_of_original(make_walker: WalkerFactory) -> None:
    """Walker.copy：改副本的队伍、随机数、已用过的宝可梦、进度，原来的都不变。"""
    walker = make_walker()
    before = (walker.rng.s0, walker.rng.s1)
    used = set(walker.used)
    other = walker.copy()
    other.team[0] = "X"
    other.used.add((1, 1))
    other.rng.next_u32()
    other.catch(True)
    assert walker.team == ["pangoro", "maractus", "galvantula", "cofagrigus"]
    assert (walker.rng.s0, walker.rng.s1) == before
    assert walker.used == used
    assert (walker.index, walker.caught) == (0, 0)


def test_walker_copy_has_same_state(make_walker: WalkerFactory) -> None:
    """Walker.copy：刚复制出来的副本，随机数和队伍和原来一样，往后推出的结果也一样。"""
    walker = make_walker()
    other = walker.copy()
    assert (other.rng.s0, other.rng.s1) == (walker.rng.s0, walker.rng.s1)
    assert other.team == walker.team
    walker.scientist(True)
    other.scientist(True)
    assert other.team == walker.team


def test_walker_next_event_follows_schedule_then_none(make_walker: WalkerFactory) -> None:
    """Walker.next_event：先是 schedule 里的第一件事，走完所有事件之后是 None。"""
    walker = make_walker()
    assert walker.next_event() == "scientist"
    walker.replay([False] * 10)
    assert walker.next_event() is None


def test_walker_left_shrinks_as_pokemon_are_caught(make_walker: WalkerFactory) -> None:
    """Walker.left：抓完现在这几只之后还要打的对手：开始是三个，抓一只剩两个，抓到第三只剩一个（最后一关的）。"""
    walker = make_walker()
    assert walker.left() == ["swoobat", "tauros", "torkoal"]
    walker.side_events(lambda w: False)
    walker.catch(False)
    assert walker.left() == ["tauros", "torkoal"]
    walker.side_events(lambda w: False)
    walker.catch(False)
    assert walker.left() == ["torkoal"]


def test_walker_catch_with_take_replaces_own_pokemon(make_walker: WalkerFactory) -> None:
    """Walker.catch：自己换（take 为 True），新抓到的 swoobat 成为自己，三个队友不变，往下走一件事。"""
    walker = make_walker()
    walker.side_events(lambda w: False)
    walker.catch(True)
    assert walker.team == ["swoobat", "maractus", "galvantula", "emolga"]
    assert (walker.index, walker.caught) == (2, 1)
    assert walker.next_event() == "backpacker"


def test_walker_catch_without_take_gives_it_to_a_teammate(make_walker: WalkerFactory) -> None:
    """Walker.catch：自己不换（take 为 False），按 seed 推出队友 1 换上 swoobat，自己不变。"""
    walker = make_walker()
    walker.side_events(lambda w: False)
    walker.catch(False)
    assert walker.team == ["pangoro", "swoobat", "galvantula", "emolga"]
    assert (walker.index, walker.caught) == (2, 1)


def test_walker_offer_returns_scientist_pokemon_without_changing_state(
    make_walker,
) -> None:
    """Walker.offer：现在遇到研究员的话自己换会拿到 sandslash；队伍、进度、随机数都不变。"""
    walker = make_walker()
    fresh = make_walker()
    assert walker.offer() == "sandslash"
    assert walker.team == fresh.team
    assert walker.index == 0
    assert (walker.rng.s0, walker.rng.s1) == (fresh.rng.s0, fresh.rng.s1)
    assert walker.used == fresh.used


def test_walker_scientist_with_take_gives_own_the_offered_pokemon(
    make_walker,
) -> None:
    """Walker.scientist：自己换，自己变成 sandslash（和 offer 说的一样），队友不变，推到下一件事 catch。"""
    walker = make_walker()
    walker.scientist(True)
    assert walker.team == ["sandslash", "maractus", "galvantula", "cofagrigus"]
    assert (walker.index, walker.next_event()) == (1, "catch")


def test_walker_scientist_without_take_gives_a_teammate_the_pokemon(
    make_walker,
) -> None:
    """Walker.scientist：自己不换，按 seed 推出队友 2 换成 emolga，自己不变。"""
    walker = make_walker()
    walker.scientist(False)
    assert walker.team == ["pangoro", "maractus", "galvantula", "emolga"]
    assert (walker.index, walker.next_event()) == (1, "catch")


def test_walker_scientist_marks_given_pokemon_as_used(make_walker: WalkerFactory) -> None:
    """Walker.scientist：研究员给出的宝可梦记进已用过的，数量加 1。"""
    walker = make_walker()
    before = len(walker.used)
    walker.scientist(True)
    assert len(walker.used) == before + 1


def test_walker_backpacker_advances_index_and_uses_random_numbers(
    make_walker,
) -> None:
    """Walker.backpacker：只往下走一件事，队伍不变，但随机数状态变了。"""
    walker = make_walker()
    walker.side_events(lambda w: False)
    walker.catch(False)
    team = list(walker.team)
    state = (walker.rng.s0, walker.rng.s1)
    walker.backpacker()
    assert (walker.index, walker.next_event()) == (3, "catch")
    assert walker.team == team
    assert (walker.rng.s0, walker.rng.s1) != state


def test_walker_replay_with_no_choices_stays_at_first_decision(make_walker: WalkerFactory) -> None:
    """Walker.replay：没有做过任何决定，停在第一个要做决定的地方（研究员）。"""
    walker = make_walker()
    walker.replay([])
    assert (walker.index, walker.next_event()) == (0, "scientist")
    assert walker.team == ["pangoro", "maractus", "galvantula", "cofagrigus"]


def test_walker_replay_one_choice_applies_scientist_then_stops_at_catch(
    make_walker,
) -> None:
    """Walker.replay：做过一个决定（研究员换），推到下一个要决定的地方（抓到）停下。"""
    walker = make_walker()
    walker.replay([True])
    assert walker.team == ["sandslash", "maractus", "galvantula", "cofagrigus"]
    assert (walker.index, walker.next_event()) == (1, "catch")


def test_walker_replay_two_choices_runs_through_backpacker_without_a_choice(
    make_walker,
) -> None:
    """Walker.replay：决定了研究员不换、抓到换，之后遇到的背包客不用决定，直接推过去，停在下一个 catch 前。"""
    walker = make_walker()
    walker.replay([False, True])
    assert walker.team == ["swoobat", "maractus", "galvantula", "emolga"]
    assert (walker.index, walker.next_event(), walker.caught) == (3, "catch", 1)


def test_walker_replay_all_choices_ends_the_route(make_walker: WalkerFactory) -> None:
    """Walker.replay：把所有决定都推完（5 个：研究员、抓、抓、研究员、抓），事件走完，next_event 是 None。"""
    walker = make_walker()
    walker.replay([False, True, False, False, True])
    assert walker.team == ["torkoal", "seadra", "galvantula", "tauros"]
    assert (walker.index, walker.next_event(), walker.caught) == (7, None, 3)


def test_walker_replay_ignores_extra_choices(make_walker: WalkerFactory) -> None:
    """Walker.replay：决定比事件多时，事件走完就停，多出来的不用。"""
    walker = make_walker()
    walker.replay([False] * 10)
    assert (walker.index, walker.next_event(), walker.caught) == (7, None, 3)


def test_walker_side_events_stops_before_first_catch(make_walker: WalkerFactory) -> None:
    """Walker.side_events：从开头推研究员，到下一次抓到为止；decide 返回 True 时自己换。"""
    walker = make_walker()
    walker.side_events(lambda w: True)
    assert walker.team == ["sandslash", "maractus", "galvantula", "cofagrigus"]
    assert (walker.index, walker.next_event()) == (1, "catch")


def test_walker_side_events_decide_false_gives_teammate_the_pokemon(
    make_walker,
) -> None:
    """Walker.side_events：decide 返回 False 时研究员给队友。"""
    walker = make_walker()
    walker.side_events(lambda w: False)
    assert walker.team == ["pangoro", "maractus", "galvantula", "emolga"]


def test_walker_side_events_passes_walker_to_decide(make_walker: WalkerFactory) -> None:
    """Walker.side_events：遇到研究员时调用 decide，传进去的是这个 Walker，调用一次。"""
    walker = make_walker()
    seen: list[upstream.Walker] = []

    def decide(w: upstream.Walker) -> bool:
        seen.append(w)
        return False

    walker.side_events(decide)
    assert seen == [walker]


def test_walker_side_events_skips_backpacker_and_stops_at_catch(
    make_walker,
) -> None:
    """Walker.side_events：停在 catch 前，不处理 catch；背包客照推，不问 decide。"""
    walker = make_walker()
    walker.side_events(lambda w: False)
    walker.catch(False)
    assert walker.next_event() == "backpacker"
    walker.side_events(lambda w: pytest.fail("背包客不该问 decide"))
    assert (walker.index, walker.next_event()) == (3, "catch")


# ---- decide_scientist、decide_catch、best_path、plan_swaps ----


def test_decide_scientist_false_when_team_score_not_higher(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_scientist：首发选界面第 2 只，前面的决定是 不换、不换、不换，推到后面的研究员面前
    （maractus、swoobat、galvantula、tauros）：换 7.141、不换 7.439，不换。
    """
    walker = make_walker(2)
    walker.replay([False, False, False])
    take, scores = upstream.decide_scientist(scorer, walker)
    assert take is False
    assert scores["换"] == pytest.approx(7.141, abs=0.001)
    assert scores["不换"] == pytest.approx(7.439, abs=0.001)


def test_decide_scientist_true_when_team_score_higher(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_scientist：首发选界面第 2 只，推到第一个研究员面前：换 8.507、不换 7.779，换。"""
    take, scores = upstream.decide_scientist(scorer, make_walker(2))
    assert take is True
    assert scores["换"] == pytest.approx(8.507, abs=0.001)
    assert scores["不换"] == pytest.approx(7.779, abs=0.001)


def test_decide_scientist_compares_whole_teams_after_each_choice(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_scientist：两边的分就是 Walker 推完 scientist(True) 和 scientist(False) 之后整个队伍的队伍分
    （自己不换时 NPC 换掉的那一格也算进去）。
    """
    walker = make_walker(0)
    swap = walker.copy()
    swap.scientist(True)
    keep = walker.copy()
    keep.scientist(False)
    assert keep.team != walker.team
    _, scores = upstream.decide_scientist(scorer, walker)
    assert scores["换"] == pytest.approx(scorer.team_score(swap.team))
    assert scores["不换"] == pytest.approx(scorer.team_score(keep.team))


def test_decide_scientist_swaps_when_only_the_npc_swap_lowers_the_keep_score(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_scientist：首发选界面第 0 只，推到第一个研究员面前（pangoro、maractus、galvantula、cofagrigus）。
    自己不换时按 seed 第 4 格的 cofagrigus 会被 NPC 换成 emolga：不换 7.885、换 8.228，换。
    旧算法拿现在的队伍当不换的结果（cofagrigus 还在），只把第 1 格换成 sandslash 的队伍比不过它，会不换；
    这个例子里新旧结论不同。
    """
    walker = make_walker(0)
    old_swap_team = [walker.offer(), *walker.team[1:]]
    assert scorer.team_score(old_swap_team) < scorer.team_score(walker.team)
    take, scores = upstream.decide_scientist(scorer, walker)
    assert take is True
    assert scores["换"] == pytest.approx(8.228, abs=0.001)
    assert scores["不换"] == pytest.approx(7.885, abs=0.001)


def test_decide_scientist_swaps_at_later_scientist_where_old_rule_would_not(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_scientist：首发选界面第 1 只，前面的决定是 不换、不换、换，推到后面的研究员面前
    （tauros、swoobat、cofagrigus、emolga，研究员给 tangela）：自己不换时 boltund 会换走第 3 格，
    换 7.449、不换 7.241，换；旧算法只比现在的队伍，会不换。
    """
    walker = make_walker(1)
    walker.replay([False, False, True])
    assert walker.team == ["tauros", "swoobat", "cofagrigus", "emolga"]
    old_swap_team = [walker.offer(), *walker.team[1:]]
    assert scorer.team_score(old_swap_team) <= scorer.team_score(walker.team)
    take, scores = upstream.decide_scientist(scorer, walker)
    assert take is True
    assert scores["换"] == pytest.approx(7.449, abs=0.001)
    assert scores["不换"] == pytest.approx(7.241, abs=0.001)


def test_decide_scientist_false_when_both_team_scores_are_equal(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_scientist：换和不换推完之后的队伍分一样高时不换（队伍分用替身，对任何队伍都返回 5.0；
    首发选界面第 2 只，开局的研究员）。
    """

    class ConstantScorer(upstream.Scorer):
        def team_score(
            self, team: Sequence[str], hps: Sequence[float] | None = None, lives: int = 4
        ) -> float:
            return 5.0

    tied = ConstantScorer(scorer.data, BOSS)
    take, scores = upstream.decide_scientist(tied, make_walker(2))
    assert take is False
    assert scores["换"] == scores["不换"] == 5.0


def test_decide_scientist_does_not_change_walker(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_scientist：只是判断，两种走法都在副本上推，Walker 的队伍、进度、随机数不变。"""
    walker = make_walker(2)
    upstream.decide_scientist(scorer, walker)
    assert walker.team == ["maractus", "cofagrigus", "galvantula", "pangoro"]
    assert walker.index == 0
    assert walker.offer() == "sandslash"


def test_decide_scientist_false_when_offered_pokemon_is_not_a_rental(
    make_walker: WalkerFactory,
) -> None:
    """decide_scientist：研究员给的不在 scorer.rentals 里时不换。"""
    walker = make_walker(2)
    small = upstream.Scorer(walker.data, BOSS)
    small.rentals = [name for name in small.rentals if name != "sandslash"]
    take, _ = upstream.decide_scientist(small, walker)
    assert take is False


def test_decide_catch_keeps_when_not_swapping_is_better(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_catch：首发选界面第 0 只，推到第一次抓到：换 6.967、不换 7.706，不换。"""
    walker = make_walker(0)
    walker.side_events(lambda w: False)
    take, scores = upstream.decide_catch(scorer, walker)
    assert take is False
    assert scores["换"] == pytest.approx(6.967185833641581)
    assert scores["不换"] == pytest.approx(7.705870355211514)


def test_decide_catch_swaps_when_swapping_is_better(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_catch：首发选界面第 2 只，推到第一次抓到：换 7.420、不换 7.147，换。"""
    walker = make_walker(2)
    walker.side_events(lambda w: False)
    take, scores = upstream.decide_catch(scorer, walker)
    assert take is True
    assert scores["换"] == pytest.approx(7.420420152770807)
    assert scores["不换"] == pytest.approx(7.14671473429535)


def test_decide_catch_does_not_change_walker(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_catch：两种走法都在副本上推，Walker 本身的队伍和进度不变。"""
    walker = make_walker(2)
    walker.side_events(lambda w: False)
    team, index = list(walker.team), walker.index
    upstream.decide_catch(scorer, walker)
    assert (walker.team, walker.index, walker.caught) == (team, index, 0)


def test_best_path_returns_highest_route_score(scorer: upstream.Scorer, lair0: Lair) -> None:
    """best_path：2x2 地图上所有路线里路线分最高的是 (1,1)、(2,2)、(3,1)，分数 20.356。"""
    path, score = upstream.best_path(scorer, lair0.encounters(), lair0.map_type())
    assert path == ((1, 1), (2, 2), (3, 1))
    assert score == pytest.approx(20.355610916828724)


def catches(choices: list[Choice]) -> list[bool]:
    """plan_choices 结果里抓到后换不换的那几项，按先后。"""
    return [take for event, take in choices if event == "catch"]


def test_plan_choices_starter_zero_catch_choices_match_old_plan_swaps(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """plan_choices：首发选界面第 0 只，其中 catch 的三项和改动前 plan_swaps 算出来的一样（不换、换、换；
    第一个研究员面前选换，后面队伍变了，所以后两关换）。
    """
    choices = upstream.plan_choices(scorer, make_walker(0))
    assert catches(choices) == [False, True, True]


def test_plan_choices_starter_zero_lists_scientists_and_catches_in_order(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """plan_choices：首发选界面第 0 只，按路上遇到的先后记下每一个决定：研究员换、抓不换、抓换、研究员不换、抓换
    （背包客不用决定，不在里面；期望值是改动前逐个调 decide_scientist、decide_catch 跑出来的）。
    """
    assert upstream.plan_choices(scorer, make_walker(0)) == [
        ("scientist", True),
        ("catch", False),
        ("catch", True),
        ("scientist", False),
        ("catch", True),
    ]


def test_plan_choices_starter_one_choices(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """plan_choices：首发选界面第 1 只，catch 的三项和改动前 plan_swaps 一样（不换、换、不换）。"""
    choices = upstream.plan_choices(scorer, make_walker(1))
    assert catches(choices) == [False, True, False]
    assert choices == [
        ("scientist", True),
        ("catch", False),
        ("catch", True),
        ("scientist", True),
        ("catch", False),
    ]


def test_plan_choices_starter_two_catch_choices_match_old_plan_swaps(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """plan_choices：首发选界面第 2 只，catch 的三项和改动前 plan_swaps 一样（三关都换）。"""
    choices = upstream.plan_choices(scorer, make_walker(2))
    assert catches(choices) == [True, True, True]
    assert [take for event, take in choices if event == "scientist"] == [True, False]


def test_plan_choices_without_events_has_only_catch_choices(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """plan_choices：路上没有研究员时，首发选界面第 2 只的结果只有 catch 三项：[换, 换, 不换]
    （和改动前 plan_swaps 一样）。
    """
    assert upstream.plan_choices(scorer, make_walker(2, {})) == [
        ("catch", True),
        ("catch", True),
        ("catch", False),
    ]


def test_plan_choices_scientist_items_match_deciding_one_by_one(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """plan_choices：每一项都和「把前面的决定推完，在那个地方调 decide_scientist / decide_catch」的结果一样，
    事件的先后和 Walker 的 schedule 一致（背包客不记）。
    """
    walker = make_walker(0)
    choices = upstream.plan_choices(scorer, walker)
    replay = make_walker(0)
    for event, take in choices:
        while replay.next_event() == "backpacker":
            replay.backpacker()
        assert replay.next_event() == event
        if event == "scientist":
            assert take == upstream.decide_scientist(scorer, replay)[0]
            replay.scientist(take)
        else:
            assert take == upstream.decide_catch(scorer, replay)[0]
            replay.catch(take)
    assert replay.next_event() in (None, "backpacker")


def test_plan_choices_does_not_change_walker(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """plan_choices：在副本上推，传进去的 Walker 队伍和进度不变。"""
    walker = make_walker(2)
    upstream.plan_choices(scorer, walker)
    assert (walker.index, walker.caught) == (0, 0)
    assert walker.team == ["maractus", "cofagrigus", "galvantula", "pangoro"]


def test_plan_swaps_is_removed() -> None:
    """plan_swaps 已经删掉（换成 plan_choices）。"""
    assert not hasattr(upstream, "plan_swaps")


# ---- 血量：team_score、decide_catch、decide_scientist ----

PANGORO_TEAM = ["pangoro", "maractus", "galvantula", "cofagrigus"]


def discounted_score(
    scorer: upstream.Scorer, team: Sequence[str], hps: Sequence[float], lives: int
) -> float:
    """按约定自己算的队伍分：每只的相性分乘 (血量 + 命数 - 1) / 命数，再按「自己 + 0.5 × 三个队友」加起来。"""
    return sum(
        scorer.average_matchup(name, BOSS) * (1.0 if index == 0 else 0.5) * (hp + lives - 1) / lives
        for index, (name, hp) in enumerate(zip(team, hps, strict=True))
    )


def test_team_score_without_hp_and_lives_is_unchanged(scorer: upstream.Scorer) -> None:
    """team_score：不传血量、命数时和改动前的分一样（pangoro 首发的队伍 8.5856）；传全部满血、4 条命也一样。"""
    assert scorer.team_score(PANGORO_TEAM) == pytest.approx(8.585583058900703)
    assert scorer.team_score(PANGORO_TEAM, [1.0, 1.0, 1.0, 1.0], 4) == pytest.approx(
        8.585583058900703
    )


def test_team_score_half_hp_with_four_lives_discounts_by_seven_eighths(
    scorer: upstream.Scorer,
) -> None:
    """team_score：自己半血、4 条命，自己的那一份乘 (0.5 + 4 - 1) / 4 = 0.875。"""
    own = scorer.average_matchup("pangoro", BOSS)
    expected = scorer.team_score(PANGORO_TEAM) - own * (1 - 0.875)
    assert scorer.team_score(PANGORO_TEAM, [0.5, 1.0, 1.0, 1.0], 4) == pytest.approx(expected)


def test_team_score_half_hp_with_one_life_discounts_by_half(scorer: upstream.Scorer) -> None:
    """team_score：自己半血、1 条命，自己的那一份乘 (0.5 + 1 - 1) / 1 = 0.5。"""
    own = scorer.average_matchup("pangoro", BOSS)
    expected = scorer.team_score(PANGORO_TEAM) - own * 0.5
    assert scorer.team_score(PANGORO_TEAM, [0.5, 1.0, 1.0, 1.0], 1) == pytest.approx(expected)


def test_team_score_discounts_teammates_before_halving(scorer: upstream.Scorer) -> None:
    """team_score：队友半血、2 条命，队友的相性分先乘 (0.5 + 2 - 1) / 2 = 0.75，再乘队友的 0.5。"""
    mate = scorer.average_matchup("maractus", BOSS)
    expected = scorer.team_score(PANGORO_TEAM) - mate * 0.5 * (1 - 0.75)
    assert scorer.team_score(PANGORO_TEAM, [1.0, 0.5, 1.0, 1.0], 2) == pytest.approx(expected)


def test_team_score_full_hp_ignores_lives(scorer: upstream.Scorer) -> None:
    """team_score：全部满血时，命数是多少都和满血 4 条命的分一样。"""
    for lives in (1, 2, 3):
        assert scorer.team_score(PANGORO_TEAM, [1.0] * 4, lives) == pytest.approx(
            scorer.team_score(PANGORO_TEAM)
        )


def after_side_events(make_walker: WalkerFactory, starter: int) -> upstream.Walker:
    """首发选界面第 starter 只，开局的研究员不换，停在第一次抓到。"""
    walker = make_walker(starter)
    walker.side_events(lambda w: False)
    return walker


def test_decide_catch_full_hp_swaps_in_case_where_npc_takes_when_not_swapping(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_catch：首发选界面第 2 只，开局研究员不换，队伍是 maractus、cofagrigus、galvantula、emolga，
    抓到 swoobat。自己不换时第 2 格的 cofagrigus 会被队友拿走换成 swoobat。传全部满血、4 条命：换 7.420、
    不换 7.147，换（和不传一样）。
    """
    walker = after_side_events(make_walker, 2)
    take, scores = upstream.decide_catch(scorer, walker, [1.0, 1.0, 1.0, 1.0], 4)
    assert take is True
    assert scores["换"] == pytest.approx(7.420420152770807)
    assert scores["不换"] == pytest.approx(7.14671473429535)


def test_decide_catch_does_not_swap_when_the_npc_who_takes_it_is_hurt(
    scorer: upstream.Scorer,
    make_walker: WalkerFactory,
) -> None:
    """decide_catch：同上，被队友拿走的第 2 格 cofagrigus 只剩 0.1 血：自己换的话它还是残血留在队里，
    自己不换的话它被换成满血的 swoobat。换 6.972、不换 7.147，不换（满血时是换）。
    拿走的那一格血量记成 1：不换的分里第 2 格按满血算。
    """
    walker = after_side_events(make_walker, 2)
    hps = [1.0, 0.1, 1.0, 1.0]
    take, scores = upstream.decide_catch(scorer, walker, hps, 4)
    assert take is False
    swap = walker.copy()
    swap.catch(True)
    keep = walker.copy()
    keep.catch(False)
    assert keep.team[1] == "swoobat"
    assert scores["换"] == pytest.approx(
        discounted_score(scorer, swap.team, [1.0, 0.1, 1.0, 1.0], 4)
    )
    assert scores["不换"] == pytest.approx(
        discounted_score(scorer, keep.team, [1.0, 1.0, 1.0, 1.0], 4)
    )
    assert scores["换"] == pytest.approx(6.971804420483234)
    assert scores["不换"] == pytest.approx(7.14671473429535)


def test_decide_catch_swapped_in_own_slot_counts_as_full_hp(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_catch：自己只剩 0.3 血时，换成抓到的 swoobat 之后第 1 格是满血（换的分里第 1 格按满血算），
    不换的话自己还是 0.3 血（被拿走的第 2 格本来就是满血）。
    """
    walker = after_side_events(make_walker, 2)
    hps = [0.3, 1.0, 1.0, 1.0]
    _, scores = upstream.decide_catch(scorer, walker, hps, 4)
    swap = walker.copy()
    swap.catch(True)
    keep = walker.copy()
    keep.catch(False)
    assert scores["换"] == pytest.approx(scorer.team_score(swap.team))
    assert scores["不换"] == pytest.approx(discounted_score(scorer, keep.team, hps, 4))


def test_decide_catch_uses_lives_to_discount_hurt_pokemon(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_catch：命数少了，残血的折扣更重：同样第 2 格 0.1 血，只剩 1 条命时不换的分里第 2 格是满血的 swoobat，
    换的分里残血的 cofagrigus 只算 0.1。不换 7.147，不换。
    """
    walker = after_side_events(make_walker, 2)
    take, scores = upstream.decide_catch(scorer, walker, [1.0, 0.1, 1.0, 1.0], 1)
    swap = walker.copy()
    swap.catch(True)
    assert take is False
    assert scores["换"] == pytest.approx(
        discounted_score(scorer, swap.team, [1.0, 0.1, 1.0, 1.0], 1)
    )


def test_decide_scientist_flips_to_not_swap_when_the_npc_slot_is_hurt(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_scientist：首发选界面第 0 只，第一个研究员面前（pangoro、maractus、galvantula、cofagrigus）。
    满血时换 8.228、不换 7.885，换；自己不换时第 4 格的 cofagrigus 会被 NPC 换成满血的 emolga，
    cofagrigus 只剩 0.1 血时：换 7.779（残血的 cofagrigus 还留在队里）、不换 7.885，不换。
    """
    walker = make_walker(0)
    full_take, _ = upstream.decide_scientist(scorer, walker, [1.0] * 4, 4)
    assert full_take is True
    take, scores = upstream.decide_scientist(scorer, walker, [1.0, 1.0, 1.0, 0.1], 4)
    assert take is False
    assert scores["换"] == pytest.approx(7.779206669738697)
    assert scores["不换"] == pytest.approx(7.885399255865283)


def test_decide_scientist_swapped_in_own_slot_counts_as_full_hp(
    scorer: upstream.Scorer, make_walker: WalkerFactory
) -> None:
    """decide_scientist：自己只剩 0.3 血，研究员换成 sandslash 之后第 1 格是满血：换的分用满血的第 1 格算，
    不换的分里自己仍是 0.3 血、第 4 格（被 NPC 换成 emolga）是满血。
    """
    walker = make_walker(0)
    hps = [0.3, 1.0, 1.0, 1.0]
    _, scores = upstream.decide_scientist(scorer, walker, hps, 4)
    swap = walker.copy()
    swap.scientist(True)
    keep = walker.copy()
    keep.scientist(False)
    assert scores["换"] == pytest.approx(scorer.team_score(swap.team))
    assert scores["不换"] == pytest.approx(discounted_score(scorer, keep.team, hps, 4))


# ---- decide_catch_now：没有 seed 时抓到后换不换（只看队伍、血量、命数和刚抓到的那只）----

NOW_TEAM = ["pangoro", "maractus", "galvantula", "cofagrigus"]
FULL = [1.0, 1.0, 1.0, 1.0]


def expected_now_scores(
    scorer: upstream.Scorer,
    caught: str,
    hps: Sequence[float],
    lives: int,
) -> dict[str, float]:
    """「不换」是现在的队伍，「换」是自己换成刚抓到的（满血）：都用 Scorer.team_score 算。"""
    return {
        "不换": scorer.team_score(NOW_TEAM, hps, lives),
        "换": scorer.team_score([caught, *NOW_TEAM[1:]], [1.0, *hps[1:]], lives),
    }


def test_decide_catch_now_swaps_when_caught_makes_better_team(scorer: upstream.Scorer) -> None:
    """全部满血：刚抓到的 rhydon（对 tapu-lele 比 pangoro 强）换进来的队伍分（9.09）比不换（8.59）高，换。"""
    take, scores = upstream.decide_catch_now(scorer, NOW_TEAM, FULL, 4, "rhydon")
    assert take is True
    assert scores == pytest.approx(expected_now_scores(scorer, "rhydon", FULL, 4))
    assert scores["换"] == pytest.approx(9.087723295557533)
    assert scores["不换"] == pytest.approx(8.585583058900703)


def test_decide_catch_now_keeps_own_when_caught_makes_worse_team(scorer: upstream.Scorer) -> None:
    """全部满血：刚抓到的 fraxure 换进来的队伍分（7.71）比不换（8.59）低，不换。"""
    take, scores = upstream.decide_catch_now(scorer, NOW_TEAM, FULL, 4, "fraxure")
    assert take is False
    assert scores == pytest.approx(expected_now_scores(scorer, "fraxure", FULL, 4))


def test_decide_catch_now_counts_lives_when_own_is_hurt(scorer: upstream.Scorer) -> None:
    """自己只剩 10% 血：剩 4 条命时不换的分（7.77）还是比换成 fraxure（7.71）高，不换；
    剩 2 条命时不换的分掉到 6.95，换成满血的 fraxure 更高，换。
    """
    hps = [0.1, 1.0, 1.0, 1.0]
    assert upstream.decide_catch_now(scorer, NOW_TEAM, hps, 4, "fraxure")[0] is False
    take, scores = upstream.decide_catch_now(scorer, NOW_TEAM, hps, 2, "fraxure")
    assert take is True
    assert scores == pytest.approx(expected_now_scores(scorer, "fraxure", hps, 2))


@pytest.mark.parametrize(
    ("hps", "expected"),
    [([0.2, 0.9, 0.8, 0.7], True), ([0.9, 0.2, 0.8, 0.7], False)],
)
def test_decide_catch_now_without_caught_swaps_only_when_own_has_lowest_hp(
    scorer: upstream.Scorer, hps: list[float], expected: bool
) -> None:
    """读不出刚抓到的是谁（caught 是 None）：自己血最少才换（上游的做法），队友里有血更少的就不换。"""
    assert upstream.decide_catch_now(scorer, NOW_TEAM, hps, 4, None)[0] is expected


# ---- 没有 seed 时按属性选路线 ----

BEST_TYPE = "steel"
WORST_TYPE = "fighting"


def types_with_path(target: Route) -> dict[str, list[str | None]]:
    """每层节点的属性：target 经过的三个节点是 steel（对 tapu-lele 平均分最高），其余都是 fighting（最低）。"""
    types: dict[str, list[str | None]] = {
        "1": [WORST_TYPE] * 2,
        "2": [WORST_TYPE] * 4,
        "3": [WORST_TYPE] * 4,
    }
    for row, col in target:
        types[str(row)][col] = BEST_TYPE
    return types


def test_scorer_type_matchup_orders_types_by_average_rental_matchup(
    scorer: upstream.Scorer,
) -> None:
    """Scorer.type_matchup：对 tapu-lele，钢属性的租借宝可梦平均分（4.47）最高，格斗（2.67）最低。"""
    assert scorer.type_matchup("steel") == pytest.approx(4.472305674729193)
    assert scorer.type_matchup("fighting") == pytest.approx(2.667481694889945)


@pytest.mark.parametrize("type_id", [None, "no-such-type"])
def test_scorer_type_matchup_falls_back_to_average_of_all_rentals(
    scorer: upstream.Scorer, type_id: str | None
) -> None:
    """Scorer.type_matchup：属性是 None（没读到）或者没有租借宝可梦是这个属性，取全部租借宝可梦的平均（3.15）。"""
    assert scorer.type_matchup(type_id) == pytest.approx(3.1533556232420614)


def test_scorer_type_route_score_weights_nodes_one_two_three(scorer: upstream.Scorer) -> None:
    """Scorer.type_route_score：三个节点的权重是 1、2、3。"""
    steel, fighting = scorer.type_matchup("steel"), scorer.type_matchup("fighting")
    assert scorer.type_route_score(["steel", "fighting", "fighting"]) == pytest.approx(
        steel + 2 * fighting + 3 * fighting
    )
    assert scorer.type_route_score(["fighting", "fighting", "steel"]) == pytest.approx(
        fighting + 2 * fighting + 3 * steel
    )


@pytest.mark.parametrize("map_type", ["2x2", "2x3", "3x2"])
@pytest.mark.parametrize("index", [0, 3, -1])
def test_best_type_path_picks_the_route_through_best_type_nodes(
    scorer: upstream.Scorer, map_type: str, index: int
) -> None:
    """best_type_path：每种地图类型里，只有 paths() 里某一条路线的三个节点是 steel、其余节点都是 fighting，
    选出的就是这一条，分是 1×steel + 2×steel + 3×steel。
    """
    target = paths(map_type)[index]
    path, score = upstream.best_type_path(scorer, types_with_path(target), map_type)
    assert path == target
    assert score == pytest.approx(6 * scorer.type_matchup(BEST_TYPE))


@pytest.mark.parametrize("map_type", ["2x2", "2x3", "3x2"])
def test_best_type_path_takes_first_route_when_all_types_are_unknown(
    scorer: upstream.Scorer, map_type: str
) -> None:
    """best_type_path：所有节点的属性都没读到（None），每条路线分一样，取 paths() 里的第一条（最左边的），
    分是 6 × 全部租借的平均。
    """
    types: dict[str, list[str | None]] = {"1": [None] * 2, "2": [None] * 4, "3": [None] * 4}
    path, score = upstream.best_type_path(scorer, types, map_type)
    assert path == paths(map_type)[0]
    assert score == pytest.approx(6 * 3.1533556232420614)


# ---- 没有 seed 时研究员 ----


def seen_except(scorer: upstream.Scorer, *unseen: str) -> set[str]:
    """除了 unseen 里的几只，租借宝可梦都见过。"""
    return set(scorer.rentals) - set(unseen)


def test_guess_scientist_offer_takes_middle_one_of_unseen(scorer: upstream.Scorer) -> None:
    """guess_scientist_offer：没见过的只有 pyukumuku（1.98）、amoonguss（3.01）、copperajah（5.52）三只，
    对 tapu-lele 的分排中间的是 amoonguss。
    """
    seen = seen_except(scorer, "pyukumuku", "amoonguss", "copperajah")
    assert upstream.guess_scientist_offer(scorer, seen) == "amoonguss"


def test_guess_scientist_offer_takes_higher_of_middle_two_when_even(
    scorer: upstream.Scorer,
) -> None:
    """guess_scientist_offer：没见过的是 pyukumuku（1.98）、amoonguss（3.01）、doublade（5.46）、copperajah（5.52）
    四只，取中间两只里高的 doublade。
    """
    seen = seen_except(scorer, "pyukumuku", "amoonguss", "doublade", "copperajah")
    assert upstream.guess_scientist_offer(scorer, seen) == "doublade"


def test_guess_scientist_offer_is_none_when_all_rentals_are_seen(scorer: upstream.Scorer) -> None:
    """guess_scientist_offer：租借宝可梦都见过了，返回 None。"""
    assert upstream.guess_scientist_offer(scorer, set(scorer.rentals)) is None


def test_decide_scientist_now_swaps_when_offer_makes_better_team(scorer: upstream.Scorer) -> None:
    """decide_scientist_now：给的是 copperajah（5.52，比自己 pangoro 的 3.64 强），换，分和 team_score 一样。"""
    take, scores = upstream.decide_scientist_now(scorer, NOW_TEAM, FULL, 4, "copperajah")
    assert take is True
    assert scores == pytest.approx(expected_now_scores(scorer, "copperajah", FULL, 4))


def test_decide_scientist_now_keeps_own_when_offer_makes_worse_team(
    scorer: upstream.Scorer,
) -> None:
    """decide_scientist_now：给的是 pyukumuku（1.98，比自己弱），不换。"""
    take, scores = upstream.decide_scientist_now(scorer, NOW_TEAM, FULL, 4, "pyukumuku")
    assert take is False
    assert scores == pytest.approx(expected_now_scores(scorer, "pyukumuku", FULL, 4))


def test_decide_scientist_now_without_offer_does_not_swap(scorer: upstream.Scorer) -> None:
    """decide_scientist_now：offer 是 None（租借宝可梦都见过），不换，分是空的。"""
    assert upstream.decide_scientist_now(scorer, NOW_TEAM, FULL, 4, None) == (False, {})


def test_decide_catch_now_without_caught_returns_empty_scores(scorer: upstream.Scorer) -> None:
    """decide_catch_now：caught 是 None 时没有分，是空字典；自己和队友血量一样多不换（严格更少才换）。"""
    assert upstream.decide_catch_now(scorer, NOW_TEAM, [0.5, 0.5, 0.9, 0.9], 4, None) == (False, {})

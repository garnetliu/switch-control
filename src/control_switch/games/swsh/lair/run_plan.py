"""开局把整局算好：在大厅菜单读 seed，选首发和路线，算好每次抓到后换不换、每个研究员那里换不换（game.planned）。

之后 catch、path 照 game.planned 做：game.planned 和 game.choices 按位置一一对应，
第 len(game.choices) 项就是现在要做的这一个。路上对不上（见 decide_step）时从现在起重算后面的选择。
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from control_switch.games.swsh.lair import readers, upstream
from control_switch.games.swsh.lair.lair import Lair
from control_switch.games.swsh.lair.map import MapNode, Maps, MapType
from control_switch.games.swsh.lair.plan import Plan, positions
from control_switch.games.swsh.lair.session import LairSession
from control_switch.games.swsh.lair.snapshot import MAX_LIVES, Choice, Event


def plan_run(sw: LairSession, boss: str | None) -> None:
    """大厅菜单画完之后调：读 seed，没有锁定这张图就按 seed 把这一局要做的选择都算好、存档。

    不能读内存时什么都不算，只记一行日志。boss 是 None（选的是不指定）时首领按 seed 算。
    """
    if not sw.has_memory:
        logging.info("读不了内存，开局不算整局")
        return
    seed = readers.read_seed(sw)
    lair = Lair(sw.data, seed)
    if boss is None:
        boss = lair.boss()
        logging.info(
            f"选的是不指定，按 seed 算这一局的首领是「{sw.data.boss_pokemon()[boss].name()}」"
        )
    # 锁定了这张图并且 boss、seed 都对得上才沿用上一局的选择，否则 check_keep 会清掉旧数据
    if sw.game.check_keep(boss, seed):
        logging.info("锁定了这张图，沿用上一局的选择")
        return
    assign_lair(sw, lair)


def assign_lair(sw: LairSession, lair: Lair) -> None:
    """按 lair 算这一局的候选池、遭遇、地图类型和队友，选首发和路线，算好整局的选择，存档。

    game.candidates 是 lair 算出来的前 3 只（选宝可梦的界面上读到的不一样时，用多取随机数的 lair 再调一次）。
    """
    sw.game.rental_pool = lair.candidates()
    sw.game.candidates = lair.candidates()[:3]
    rental_pokemon = sw.data.rental_pokemon()
    sw.game.maps = Maps(
        type=cast(MapType, lair.map_type()),
        layout=lair.layout(),
        rows={
            row: [
                MapNode(
                    col=col,
                    type=rental_pokemon[encounter]["type_ids"][0],
                    encounter=encounter,
                )
                for col, encounter in enumerate(nodes)
            ]
            for row, nodes in lair.encounters().items()
        },
        route=[],
        current_index=0,
    )
    plan_route(sw, lair, (0, 1, 2))
    sw.game.save()


def plan_route(sw: LairSession, lair: Lair, starters: tuple[int, ...]) -> None:
    """在 starters 这几个候选里选首发，选路线，推一遍整局的选择，都记进这一局的状态（不存档），写日志。

    首发、路线按 upstream.py 选；队友一路上换不换、研究员给谁都从 seed 直接推。
    """
    game = sw.game
    assert game.maps is not None
    names = game.candidates
    scorer = upstream.Scorer(sw.data, game.boss)
    starter = max(starters, key=lambda index: scorer.starter_score(names[index]))
    map_type = cast(str, game.maps["type"])
    path, route_score = upstream.best_path(scorer, lair.encounters(), map_type)
    team = [names[starter], *lair.teammates(starter)]
    events = sw.data.lair_events(map_type, game.maps.get("layout"))
    walker = upstream.Walker(lair, sw.data, game.boss, path, team, events)
    choices = upstream.plan_choices(scorer, walker)
    plan = Plan(
        starter,
        path,
        tuple(walker.opponents),
        tuple(team[1:]),
        route_score,
        scorer.starter_score(names[starter]),
        0.0,
        tuple(take for event, take in choices if event == "catch"),
    )
    game.planned = choices
    _apply_plan(sw, plan)


def _apply_plan(sw: LairSession, plan: Plan) -> None:
    """把选好的首发和路线记进这一局的状态，写日志。"""
    game = sw.game
    maps = game.maps
    assert maps is not None
    game.lock_pokemon_index = plan.starter
    maps["route"] = [[0, 0], *([row, col] for row, col in plan.path), [4, 0]]
    # 战报里的「得分」记路线分；三关、首领分是旧算法的，这里不用
    game.route_score = plan.total
    game.stage_score = 0.0
    game.boss_score = 0.0
    swaps = "、".join("换" if swap else "不换" for swap in plan.swaps)
    logging.info(
        f"首发 {game.candidates[plan.starter]}（第 {plan.starter + 1} 位，首发分 {plan.stage:.2f}），"
        f"队友 {', '.join(plan.teammates)}，路线分 {plan.total:.2f}，按 seed 推的三关换法：{swaps}"
    )
    logging.info(f"整局的选择：{_choices_text(game.planned)}")
    logging.info("路线: " + " → ".join(plan.opponents))
    known = sw.data.lair_events(maps["type"], maps.get("layout"))
    seen = {position: known[position] for position in positions(plan.path) if position in known}
    logging.info(
        f"路上的事件（布局 {maps.get('layout')}）：这条路线 12 个位置里知道 {len(seen)} 个，"
        f"有事件的 { {position: events for position, events in seen.items() if events} }"
    )


def _choices_text(choices: Sequence[Choice]) -> str:
    labels = {"catch": "抓到后", "scientist": "研究员"}
    return "、".join(f"{labels[event]}{'换' if take else '不换'}" for event, take in choices)


# ---------------------------------------------------------------- 路上照着做


@dataclass(frozen=True)
class Decision:
    """路上一个决定的结果。followed 是照开局算好的做、没有重算；scores 是重算时两边的分（没有重算是空的）。"""

    take: bool
    scores: dict[str, float]
    followed: bool = False


def decide_step(
    sw: LairSession,
    event: Event,
    scorer: upstream.Scorer,
    walker: upstream.Walker,
    hps: Sequence[float],
) -> Decision:
    """现在遇到 event（"catch" 或 "scientist"），walker 停在这里，hps 是当时队伍每只的血量比例。
    照开局算好的第 len(game.choices) 项做；只改 game.planned，不记 game.choices，也不存档。

    - 这一项对得上、队伍全部满血、命数没少：照用。
    - 这一项对得上，但有一只不是满血或者命数少了：用当时的血量和命数重算这一项，
      一样就照做；不一样按重算的做，并重算后面的选择（后面的按满血算）。
    - 对不上（没有开局算好的，用完了，或者这一项的事件和实际不一样）：写日志，从现在重算。
    """
    game = sw.game
    position = len(game.choices)
    planned = game.planned[position] if position < len(game.planned) else None
    hurt = any(hp < 1.0 for hp in hps) or game.lives < MAX_LIVES
    if planned is not None and planned[0] == event and not hurt:
        return Decision(planned[1], {}, followed=True)
    decide = upstream.decide_catch if event == "catch" else upstream.decide_scientist
    take, scores = decide(scorer, walker, hps, game.lives)
    if planned is None or planned[0] != event:
        logging.warning(f"{_mismatch_text(sw, planned, event)}，从现在重算后面的选择")
    elif take != planned[1]:
        logging.info(
            f"按当前血量重算，{'换' if planned[1] else '不换'}改成{'换' if take else '不换'}，"
            "重算后面的选择"
        )
    else:
        return Decision(take, scores)
    after = walker.copy()
    if event == "catch":
        after.catch(take)
    else:
        after.scientist(take)
    game.planned = [
        *game.planned[:position],
        (event, take),
        *upstream.plan_choices(scorer, after),
    ]
    return Decision(take, scores)


def _mismatch_text(sw: LairSession, planned: Choice | None, event: Event) -> str:
    if planned is None:
        used = "已经用完" if sw.game.planned else "是空的"
        return f"开局算好的选择{used}，对不上"
    if event == "catch":
        return "开局算好的这一项是研究员，路上没遇到，对不上"
    return "开局算好的这一项是抓到，这里却遇到了研究员（路上多了一个），对不上"


def replan_from_now(sw: LairSession, scorer: upstream.Scorer, walker: upstream.Walker) -> None:
    """从 walker 停的地方起重算后面的选择，替换掉 game.planned 里从现在起的部分，已经用过的不动。"""
    position = len(sw.game.choices)
    sw.game.planned = [*sw.game.planned[:position], *upstream.plan_choices(scorer, walker)]


def current_hps(sw: LairSession, team: Sequence[str] | None = None) -> list[float]:
    """game.team（读到的实际队伍）里每只的血量比例。

    team 是算分用的队伍名字（不给就是 game.team 的名字）：同一格名字对得上才用读到的血量，
    对不上说明那一格已经换了人（比如抓完不换被队友拿走，game.team 要等下一场战斗才读到），换上来的是满血。
    队伍还没读到是空的，算分时按全部满血。
    """
    actual = sw.game.team
    if team is None:
        return [hp for _, hp in actual]
    return [
        actual[index][1] if index < len(actual) and actual[index][0] == name else 1.0
        for index, name in enumerate(team)
    ]


def hp_text(hps: Sequence[float], lives: int) -> str:
    return f"血量 {' / '.join(str(round(hp, 2)) for hp in hps)}，剩 {lives} 条命"


def walker_by_seed(sw: LairSession) -> tuple[upstream.Scorer, upstream.Walker] | None:
    """按这一局已经做过的决定（game.choices）把随机数推到现在要做决定的地方，队伍是按 seed 推出来的
    （抓完不换时被队友拿走的那只也算进去，而 game.team 要等下一场战斗开始才读到）。

    算不出来返回 None。
    """
    game = sw.game
    maps = game.maps
    if game.seed is None or game.lock_pokemon_index is None or maps is None:
        return None
    try:
        lair = Lair(sw.data, game.seed)
        path = tuple((row, col) for row, col in maps["route"][1:-1])
        events = sw.data.lair_events(maps["type"], maps.get("layout"))
        starter = game.lock_pokemon_index
        team = [game.candidates[starter], *lair.teammates(starter)]
        walker = upstream.Walker(lair, sw.data, game.boss, path, team, events)
        walker.replay(game.choices)
    except (KeyError, IndexError, ValueError) as error:
        logging.warning(f"按 seed 推队伍出错：{error!r}")
        return None
    return upstream.Scorer(sw.data, game.boss), walker


def walker_now(sw: LairSession) -> tuple[upstream.Scorer, upstream.Walker] | None:
    """walker_by_seed 推到现在，队伍换成内存里读到的实际队伍。算不出来返回 None。"""
    found = walker_by_seed(sw)
    if found is None:
        return None
    scorer, walker = found
    if sw.game.team:
        walker.team = [name for name, _ in sw.game.team]
    return scorer, walker

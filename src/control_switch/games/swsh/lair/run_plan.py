"""选首发、路线、抓到后换不换、研究员那里换不换：步骤都调这里的函数，破解和没破解怎么算由这里决定。

能读内存的机器：开局在大厅菜单读 seed，选首发和路线，算好每次抓到后换不换、每个研究员那里换不换（game.planned）。
之后 catch、path 照 game.planned 做：game.planned 和 game.choices 按位置一一对应，
第 len(game.choices) 项就是现在要做的这一个。路上对不上（见 decide_step）时从现在起重算后面的选择。

没破解的机器没有 seed，每一步按画面上读到、记进 game 的数据现算（plan_starter、plan_route_by_screen、
decide_catch、decide_scientist，算法见 upstream.py），没有开局算好的整局。选「不指定」时首领不知道是谁，
算分用的首领当成 ASSUMED_BOSS（scoring_boss），game.boss 要等第 4 场战斗读到对手才记。
"""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import cast

from control_switch.games.swsh.lair import readers, upstream
from control_switch.games.swsh.lair.lair import Lair
from control_switch.games.swsh.lair.map import MapNode, Maps, MapType
from control_switch.games.swsh.lair.map_type_reader import MapTypeReader
from control_switch.games.swsh.lair.plan import Plan, positions
from control_switch.games.swsh.lair.screen_readers import RouteMapReader, ScreenMap
from control_switch.games.swsh.lair.session import LairSession
from control_switch.games.swsh.lair.snapshot import MAX_LIVES, Choice, Event
from control_switch.games.swsh.lair.team_status import UNKNOWN_POKEMON
from control_switch.verify import ImageChecker

# 选「不指定」又读不了 seed 时，首领不知道是谁，算分当成这一只（水君）
ASSUMED_BOSS = "suicune"
# game.boss 是这个：这一局的首领还不知道（没破解、选的是「不指定」，要等第 4 场战斗读到对手）
UNKNOWN_BOSS = ""


def plan_run(sw: LairSession, boss: str | None) -> None:
    """大厅菜单画完之后调：读 seed，没有锁定这张图就按 seed 把这一局要做的选择都算好、存档。

    不能读内存时不算整局（每一步按画面现算），只记下首领（选的是不指定记成 UNKNOWN_BOSS，换了首领就清掉上一只的记录）和一行日志。
    boss 是 None（选的是不指定）时首领按 seed 算。
    """
    if not sw.has_memory:
        sw.game.switch_boss(boss or UNKNOWN_BOSS)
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


# ---------------------------------------------------------------- 首发、路线（没破解时在这里按画面选）


def scoring_boss(sw: LairSession) -> str:
    """算分用的首领：知道是谁就是 game.boss，不知道（UNKNOWN_BOSS）当成 ASSUMED_BOSS。"""
    return sw.game.boss or ASSUMED_BOSS


def plan_starter(sw: LairSession, shown: Sequence[str]) -> None:
    """选宝可梦的界面上调，shown 是读到的三只（认不出的那格是 ""）。

    能读内存的机器开局已经按 seed 选好了首发（plan_run），这里什么都不做。没破解的机器在这里按
    Scorer.starter_score 选最高的，读不出的那格跳过，三只都读不出选第一只；
    把这一局的状态换成按画面读到的：候选是 shown，选中的下标记进 lock_pokemon_index，队伍只有选中的那只（满血，
    第一场战斗开始才读到队友），整局的选择没有。
    """
    if sw.has_memory:
        return
    game = sw.game
    scorer = upstream.Scorer(sw.data, scoring_boss(sw))
    scores = {index: scorer.starter_score(name) for index, name in enumerate(shown) if name}
    index = max(scores, key=lambda key: scores[key]) if scores else 0
    game.candidates = list(shown)
    game.lock_pokemon_index = index
    game.team = [(shown[index] or UNKNOWN_POKEMON, 1.0)]
    game.planned = []
    game.rental_pool = []
    text = "、".join(
        f"{name} {scores[position]:.2f}" if position in scores else "没认出来"
        for position, name in enumerate(shown)
    )
    logging.info(
        f"按画面算首发（首领按{scoring_boss(sw)}算）：{text}；选第 {index + 1} 只"
        + ("" if scores else "（三只都没认出来）")
    )


# 开场镜头往上移动、一帧一帧交给回调看，到路线图出现为止，返回路线图出现时的那一帧（steps.join 提供）
OpeningShotScanner = Callable[[LairSession, Callable[[ImageChecker], object]], ImageChecker]


def select_route(sw: LairSession, scan_opening_shot: OpeningShotScanner) -> bool:
    """开场镜头里看画面，选这一局的路线；选了（或改了）路线返回 True，沿用原来的返回 False。

    - 能读内存、有 seed：路线在选首发时已经和首发一起定了，画面上只读地图类型对一下；
      读到的类型和 seed 算出来的不一样，按画面上的类型、首发不变重新选路线。
    - 没有 seed（没破解）：读整张路线图，按画面上每个节点的属性选（plan_route_by_screen）。
    """
    if sw.has_memory and sw.game.seed is not None:
        return _select_route_by_seed(sw, scan_opening_shot)
    reader = RouteMapReader(sw)
    scan_opening_shot(sw, reader.update)
    plan_route_by_screen(sw, reader.result())
    sw.game.save()
    return True


def _select_route_by_seed(sw: LairSession, scan_opening_shot: OpeningShotScanner) -> bool:
    reader = MapTypeReader(sw)
    seen: MapType | None = None

    def read(image: ImageChecker) -> None:
        nonlocal seen
        if seen is None:
            seen = reader.update(image)

    image = scan_opening_shot(sw, read)
    if seen is None:
        raise RuntimeError("没读到路线图类型")
    maps = sw.game.maps
    assert maps is not None
    # 每种地图类型、每个布局编号的路线图存一张，以后认图上的研究员、背包客、树果图标用
    picture = sw.config.log_dir / "maps" / f"{seen}-{maps.get('layout')}.jpg"
    if not picture.exists():
        picture.parent.mkdir(parents=True, exist_ok=True)
        image.save(str(picture))
    if seen != maps["type"]:
        logging.warning(
            f"画面上的地图类型是 {seen}，seed 算出来的是 {maps['type']}，按画面上的重新选路线"
        )
        maps["type"] = seen
        maps["route"] = []
    if maps["route"]:
        return False
    seed = sw.game.seed
    assert seed is not None and sw.game.lock_pokemon_index is not None
    lair = matching_lair(sw, seed, sw.game.candidates)
    plan_route(sw, lair, (sw.game.lock_pokemon_index,))
    sw.game.save()
    return True


def plan_route_by_screen(sw: LairSession, seen: ScreenMap) -> None:
    """没破解时开场镜头读完路线图之后调：按每个节点的属性选路线（upstream.best_type_path），
    记进 game.maps（节点的 encounter 是空的，战斗读到对手后再填；layout 没有；读到的首领属性记在 boss_type）。
    """
    game = sw.game
    scorer = upstream.Scorer(sw.data, scoring_boss(sw))
    path, score = upstream.best_type_path(scorer, seen.types, seen.type)
    game.maps = Maps(
        type=seen.type,
        layout=None,
        rows={
            row: [
                MapNode(col=col, type=type_id or "", encounter="")
                for col, type_id in enumerate(types)
            ]
            for row, types in seen.types.items()
        },
        route=[[0, 0], *([row, col] for row, col in path), [4, 0]],
        current_index=0,
        boss_type=seen.boss,
    )
    game.route_score = score
    game.stage_score = 0.0
    game.boss_score = 0.0
    logging.info(
        f"按画面算路线（首领按{scoring_boss(sw)}算）：地图类型 {seen.type}，各层属性 {seen.types}，"
        f"选了 {[list(node) for node in path]}，路线分 {score:.2f}"
    )


# ---------------------------------------------------------------- 抓到后换不换、研究员（两种机器都在这里算）


def decide_catch(sw: LairSession, caught: str | None) -> Decision:
    """换不换的界面上算抓到后自己换不换，caught 是刚抓到的那只（读不出是 None）。

    能读内存：照开局算好的做（decide_step），算不出来按不换。没破解：按画面读到的队伍、血量、命数现算
    （upstream.decide_catch_now），日志写「按画面算」。
    """
    if sw.has_memory:
        return _decide_catch_by_seed(sw, caught)
    return _decide_catch_by_screen(sw, caught)


def _decide_catch_by_seed(sw: LairSession, name: str | None) -> Decision:
    """name 是这一关抓到的那只（路线图上记着的）。

    队伍有一只不是满血或者命数少了，就用打完这一场的血量和命数重算这一项；
    对不上开局算好的，从现在重算后面的选择。算不出来（存档里没有 seed 之类）按不换。
    """
    found = walker_now(sw)
    if found is None:
        logging.warning("队伍会怎么变没算出来，按不换")
        return Decision(False, {})
    scorer, walker = found
    # 路线上记着研究员、实际却没遇到就走到了这一关：那个研究员按没有出现跳过（不用随机数）
    while walker.next_event() == "scientist":
        logging.warning("路线上记着的研究员没遇到，按没有算")
        walker.index += 1
    if walker.opponents[walker.caught] != name:
        logging.warning(f"按 seed 推的这一只是 {walker.opponents[walker.caught]}，实际是 {name}")
    hps = current_hps(sw)
    decision = decide_step(sw, "catch", scorer, walker, hps)
    state = hp_text(hps, sw.game.lives)
    take = decision.take
    if decision.followed:
        logging.info(f"{name}：按开局算好的{'换' if take else '不换'}（{state}）")
    else:
        scores = decision.scores
        logging.info(f"{name}：抓了不换 {scores['不换']:.2f}，抓了换 {scores['换']:.2f}（{state}）")
    return decision


def _decide_catch_by_screen(sw: LairSession, caught: str | None) -> Decision:
    """没破解：队伍和血量是 game.team（战斗开头和换不换的界面读到的）。自己是谁不知道时当作读不出刚抓到的。"""
    game = sw.game
    team = [name for name, _ in game.team]
    hps = current_hps(sw)
    if UNKNOWN_POKEMON in team:
        caught = None
    scorer = upstream.Scorer(sw.data, scoring_boss(sw))
    take, scores = upstream.decide_catch_now(scorer, team, hps, game.lives, caught)
    state = hp_text(hps, game.lives)
    if scores:
        logging.info(
            f"{caught}：按画面算，抓了不换 {scores['不换']:.2f}，抓了换 {scores['换']:.2f}（{state}）"
        )
    else:
        logging.info(
            f"按画面算，读不出刚抓到的是谁，自己血最少才换：{'换' if take else '不换'}（{state}）"
        )
    return Decision(take, scores)


@dataclass(frozen=True)
class ScientistChoice:
    """研究员那里的决定。who 是日志里写的「给的是哪只」是怎么来的，score_text 是日志里的分，
    own_after 是换了以后自己是谁（不换是 None），record 是要不要记进 game.choices，
    expected_team 是预期的整个队伍（按 seed 推的，下一场战斗读到队伍后核对；没有是 None）。
    """

    take: bool
    who: str
    score_text: str
    own_after: str | None
    record: bool
    expected_team: list[str] | None


def decide_scientist(sw: LairSession) -> ScientistChoice:
    """研究员问换不换的时候算换不换。

    能读内存：照开局算好的做（decide_step），给哪只按 seed 算，路线上没记着这个研究员按不换。
    没破解：给哪只看不出来，取没见过的租借宝可梦里排中间的当作给的（upstream.guess_scientist_offer），
    按画面读到的队伍现算（upstream.decide_scientist_now）；换了以后自己是谁不知道（UNKNOWN_POKEMON）。
    """
    if sw.has_memory:
        return _decide_scientist_by_seed(sw)
    return _decide_scientist_by_screen(sw)


def _decide_scientist_by_seed(sw: LairSession) -> ScientistChoice:
    """队伍有一只不是满血或者命数少了，就用上一场开始时读到的血量和命数重算这一项；
    对不上开局算好的，从现在重算后面的选择。重算和开局都按 seed 推的队伍
    （upstream.Walker.offer 算它实际给哪只，不换时可能有一个 NPC 换），不用 game.team 的名字。
    按 seed 推出的整个队伍是 expected_team。路线上没记着这个研究员的，按不换，也不记决定和预期队伍。
    """
    found = walker_by_seed(sw)
    give = None
    if found is not None:
        scorer, walker = found
        if walker.next_event() == "scientist":
            give = walker.offer()
            decision = decide_step(sw, "scientist", scorer, walker, current_hps(sw, walker.team))
            walker.scientist(decision.take)
            if decision.followed:
                score_text = "（按开局算好的）"
            elif decision.scores:
                score_text = (
                    f"（换 {decision.scores['换']:.2f}，不换 {decision.scores['不换']:.2f}）"
                )
            else:
                score_text = ""
            return ScientistChoice(
                decision.take,
                f"按 seed 算给的是 {give}",
                score_text,
                give if decision.take else None,
                True,
                list(walker.team),
            )
        logging.warning(
            "路线上没记着这个研究员，按不换（后面按 seed 推的队伍会错位）；"
            "开局算好的对不上，从现在重算后面的选择"
        )
        replan_from_now(sw, scorer, walker)
    return ScientistChoice(False, f"按 seed 算给的是 {give}", "", None, False, None)


def _decide_scientist_by_screen(sw: LairSession) -> ScientistChoice:
    game = sw.game
    team = [name for name, _ in game.team]
    if UNKNOWN_POKEMON in team:
        logging.info("按画面算：自己带的是谁还不知道，算不了换不换，按不换")
        return ScientistChoice(False, "按画面算，自己是谁还不知道", "", None, True, None)
    scorer = upstream.Scorer(sw.data, scoring_boss(sw))
    offer = upstream.guess_scientist_offer(scorer, seen_pokemon(sw))
    take, scores = upstream.decide_scientist_now(scorer, team, current_hps(sw), game.lives, offer)
    score_text = f"（换 {scores['换']:.2f}，不换 {scores['不换']:.2f}）" if scores else ""
    return ScientistChoice(
        take,
        f"按画面算，当作给的是没见过的里排中间的 {offer}",
        score_text,
        UNKNOWN_POKEMON if take else None,
        True,
        None,
    )


def seen_pokemon(sw: LairSession) -> set[str]:
    """这一局已经见过的宝可梦：选宝可梦界面上的三只、现在的队伍、抓到的、路线图上已经遇到过的对手。"""
    game = sw.game
    names = {*game.candidates, *(name for name, _ in game.team), *game.caught}
    if game.maps is not None:
        names.update(node["encounter"] for nodes in game.maps["rows"].values() for node in nodes)
    names -= {"", UNKNOWN_POKEMON}
    return names


def check_candidates(sw: LairSession, shown: list[str]) -> bool:
    """选宝可梦的界面上调，shown 是读到的三只：能读内存时核对它和开局按 seed 算的 game.candidates 一不一样，
    不一样就多取随机数重算整局（assign_lair），返回是不是沿用了锁定的这张图。
    没破解没有 seed 可核对（plan_starter 已经把候选记成读到的），返回 False。
    """
    if not sw.has_memory:
        return False
    kept = sw.game.lock_path
    if shown != sw.game.candidates:
        seed = sw.game.seed
        assert seed is not None
        logging.warning(
            f"选宝可梦界面上的三只 {shown} 和开局算的 {sw.game.candidates} 对不上，"
            "多取随机数重算整局的选择"
        )
        assign_lair(sw, matching_lair(sw, seed, shown))
        sw.game.lock_path = False
        kept = False
    return kept


def matching_lair(sw: LairSession, seed: int, shown: list[str]) -> Lair:
    """按 seed 算租借和遭遇，算出来的前 3 只租借要和选宝可梦界面上的 3 只（shown）一样。

    不一样就在开头多取 1 个随机数重算，最多多取 lair_extra_max 个；都对不上抛 RuntimeError。
    """
    tried = []
    for extra in range(sw.config.lair_extra_max + 1):
        lair = Lair(sw.data, seed, extra)
        first = lair.candidates()[:3]
        if first == shown:
            if extra:
                logging.warning(
                    f"seed {seed} 按原来的算法前 3 只租借是 {tried[0]}，界面上是 {shown}；"
                    f"开头多取 {extra} 个随机数后对上了。"
                    f"配置里的 lair_caught（已经抓到的神兽）可能少写了"
                )
            return lair
        tried.append(first)
    raise RuntimeError(
        f"seed {seed} 算出来的前 3 只租借和界面上的 {shown} 对不上，"
        f"多取 0 到 {sw.config.lair_extra_max} 个随机数依次算出 {tried}"
    )


def fill_missing_layout(sw: LairSession) -> None:
    """旧的存档里的路线图没有布局编号（锁定的图沿用存档）：能读内存时按 seed 补上。没破解算不出，不补。"""
    maps = sw.game.maps
    if (
        maps is not None
        and maps.get("layout") is None
        and sw.has_memory
        and sw.game.seed is not None
    ):
        maps["layout"] = Lair(sw.data, sw.game.seed).layout()

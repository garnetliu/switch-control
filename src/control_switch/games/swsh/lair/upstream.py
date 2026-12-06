"""选首发、路线、抓到后换不换、研究员换不换：PokemonAutomation（AutoMaxLair 的后继）的选法，对手换成按 seed 算出的实际对手。

依据和测试见 docs/调研-其他项目的算法.md（打过多次的图：同一张图里都选中了实测更好的走法；不同图之间分数不能比）。

- 相性 m(X, B) = scoring 的招式分（打出 ÷ 受到），自己用最好的招式，max(普通, (普通 + 极巨) ÷ 2)；
  队友当作「平均队友」（和上游预先算表时一样）：打出 = 自己这一招 + 3 × 全部租借宝可梦按实测出招比例的平均伤害，
  受到 = ¼ 打自己 + ¾ 打全部租借的平均；对手用极巨招式的比例按实测（GameData.max_move_rate）。
- 首发：三只里 m(X, 首领) 最高的。
- 路线：Σ (1, 2, 3) × m(第 i 层对手, 首领)，取最高。首发和路线互不影响，分开选。
- 抓到后换不换：抓了换、抓了不换（按 seed 推出实际是哪个队友换上，或者没人换）比队伍分，
  队伍分 = m(自己, 首领) + 0.5 × 三个队友的 m(队友, 首领)；一样高时不换。
  每只的相性分先乘 (血量 + 命数 − 1) ÷ 命数（上游 evaluate_hypothetical_team）；换上来的是满血的。
  开局不知道之后的血量，plan_choices 按全部满血、4 条命一次推完整局。
- 研究员：换、不换（按 seed 推出不换时可能有一个 NPC 换）两种之后的整个队伍比队伍分，换的更高才换；
  它给的那只按 seed 算（Walker.offer），不在租借宝可梦里就不换。
  （PokemonAutomation 不知道会给谁，用的是「对首领 m 排中间的那只租借」。）

没有 seed（没破解的机器）时看画面上的实际情况算，用 Scorer.team_score：
- 路线：只认节点的属性，不认是哪只（type_route_score）。上游的 type_vs_boss 是按每条路线上的属性对首领的克制算，
  这里每个节点的分是「有这个属性的租借宝可梦对首领的平均分」，再照 route_score 的权重合起来；属性没读到的节点按全部租借的平均算。
- 抓到后换不换：「不换」和「自己换成刚抓到的（满血）」两种队伍比队伍分（decide_catch_now），读不出刚抓到的是谁时自己血最少才换。
- 研究员：给的是哪只看不出来，取这一局还没见过的租借宝可梦里对首领打分排中间的那只当作给的（guess_scientist_offer），
  再和抓到后换不换一样比（decide_scientist_now）。队友会不会换人看不出来，两边都不算。

随机数的用法见 Lair.fate；研究员那里自己换的话，三个队友各抽一个之后，紧接着那个数当洗牌种子，洗出来的给自己。
路上没记录过的位置按没有事件算，那里其实有研究员或背包客的话，后面推的会错。
"""

from collections.abc import Callable, Collection, Sequence
from dataclasses import replace

from control_switch.games.swsh.field import Field
from control_switch.games.swsh.scoring import (
    DYNAMAX_HP,
    average_damage,
    damage,
    select_best_move,
    teammate_damage,
    transform_ditto,
)

from .game_data import GameData
from .lair import Lair, _first
from .plan import Path, paths, positions
from .snapshot import MAX_LIVES, Choice
from .xoroshiro import Xoroshiro


class Scorer:
    """一只首领的相性和分，算过的都缓存。"""

    def __init__(self, data: GameData, boss: str):
        self.data = data
        self.boss = boss
        self.rentals = list(data.rental_damages())
        self._matchups: dict[tuple[str, str, tuple[str, ...]], float] = {}
        self._averages: dict[tuple[str, str], float] = {}
        self._type_matchups: dict[str, float] = {}

    def matchup(self, attacker: str, defender: str, team: Sequence[str] = ()) -> float:
        """attacker 带着具体的队友 team 对 defender 的相性（选法不用，探索脚本在用）。"""
        key = (attacker, defender, tuple(team))
        if key not in self._matchups:
            a = self.data.pokemon_object(attacker)
            b = self.data.pokemon_object(defender)
            if a.name_id == "ditto":
                a = transform_ditto(a, b)
            elif b.name_id == "ditto":
                b = transform_ditto(b, a)
            mates = [self.data.pokemon_object(name) for name in team]
            rate = self.data.max_move_rate(defender)
            base = select_best_move(replace(a, dynamax=False), b, Field(), mates, rate)[2]
            dynamax = select_best_move(replace(a, dynamax=True), b, Field(), mates, rate)[2]
            self._matchups[key] = max(base, (base + dynamax) / 2)
        return self._matchups[key]

    def average_matchup(self, attacker: str, defender: str) -> float:
        """attacker 对 defender 的相性，队友当作全部租借宝可梦的平均。"""
        key = (attacker, defender)
        if key not in self._averages:
            field = Field()
            a = self.data.pokemon_object(attacker)
            b = self.data.pokemon_object(defender)
            if a.name_id == "ditto":
                a = transform_ditto(a, b)
            elif b.name_id == "ditto":
                b = transform_ditto(b, a)
            rentals = [self.data.pokemon_object(name) for name in self.rentals]
            mates = 3 * sum(teammate_damage(member, b, field) for member in rentals) / len(rentals)
            rate = self.data.max_move_rate(defender)
            regular = replace(b, dynamax=False)
            dynamaxed = replace(b, dynamax=True)
            count = min(4, len(dynamaxed.max_moves))
            to_mates = average_damage([regular], rentals, field)
            to_mates_max = average_damage([dynamaxed], rentals, field)
            scores = []
            for is_dynamax in (False, True):
                version = replace(a, dynamax=is_dynamax)
                shrink = DYNAMAX_HP if is_dynamax else 1
                to_self = (
                    sum(
                        damage(regular, index, version, field)
                        for index in range(len(regular.moves))
                    )
                    / len(regular.moves)
                    / shrink
                )
                to_self_max = (
                    sum(damage(dynamaxed, index, version, field) for index in range(count))
                    / count
                    / shrink
                )
                received = (0.25 * to_self + 0.75 * to_mates) * (1 - rate) + (
                    0.25 * to_self_max + 0.75 * to_mates_max
                ) * rate
                best = max(damage(version, index, b, field) for index in range(len(version.moves)))
                scores.append((best + mates) / received if received else 1.0)
            self._averages[key] = max(scores[0], (scores[0] + scores[1]) / 2)
        return self._averages[key]

    def type_matchup(self, type_id: str | None) -> float:
        """属性是 type_id 的节点的分：有这个属性的租借宝可梦对首领的平均分；type_id 是 None（没读到）或没有宝可梦是这个属性，
        按全部租借宝可梦的平均。
        """
        key = type_id or ""
        if key not in self._type_matchups:
            rentals = self.data.rental_pokemon()
            names = [name for name in self.rentals if type_id in rentals[name]["type_ids"]]
            scores = [self.average_matchup(name, self.boss) for name in names or self.rentals]
            self._type_matchups[key] = sum(scores) / len(scores)
        return self._type_matchups[key]

    def starter_score(self, name: str) -> float:
        return self.average_matchup(name, self.boss)

    def route_score(self, opponents: Sequence[str]) -> float:
        return sum(
            weight * self.average_matchup(name, self.boss)
            for weight, name in zip((1, 2, 3), opponents, strict=True)
        )

    def type_route_score(self, types: Sequence[str | None]) -> float:
        """只知道每一关节点的属性（没读到是 None）时的路线分：权重同 route_score，每个节点的分见 type_matchup。"""
        return sum(
            weight * self.type_matchup(type_id)
            for weight, type_id in zip((1, 2, 3), types, strict=True)
        )

    def team_score(
        self, team: Sequence[str], hps: Sequence[float] | None = None, lives: int = MAX_LIVES
    ) -> float:
        """队伍对首领的分：自己的相性 + 0.5 × 三个队友的相性（PokemonAutomation：电脑队友打五折）。

        hps 是每只的血量比例（和 team 一一对应，不传就是全部满血），lives 是剩几条命：
        每只的相性分先乘 (血量 + 命数 - 1) ÷ 命数（上游 evaluate_hypothetical_team）。
        """
        full = [1.0] * len(team)
        return sum(
            self.average_matchup(name, self.boss)
            * (1.0 if index == 0 else 0.5)
            * (hp + lives - 1)
            / lives
            for index, (name, hp) in enumerate(zip(team, hps or full, strict=True))
        )


def schedule_of(path: Path, events: dict[str, list[str]]) -> list[str]:
    """这条路线上按先后会遇到的事：catch、scientist、backpacker（树果不占随机数，不算）。"""
    schedule: list[str] = []
    for index, place in enumerate(positions(path)):
        if index and index % 2 == 0:
            schedule.append("catch")
        schedule += [event for event in events.get(place, []) if event != "berry"]
    return schedule


class Walker:
    """沿着路线一件一件推随机数和队伍：抓到一只、研究员、背包客。"""

    def __init__(
        self,
        lair: Lair,
        data: GameData,
        boss: str,
        path: Path,
        team: Sequence[str],
        events: dict[str, list[str]] | None = None,
    ):
        """events 是路上已经知道的事件（GameData.lair_events），不给就按 seed 算出的地图类型和布局取。"""
        self.data = data
        self.rows = data.lair_rows()
        encounters = lair.encounters()
        self.opponents = [encounters[str(row)][col] for row, col in path]
        if events is None:
            events = data.lair_events(lair.map_type(), lair.layout())
        self.schedule = schedule_of(path, events)
        self.rng = Xoroshiro(0)
        self.rng.s0, self.rng.s1 = lair._after
        species = data.boss_pokemon()[boss].id_num
        if any(row[2] and row[0] == species and row[4] != row[5] for row in self.rows):
            self.rng.next_u32()
        self.used = {(row[0], row[1]) for row in lair._picks()}
        self.team = list(team)
        self.index = 0
        self.caught = 0

    def copy(self) -> "Walker":
        other = object.__new__(Walker)
        other.__dict__.update(self.__dict__)
        other.rng = Xoroshiro(0)
        other.rng.s0, other.rng.s1 = self.rng.s0, self.rng.s1
        other.used = set(self.used)
        other.team = list(self.team)
        return other

    def next_event(self) -> str | None:
        return self.schedule[self.index] if self.index < len(self.schedule) else None

    def left(self) -> list[str]:
        """抓完现在这几只之后，后面还要打的对手。"""
        return self.opponents[self.caught :]

    def _wants(self) -> list[int]:
        return [member for member in range(3) if self.rng.next_u32() & 1 == 0]

    def _chosen(self, want: list[int]) -> int | None:
        while want:
            value = self.rng.draw(3)
            if value and value - 1 in want:
                return value - 1
        return None

    def catch(self, take: bool) -> None:
        """抓到下一只，自己 take 换不换。"""
        new = self.opponents[self.caught]
        self.caught += 1
        self.rng.draw(2)
        want = self._wants()
        if take:
            self.team[0] = new
        else:
            taker = self._chosen(want)
            if taker is not None:
                self.team[1 + taker] = new
        self.index += 1

    def offer(self) -> str:
        """现在遇到研究员的话，自己换会拿到哪只（不改动状态）。"""
        trial = self.copy()
        trial._wants()
        row = _first(self.rows, trial.rng.next_u32(), trial.used)
        return self.data.name_id(row[0], row[1])

    def scientist(self, take: bool) -> None:
        """研究员，自己 take 换不换。"""
        want = self._wants()
        if take:
            row = _first(self.rows, self.rng.next_u32(), self.used)
            self.used.add((row[0], row[1]))
            self.team[0] = self.data.name_id(row[0], row[1])
        else:
            member = self._chosen(want)
            if member is not None:
                row = _first(self.rows, self.rng.next_u32(), self.used)
                self.used.add((row[0], row[1]))
                self.team[1 + member] = self.data.name_id(row[0], row[1])
        self.index += 1

    def backpacker(self) -> None:
        for _ in range(3):
            self.rng.draw(4)
        self.index += 1

    def replay(self, choices: Sequence[bool]) -> None:
        """按已经做过的决定（抓到后换不换、研究员换不换，按先后）推到下一个要做决定的地方。"""
        remaining = list(choices)
        while (event := self.next_event()) is not None:
            if event == "backpacker":
                self.backpacker()
            elif not remaining:
                return
            elif event == "catch":
                self.catch(remaining.pop(0))
            else:
                self.scientist(remaining.pop(0))

    def side_events(self, decide: Callable[["Walker"], bool]) -> None:
        """推研究员、背包客，到下一次抓到或者走完为止；研究员换不换用 decide 定。"""
        while (event := self.next_event()) is not None and event != "catch":
            if event == "scientist":
                self.scientist(decide(self))
            else:
                self.backpacker()


def _after_advance(
    walker: Walker,
    advance: Callable[[Walker, bool], None],
    take: bool,
    hps: Sequence[float] | None,
) -> tuple[list[str], list[float]]:
    """walker 复制一份按 take 推一步，返回推完之后的队伍和每只的血量：哪一格换了人，那一格是满血。"""
    after = walker.copy()
    advance(after, take)
    before = hps or [1.0] * len(walker.team)
    return after.team, [
        1.0 if new != old else hp for new, old, hp in zip(after.team, walker.team, before)
    ]


def _compare_choices(
    scorer: Scorer,
    walker: Walker,
    advance: Callable[[Walker, bool], None],
    hps: Sequence[float] | None,
    lives: int,
) -> tuple[bool, dict[str, float]]:
    """walker 复制两份，advance 分别按换、不换推一步，比推完之后整个队伍的分（带血量和命数，
    换了人的那一格是满血）。返回 (换不换, {"换": 分, "不换": 分})，换的更高才换，一样高不换。"""
    scores = {
        label: scorer.team_score(*_after_advance(walker, advance, take, hps), lives)
        for label, take in (("换", True), ("不换", False))
    }
    return scores["换"] > scores["不换"], scores


def decide_scientist(
    scorer: Scorer, walker: Walker, hps: Sequence[float] | None = None, lives: int = MAX_LIVES
) -> tuple[bool, dict[str, float]]:
    """walker 停在研究员的地方：返回 (换不换, {"换": 分, "不换": 分})，比法见 _compare_choices。

    hps 是现在队伍每只的血量比例（不传是全部满血），lives 是剩几条命。
    不换时可能有一个 NPC 换，也按 seed 推出来。它给的那只不在租借宝可梦里时不换，分是空的。
    """
    if walker.offer() not in scorer.rentals:
        return False, {}
    return _compare_choices(scorer, walker, Walker.scientist, hps, lives)


def decide_catch(
    scorer: Scorer, walker: Walker, hps: Sequence[float] | None = None, lives: int = MAX_LIVES
) -> tuple[bool, dict[str, float]]:
    """walker 停在抓到下一只的地方：返回 (换不换, {"换": 分, "不换": 分})，比法见 _compare_choices。

    hps 是现在队伍每只的血量比例（不传是全部满血），lives 是剩几条命。
    不抓和抓了不换完全一样（2026-11-22 实测三局：自己不抓，队友照样拿走），所以不算这一种。
    """
    return _compare_choices(scorer, walker, Walker.catch, hps, lives)


def best_path(
    scorer: Scorer, encounters: dict[str, list[str]], map_type: str
) -> tuple[Path, float]:
    """路线分最高的路线和它的分。"""
    scored = [
        (scorer.route_score([encounters[str(row)][col] for row, col in path]), path)
        for path in paths(map_type)
    ]
    score, path = max(scored, key=lambda item: item[0])
    return path, score


def best_type_path(
    scorer: Scorer, types: dict[str, list[str | None]], map_type: str
) -> tuple[Path, float]:
    """只知道每个节点的属性时路线分最高的路线和它的分。types 是 {层号: [这一层每个节点的属性]}，没读到的是 None；
    几条路一样高取 paths 里靠前的（最左边的）。
    """
    scored = [
        (scorer.type_route_score([types[str(row)][col] for row, col in path]), path)
        for path in paths(map_type)
    ]
    score, path = max(scored, key=lambda item: item[0])
    return path, score


def _compare_new(
    scorer: Scorer, team: Sequence[str], hps: Sequence[float], lives: int, new: str
) -> tuple[bool, dict[str, float]]:
    """「不换」是现在的队伍，「换」是自己换成 new（满血）：比队伍分，换的更高才换，一样高不换。"""
    scores = {
        "不换": scorer.team_score(team, hps, lives),
        "换": scorer.team_score([new, *team[1:]], [1.0, *hps[1:]], lives),
    }
    return scores["换"] > scores["不换"], scores


def decide_catch_now(
    scorer: Scorer,
    team: Sequence[str],
    hps: Sequence[float],
    lives: int,
    caught: str | None,
) -> tuple[bool, dict[str, float]]:
    """没有 seed 时抓到后换不换：team 是现在的队伍（第一只是自己），hps 是每只的血量比例，lives 是剩几条命，
    caught 是刚抓到的那只。返回 (换不换, {"换": 分, "不换": 分})，比法见 _compare_new。

    队友会不会拿走刚抓到的看不出来，「不换」里不算。读不出刚抓到的是谁（caught 是 None）时照上游：
    自己血最少才换（血量一样多不换），分是空的。
    """
    if caught is None:
        return hps[0] < min(hps[1:]), {}
    return _compare_new(scorer, team, hps, lives, caught)


def guess_scientist_offer(scorer: Scorer, seen: Collection[str]) -> str | None:
    """研究员会给哪只：画面上不显示，照上游取没见过的租借宝可梦（不在 seen 里的）里对首领打分排中间的那只
    （按分从低到高排，取第 len ÷ 2 个，个数是偶数时取中间两只里高的）。都见过了返回 None。
    """
    unseen = sorted((name for name in scorer.rentals if name not in seen), key=scorer.starter_score)
    return unseen[len(unseen) // 2] if unseen else None


def decide_scientist_now(
    scorer: Scorer,
    team: Sequence[str],
    hps: Sequence[float],
    lives: int,
    offer: str | None,
) -> tuple[bool, dict[str, float]]:
    """没有 seed 时研究员那里换不换：offer 是当作给的那只（guess_scientist_offer），None 不换、分是空的。
    其余同 decide_catch_now（比法见 _compare_new）。
    """
    if offer is None:
        return False, {}
    return _compare_new(scorer, team, hps, lives, offer)


def plan_choices(scorer: Scorer, walker: Walker) -> list[Choice]:
    """从 walker 现在的地方一路推到最后，按上面的规则记下每个决定：遇到研究员定换不换，
    抓到一只定换不换，按先后（背包客不用决定，不记）。之后的血量不知道，按全部满血、4 条命算。
    """
    walker = walker.copy()
    choices: list[Choice] = []

    def decide_side(w: Walker) -> bool:
        take = decide_scientist(scorer, w)[0]
        choices.append(("scientist", take))
        return take

    walker.side_events(decide_side)
    while walker.next_event() == "catch":
        take, _ = decide_catch(scorer, walker)
        choices.append(("catch", take))
        walker.catch(take)
        walker.side_events(decide_side)
    return choices

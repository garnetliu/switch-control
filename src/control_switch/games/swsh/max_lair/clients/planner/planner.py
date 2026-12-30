"""Planner：算一局的路线、每只首发的分、研究员会给什么。"""

from collections.abc import Sequence

from control_switch.clients import Memory

from ...types import TYPE_NAMES, Game, MapType, Member, Node, Plan, Route, Swap, Teammate
from ..pokemon_data import PokemonData
from .lair import Encounter, Lair
from .route_map import RouteMap
from .save_flags import SaveFlags
from .scorer import Scorer
from .team_forecast import ForecastSwap, TeamForecast


class Planner:
    """算一局。boss 都是首领的 name_id，选了「不指定」、不知道是谁的是 None，算分时当成 ASSUMED_BOSS。"""

    # 不知道首领是谁时当成水君
    ASSUMED_BOSS = "suicune"

    def __init__(self, data: PokemonData):
        self._data = data

    def plan(
        self,
        seed: int,
        boss: str | None,
        players: int,
        machines: int,
        memory: Memory,
        game: Game | None,
    ) -> Plan:
        """按 seed 算好一局。

        players 是队伍里一共几个人，machines 是有几台机器，其余的位置是电脑队友。一个人打时从 memory 读还能遇到哪些首领，要知道 game 是剑还是盾；
        选「不指定」也能算出首领是谁。
        """
        # 组队时用不上还能遇到哪些首领
        legends = self._legends(memory, game) if machines == 1 else ()
        lair = Lair(self._data, seed, players, players - machines, legends)
        boss = boss or lair.unspecified_boss
        scorer = self._scorer(boss)
        route_map = RouteMap(lair.map_type)
        path = max(
            route_map.paths(),
            key=lambda path: scorer.route(self._opponents(lair, path)),
        )
        team = self._team(lair, scorer, machines)
        swaps = TeamForecast(
            self._data,
            lair,
            boss or self.ASSUMED_BOSS,
            path,
            self._data.events(lair.map_type, lair.layout),
            team,
            machines,
            route_map.forks(path),
        ).swaps(scorer)
        route = Route(
            seed=seed,
            map_type=lair.map_type,
            layout=lair.layout,
            boss_type=None,
            path=path,
            nodes=tuple(tuple(map(self._node, row)) for row in lair.encounters),
        )
        return Plan(
            boss="" if boss is None else self._name(boss),
            route=route,
            starters={self._name(name): scorer.pokemon(name) for name in lair.rentals},
            team=tuple(
                Member(position, self._name(name), hp=1.0)
                for position, name in enumerate(team, start=1)
            ),
            swaps=tuple(map(self._swap, swaps)),
        )

    def score_starters(self, boss: str | None, name_ids: Sequence[str]) -> dict[str, float]:
        """租借宝可梦 name_ids 打首领的分：中文名 → 分。"""
        scorer = self._scorer(boss)
        return {self._name(name): scorer.pokemon(name) for name in name_ids}

    def choose_path(
        self, boss: str | None, map_type: MapType, types: Sequence[Sequence[str]]
    ) -> tuple[int, ...]:
        """没有 seed 时按路线图上的属性选路线，返回三层各走第几列。

        types 是三层每个节点的属性，没读到的是空字符串。一样好的选靠左的。
        """
        scorer = self._scorer(boss)
        return max(
            RouteMap(map_type).paths(),
            key=lambda path: scorer.route_by_types(
                [row[col] for row, col in zip(types, path, strict=True)]
            ),
        )

    def swap_taker(
        self,
        boss: str | None,
        team: Sequence[Member],
        players: int,
        machines: int,
        lives: int,
        swap: Swap,
    ) -> int:
        """刚抓到的、研究员给的由谁换，返回队伍里第几个位置，从 1 开始，没有人换是 0。

        每台机器换、机器都不换让想换的电脑队友换，哪种队伍打首领的分最高选哪种，一样高机器不换。
        不知道能换上哪只的，按全部租借宝可梦的平均分算。
        team 是现在队伍里的，满 players 只时前面 machines 只是机器的；lives 是还能倒下几次。
        队伍不满 players 只（有没认出来的）、队伍里有不知道是谁的算不了，当成机器都不换。
        """
        # 位置在机器里面的，那台机器不会自己换，不算
        teammate = swap.if_skipped
        if teammate is not None and teammate.position <= machines:
            teammate = None
        skipped = 0 if teammate is None else teammate.position
        find = self._data.find_rental
        name_ids = [name_id for member in team if (name_id := find(member.pokemon)) is not None]
        if len(name_ids) != players:
            return skipped
        scorer = self._scorer(boss)
        taken = find(swap.pokemon)
        teammate_taken = None if teammate is None else find(teammate.pokemon)
        machine = scorer.best_machine(
            name_ids,
            machines,
            scorer.average if taken is None else scorer.pokemon(taken),
            None
            if teammate is None or teammate_taken is None
            else (teammate.position - 1, teammate_taken),
            [member.hp for member in team],
            lives,
        )
        return skipped if machine is None else machine + 1

    def _legends(self, memory: Memory, game: Game | None) -> tuple[str, ...]:
        """这个存档还能遇到的首领，name_id。"""
        if game is None:
            raise RuntimeError("要知道开着的是剑还是盾，才能算还能遇到哪些首领")
        return SaveFlags(memory).legends(game, self._data)

    def _scorer(self, boss: str | None) -> Scorer:
        return Scorer(self._data, boss or self.ASSUMED_BOSS)

    @staticmethod
    def _team(lair: Lair, scorer: Scorer, machines: int) -> list[str]:
        """开始时的四只：每台机器依次选看到的三只里分最高的，再加上电脑队友的。"""
        choices: list[int] = []
        starters: list[str] = []
        for _ in range(machines):
            scores = [scorer.pokemon(name) for name in lair.shown(choices)]
            choice = scores.index(max(scores))
            starters.append(lair.shown(choices)[choice])
            choices.append(choice)
        return [*starters, *lair.npc_starters(choices)]

    @staticmethod
    def _opponents(lair: Lair, path: Sequence[int]) -> tuple[str, ...]:
        return tuple(row[col].name_id for row, col in zip(lair.encounters, path, strict=True))

    def _node(self, encounter: Encounter) -> Node:
        pokemon = self._data.pokemon(encounter.name_id)
        return Node(
            shown_type=TYPE_NAMES[encounter.shown_type],
            pokemon=pokemon.name,
            types=tuple(TYPE_NAMES[name] for name in pokemon.type_ids),
        )

    def _swap(self, swap: ForecastSwap) -> Swap:
        teammate = None
        if swap.if_skipped is not None:
            position, name = swap.if_skipped
            teammate = Teammate(position, self._name(name))
        return Swap(swap.event, swap.place, self._name(swap.pokemon), teammate, swap.taker)

    def _name(self, name_id: str) -> str:
        """中文名。"""
        return self._data.pokemon(name_id).name

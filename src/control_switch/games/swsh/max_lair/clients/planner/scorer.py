"""Scorer：打一只首领时，每只宝可梦、每条路线、每个队伍有多好。"""

from collections.abc import Sequence
from dataclasses import replace
from functools import cached_property
from statistics import fmean

from ...config import MaxLairConfig
from ...types import Pokemon
from ..pokemon_data import PokemonData
from .damage import Damage


class Scorer:
    """打 boss 时的分，算法照 PokemonAutomation，依据和测试见 docs/调研-其他项目的算法.md。宝可梦都是 name_id。

    一只的分是一回合打出的伤害 ÷ 受到的伤害，自己用最好的招式；队友当成全部租借宝可梦的平均。算过的都留着。
    分只能在同一张图里比。
    """

    # 路线上第 1、2、3 个对手的分乘多少：越靠后抓到的越可能留到打首领
    _ROUTE_WEIGHTS = (1, 2, 3)
    # 电脑队友的分乘多少，机器的不打折
    _NPC_WEIGHT = 0.5
    # 极巨化之后血量是原来的几倍，实测的
    _DYNAMAX_HP = 1.9
    # 对手打自己和打队友的机会
    _HIT_SELF, _HIT_TEAMMATES = 0.25, 0.75

    def __init__(self, data: PokemonData, boss: str):
        self._data = data
        self._boss = data.pokemon(boss)
        self._scores: dict[str, float] = {}

    def pokemon(self, name_id: str) -> float:
        """这一只打首领的分。"""
        if name_id not in self._scores:
            self._scores[name_id] = self._score(self._data.pokemon(name_id))
        return self._scores[name_id]

    def route(self, opponents: Sequence[str]) -> float:
        """路上依次遇到 opponents 的路线的分。"""
        return sum(
            weight * self.pokemon(name)
            for weight, name in zip(self._ROUTE_WEIGHTS, opponents, strict=True)
        )

    def route_by_types(self, types: Sequence[str]) -> float:
        """只知道路上依次遇到的是什么属性时，路线的分。没读到属性的是空字符串。"""
        return sum(
            weight * self._type(type_id)
            for weight, type_id in zip(self._ROUTE_WEIGHTS, types, strict=True)
        )

    @cached_property
    def average(self) -> float:
        """全部租借宝可梦打首领的平均分。"""
        return fmean(map(self.pokemon, self._data.rentals))

    def best_machine(
        self,
        team: Sequence[str],
        machines: int,
        new: float,
        teammate: tuple[int, str] | None,
        hps: Sequence[float] | None = None,
        lives: int = MaxLairConfig.lives,
    ) -> int | None:
        """能换上一只分是 new 的，哪台机器换队伍的分最高，返回队伍里第几只（从 0 开始）；都不如机器不换的返回 None。

        team 前面 machines 只是机器的，后面是电脑队友的。
        teammate 是机器都不换时，换的那个电脑队友：（队伍里第几只，换上哪只），没有是 None。
        hps 是每只的血量比例，None 是全部满血，换上的都是满血；lives 是还能倒下几次。
        """
        kept = list(zip(map(self.pokemon, team), hps or [1.0] * len(team), strict=True))
        skipped = list(kept)
        if teammate is not None:
            skipped[teammate[0]] = (self.pokemon(teammate[1]), 1.0)
        scores = [
            self._team([*kept[:machine], (new, 1.0), *kept[machine + 1 :]], machines, lives)
            for machine in range(machines)
        ]
        best = max(scores)
        return scores.index(best) if best > self._team(skipped, machines, lives) else None

    def _team(self, team: Sequence[tuple[float, float]], machines: int, lives: int) -> float:
        """队伍的分，team 是每只的（分，血量比例）。还能倒下的次数越少，血量不满扣得越多。"""
        return sum(
            score * (1.0 if index < machines else self._NPC_WEIGHT) * (hp + lives - 1) / lives
            for index, (score, hp) in enumerate(team)
        )

    def _type(self, type_id: str) -> float:
        """有这个属性的租借宝可梦的平均分，没读到属性的按全部租借宝可梦平均。"""
        rentals = self._data.rentals
        names = [name for name, pokemon in rentals.items() if type_id in pokemon.type_ids]
        return fmean(self.pokemon(name) for name in names or rentals)

    @cached_property
    def _from_teammates(self) -> float:
        """三个队友一回合打出的伤害。"""
        rentals = self._data.rentals.values()
        return 3 * fmean(Damage(member, self._boss).teammate() for member in rentals)

    @cached_property
    def _to_teammates(self) -> tuple[float, float]:
        """首领没极巨化、极巨化时打队友的伤害。"""
        rentals = self._data.rentals.values()
        dynamax_boss = replace(self._boss, dynamax=True)
        return (
            fmean(Damage(self._boss, member).average() for member in rentals),
            fmean(Damage(dynamax_boss, member).average() for member in rentals),
        )

    def _score(self, own: Pokemon) -> float:
        boss = self._boss
        if own.name_id == "ditto":
            own = own.transform(boss)
        rate = self._data.max_move_rate(boss.name_id)
        dynamax_boss = replace(boss, dynamax=True)
        to_teammates, to_teammates_max = self._to_teammates

        def score(version: Pokemon, hp: float) -> float:
            """自己极巨化或者没极巨化时的分，血量是原来的 hp 倍。"""
            count = min(4, len(dynamax_boss.max_moves))
            to_self = Damage(boss, version).average() / hp
            damage_max = Damage(dynamax_boss, version)
            to_self_max = fmean(damage_max.move(index) for index in range(count)) / hp
            received = (self._HIT_SELF * to_self + self._HIT_TEAMMATES * to_teammates) * (
                1 - rate
            ) + (self._HIT_SELF * to_self_max + self._HIT_TEAMMATES * to_teammates_max) * rate
            damage = Damage(version, boss)
            best = max(damage.move(index) for index in range(len(version.moves)))
            return (best + self._from_teammates) / received if received else 1.0

        regular = score(own, 1.0)
        dynamaxed = score(replace(own, dynamax=True), self._DYNAMAX_HP)
        return max(regular, (regular + dynamaxed) / 2)

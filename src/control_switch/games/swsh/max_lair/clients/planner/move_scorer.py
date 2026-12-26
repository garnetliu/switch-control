"""MoveScorer：战斗里这一回合，自己的每个招式有多好。"""

from collections.abc import Callable, Sequence
from dataclasses import replace
from functools import cached_property
from statistics import fmean

from ...types import Field, Pokemon
from .damage import Damage


class MoveScorer:
    """own 打 opponent 时招式的分：整个队伍打出的伤害 ÷ 整个队伍受到的伤害。

    只有自己用哪个招式不一样，所以分只能在同一回合里比。
    """

    def __init__(
        self,
        own: Pokemon,
        opponent: Pokemon,
        teammates: Sequence[Sequence[Pokemon]],
        max_move_rate: float,
        field: Field,
    ):
        """own 正在极巨化的按极巨招式算；max_move_rate 是对手用极巨招式的比例。

        teammates 每个队友一组，写可能是哪几只，按这几只平均；知道是哪只的一组只有一只。
        """
        self._own = own
        self._opponent = replace(opponent, dynamax=False)
        self._dynamax_opponent = replace(opponent, dynamax=True)
        self._teammates = teammates
        self._max_move_rate = max_move_rate
        self._field = field

    def score(self, index: int) -> float:
        """用第 index 个招式的分。"""
        dealt = Damage(self._own, self._opponent, self._field).move(index) + self._from_teammates
        # 广域防守挡得住范围招式，极巨化之后用不了
        guarded = self._own.moves[index].name_id == "wide-guard" and not self._own.dynamax
        regular = self._received_guarded if guarded else self._received
        received = regular * (1 - self._max_move_rate) + self._received_max * self._max_move_rate
        return dealt / received if received else 1.0

    @cached_property
    def _from_teammates(self) -> float:
        """队友一回合打出的伤害。"""
        return sum(
            fmean(Damage(member, self._opponent, self._field).teammate() for member in group)
            for group in self._teammates
        )

    @cached_property
    def _received(self) -> float:
        """对手没极巨化时受到的伤害。"""
        return self._received_regular(guarded=False)

    @cached_property
    def _received_guarded(self) -> float:
        """对手没极巨化、自己用广域防守时受到的伤害。"""
        return self._received_regular(guarded=True)

    def _received_regular(self, *, guarded: bool) -> float:
        """对手没极巨化时受到的伤害，每个招式用的机会一样。范围招式自己和队友都打到，别的只打一个。"""
        to_self = Damage(self._opponent, self._own, self._field)
        single = self._to_teammates(lambda damage: damage.average())
        spread = self._to_teammates(lambda damage: damage.average(many_targets=True))
        received = []
        for index, move in enumerate(self._opponent.moves):
            if not move.is_spread:
                received.append(to_self.hit_one(to_self.move(index), single))
            elif not guarded:
                received.append(
                    to_self.move(index, many_targets=True) + len(self._teammates) * spread
                )
        return sum(received) / len(self._opponent.moves)

    @cached_property
    def _received_max(self) -> float:
        """对手极巨化时受到的伤害，只看前 4 个极巨招式。"""
        to_self = Damage(self._dynamax_opponent, self._own, self._field)
        to_teammates = self._to_teammates(lambda damage: damage.average(), dynamax=True)
        return to_self.hit_one(to_self.max_average(), to_teammates)

    def _to_teammates(self, damage: Callable[[Damage], float], *, dynamax: bool = False) -> float:
        """对手打一个队友的伤害，几个队友平均。"""
        opponent = self._dynamax_opponent if dynamax else self._opponent
        return fmean(
            fmean(damage(Damage(opponent, member, self._field)) for member in group)
            for group in self._teammates
        )

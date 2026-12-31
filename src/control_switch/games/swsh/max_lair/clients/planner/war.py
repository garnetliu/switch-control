"""War：一场战斗里场上的情况，和这一回合用哪个招式。"""

from collections.abc import Sequence
from dataclasses import replace

from ...types import Field, MoveChoice, Pokemon
from ..pokemon_data import PokemonData
from .move_scorer import MoveScorer


class War:
    """一场战斗，一台机器一个：自己、对手、队友、天气和场地、极巨化还剩几回合。"""

    # 极巨化持续几回合
    _DYNAMAX_TURNS = 3
    # 不知道自己是哪只时，当成有几个招式
    _MOVES = 4

    def __init__(self, data: PokemonData, own: str, teammates: Sequence[str]):
        """own、teammates 是中文名，不知道是哪只的是空的，对不上的也当成不知道。"""
        self._data = data
        self.set_team(own, teammates)
        # 对手，还没认出来是 None
        self.opponent: Pokemon | None = None
        self.field = Field()
        # 场上有化学变化气体：百变怪不会变身
        self.has_gas = False
        # 场上有无关天气、气闸特性的宝可梦：天气还在，但是没有效果
        self.weather_off = False
        # 极巨化还剩几回合，这一场还没极巨化过是 None
        self._dynamax_turns: int | None = None
        # 这一回合试过、用不了的招式
        self._blocked: set[int] = set()

    def set_team(self, own: str, teammates: Sequence[str]) -> None:
        """自己和队友换成 own、teammates：战斗开头从画面上读到队伍之后用。写法和构造时一样。"""
        self._own = self._rental(own)
        # 不知道是哪只的队友，按全部租借宝可梦平均
        everyone = tuple(self._data.rentals.values())
        self._teammates = [
            everyone if (teammate := self._rental(name)) is None else (teammate,)
            for name in teammates
        ]

    @property
    def move_count(self) -> int:
        """自己现在有几个招式。"""
        own, _ = self._fighters()
        return self._MOVES if own is None else len(own.moves)

    def start_turn(self) -> None:
        """新的一回合开始。"""
        self._blocked.clear()
        if self._dynamax_turns:
            self._dynamax_turns -= 1

    def block(self, index: int) -> None:
        """第 index 个招式这一回合用不了。"""
        self._blocked.add(index)

    def dynamax(self) -> None:
        """自己极巨化了。"""
        self._dynamax_turns = self._DYNAMAX_TURNS

    def faint(self) -> None:
        """自己倒下了，极巨化也没有了。"""
        if self._dynamax_turns:
            self._dynamax_turns = 0

    def best_move(self, selectable: Sequence[bool], can_dynamax: bool) -> MoveChoice | None:
        """分最高的招式，没有能用的返回 None。不知道自己或者对手是谁时，用第一个能用的。

        selectable 是每个招式现在能不能选（PP 用完的不能）；can_dynamax 是现在能不能极巨化，极巨化之后分更高就极巨化。
        """
        usable = [
            index for index, can in enumerate(selectable) if can and index not in self._blocked
        ]
        if not usable:
            return None
        own, opponent = self._fighters()
        if own is None or opponent is None:
            return MoveChoice(usable[0], f"第 {usable[0] + 1} 个招式", None, dynamax=False)
        dynamaxed = bool(self._dynamax_turns)
        choices = [self._best(own, opponent, usable, dynamaxed)]
        if can_dynamax and self._dynamax_turns is None:
            choices.append(replace(self._best(own, opponent, usable, True), dynamax=True))
        return max(choices, key=lambda choice: choice.score or 0.0)

    def _best(
        self, own: Pokemon, opponent: Pokemon, usable: Sequence[int], dynamaxed: bool
    ) -> MoveChoice:
        """自己极巨化或者没极巨化时，usable 里分最高的招式。"""
        scorer = MoveScorer(
            replace(own, dynamax=dynamaxed),
            opponent,
            self._teammates,
            self._data.max_move_rate(opponent.name_id),
            replace(self.field, weather=None) if self.weather_off else self.field,
        )
        scores = {index: scorer.score(index) for index in usable}
        best = max(scores, key=lambda index: scores[index])
        moves = own.max_moves if dynamaxed else own.moves
        return MoveChoice(best, moves[best].name, scores[best], dynamax=False)

    def _rental(self, name: str) -> Pokemon | None:
        """中文名是 name 的租借宝可梦，没有是 None。"""
        name_id = self._data.find_rental(name)
        return None if name_id is None else self._data.rentals[name_id]

    def _fighters(self) -> tuple[Pokemon | None, Pokemon | None]:
        """现在场上的自己和对手：百变怪一上场就变成对方。"""
        own, opponent = self._own, self.opponent
        if own is None or opponent is None or self.has_gas:
            return own, opponent
        if own.name_id == "ditto":
            return own.transform(opponent), opponent
        if opponent.name_id == "ditto":
            return own, opponent.transform(own)
        return own, opponent

"""Lair：从 seed 算出一局极巨大冒险的租借宝可梦和路线图。"""

from collections.abc import Collection, Iterator, Sequence
from typing import NamedTuple

from ...config import MaxLairConfig
from ...types import LairRow, MapType
from ..pokemon_data import PokemonData
from .xoroshiro import Xoroshiro


class Encounter(NamedTuple):
    """路线图上的一个对手。"""

    name_id: str
    # 路线图上显示的属性，数据文件里的写法
    shown_type: str


class Lair:
    """一局极巨大冒险：六只租借宝可梦、路线图的类型和三层对手、电脑队友选第几只，都由 seed 定。宝可梦都是 name_id。

    抽随机数的顺序见 docs/实测-大冒险seed.md。
    """

    # 选首发的画面上有几只
    SHOWN = 3
    # 路线图三层各有几个对手
    ROW_SIZES = (2, 4, 4)
    # 抽到 0、1、2 各是哪种路线图
    _MAP_TYPES: tuple[MapType, ...] = ("2x3", "2x2", "3x2")
    # 路上事件的布局编号最大是几
    _LAST_LAYOUT = 9

    def __init__(self, data: PokemonData, seed: int, npcs: int, legends: Sequence[str]):
        """npcs 是队伍里有几个电脑队友；legends 是这个存档还能遇到的首领，按遭遇表的顺序。"""
        self._data = data
        rng = Xoroshiro(seed)
        # 队伍里只有自己一个人时，先在还能遇到的首领里抽一只；选「不指定」打的就是它
        self.unspecified_boss = (
            legends[rng.draw(len(legends) - 1)] if npcs == MaxLairConfig.players - 1 else None
        )
        picked: list[LairRow] = []

        def pick() -> LairRow:
            row = self.shuffled_first(data, rng.next_u32(), picked)
            picked.append(row)
            return row

        for _ in range(self.SHOWN + 1):
            pick()
        # 每个电脑队友选第几只；有人选走之后补一只上来，最后一个人选走不用补
        self._npc_choices: list[int] = []
        for player in range(1, MaxLairConfig.players):
            if player >= MaxLairConfig.players - npcs:
                self._npc_choices.append(rng.draw(self.SHOWN - 1))
            if player < MaxLairConfig.players - 1:
                pick()
        self.map_type: MapType = self._MAP_TYPES[rng.draw(len(self._MAP_TYPES) - 1)]
        self.layout = rng.draw(self._LAST_LAYOUT)
        self.rentals = tuple(map(data.rental_id, picked))
        # 三层的对手
        self.encounters = tuple(
            tuple(self._encounter(pick(), rng) for _ in range(size)) for size in self.ROW_SIZES
        )
        self._picked = tuple(picked)
        self._after = rng

    def _encounter(self, row: LairRow, rng: Xoroshiro) -> Encounter:
        """抽到的对手 row。有两个属性的多抽一个随机数定图上显示哪个：偶数第一个，奇数第二个。"""
        name = self._data.rental_id(row)
        shown = rng.next_u32() & 1 if row.dual_type else 0
        return Encounter(name, self._data.pokemon(name).type_ids[shown])

    @property
    def picked(self) -> tuple[LairRow, ...]:
        """已经出现过的，后面不会再出现。"""
        return self._picked

    def after(self) -> Xoroshiro:
        """抽完路线图之后的随机数，路上的事接着往下抽。"""
        return self._after.copy()

    def shown(self, choices: Sequence[int]) -> tuple[str, ...]:
        """前面的人依次选走 choices 里的第几只之后，下一个人看到的三只。选走的那只由后面的补上。"""
        slots = list(self.rentals[: self.SHOWN])
        waiting = iter(self.rentals[self.SHOWN :])
        for choice in choices:
            slots[choice] = next(waiting)
        return tuple(slots)

    def npc_starters(self, choices: Sequence[int]) -> tuple[str, ...]:
        """人都选完（依次选了 choices 里的第几只）之后，电脑队友依次拿到的首发。"""
        taken = list(choices)
        starters: list[str] = []
        for choice in self._npc_choices:
            starters.append(self.shown(taken)[choice])
            taken.append(choice)
        return tuple(starters)

    @classmethod
    def shuffled_first(cls, data: PokemonData, seed: int, used: Collection[LairRow]) -> LairRow:
        """用 seed 把遭遇表洗一遍，取第一行不是首领、也不在 used 里的。"""
        rows = data.rows
        random = cls._mt19937(seed)
        order = list(range(len(rows)))
        for index in range(len(order)):
            left = len(order) - index - 1
            offset = next(value for number in random if (value := number & 0x1FF) <= left)
            order[index], order[index + offset] = order[index + offset], order[index]
        return next(
            row for row in map(rows.__getitem__, order) if not row.is_boss and row not in used
        )

    @staticmethod
    def _mt19937(seed: int) -> Iterator[int]:
        """MT19937 随机数，32 位。"""
        state = [seed]
        for index in range(1, 624):
            previous = state[-1]
            state.append((1812433253 * (previous ^ (previous >> 30)) + index) & 0xFFFFFFFF)
        while True:
            for index in range(624):
                y = (state[index] & 0x80000000) | (state[(index + 1) % 624] & 0x7FFFFFFF)
                state[index] = state[(index + 397) % 624] ^ (y >> 1)
                if y & 1:
                    state[index] ^= 0x9908B0DF
            for value in state:
                value ^= value >> 11
                value ^= (value << 7) & 0x9D2C5680
                value ^= (value << 15) & 0xEFC60000
                yield (value ^ (value >> 18)) & 0xFFFFFFFF

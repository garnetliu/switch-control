"""TeamForecast：按 seed 推队伍一路上怎么变，定每次换不换。"""

from collections.abc import Mapping, Sequence
from typing import NamedTuple, Self

from ...config import MaxLairConfig
from ..pokemon_data import PokemonData
from .lair import Lair
from .route_map import RouteMap
from .scorer import Scorer


class ForecastSwap(NamedTuple):
    """推出来的一次可以换的地方。宝可梦都是 name_id。"""

    # catch 是抓到一只之后，scientist 是遇到研究员
    event: str
    # 写法和 PokemonData.events 的位置一样
    place: str
    # 自己换的话换上哪只
    pokemon: str
    # 自己不换的话（第几个位置的队友，换上哪只），位置从 1 开始，1 是自己；没有队友想换是 None
    if_skipped: tuple[int, str] | None


class TeamForecast:
    """沿着一条路线往下推：抓到一只、遇到研究员时，电脑队友换不换、换成谁都由 seed 定。宝可梦都是 name_id。

    按一个人带三个电脑队友时的抽法推，和日志对过。几台机器组队时也先这样推，对不对还没在真机上核对。
    没记录过的位置当成什么都没有，那里其实有研究员或者背包客的话，后面推的会错。
    """

    _NPCS = MaxLairConfig.players - 1

    def __init__(
        self,
        data: PokemonData,
        lair: Lair,
        boss: str,
        path: tuple[int, ...],
        events: Mapping[str, list[str]],
        team: Sequence[str],
    ):
        """path 是走的路线，events 是路上的事件（见 PokemonData.events），team 是开始时的四只，第一只是自己的。"""
        self._data = data
        self._opponents = [row[col].name_id for row, col in zip(lair.encounters, path, strict=True)]
        # 依次遇到什么：（位置，事件）。树果不抽随机数，不算；打完一场是走到下一个节点之前
        self._events: list[tuple[str, str]] = []
        for index, place in enumerate(RouteMap.positions(path)):
            if index and index % 2 == 0:
                self._events.append((place, "catch"))
            self._events += [(place, event) for event in events.get(place, []) if event != "berry"]
        self._rng = lair.after()
        species = data.pokemon(boss).species
        if any(row.is_boss and row.species == species and row.dual_type for row in data.rows):
            self._rng.next_u32()
        self._used = list(lair.picked)
        self._team = list(team)

    def swaps(self, scorer: Scorer) -> tuple[ForecastSwap, ...]:
        """推到最后，返回依次抓到的和遇到的研究员。

        都按换了之后队伍的分更高才换来推，一样高不换；实际没这样换，后面的就不一样了。
        """
        swaps: list[ForecastSwap] = []
        while self._events:
            place, event = self._events[0]
            if event == "backpacker":
                self._backpacker()
                continue
            swapped, kept = self._copy(), self._copy()
            swapped._advance(True)
            member = kept._advance(False)
            if_skipped = None if member is None else (member + 1, kept._team[member])
            swaps.append(ForecastSwap(event, place, swapped._team[0], if_skipped))
            self._advance(scorer.team(swapped._team) > scorer.team(kept._team))
        return tuple(swaps)

    def _copy(self) -> Self:
        other = object.__new__(type(self))
        other.__dict__.update(self.__dict__)
        other._events = list(self._events)
        other._opponents = list(self._opponents)
        other._rng = self._rng.copy()
        other._used = list(self._used)
        other._team = list(self._team)
        return other

    def _advance(self, swap: bool) -> int | None:
        """推过下一次抓到或者研究员，返回队伍里第几只换了（从 0 开始，0 是自己），没有人换是 None。

        swap 是自己换不换。自己不换时，想换的队友里抽一个换。
        """
        caught = self._events.pop(0)[1] == "catch"
        if caught:
            # 管什么的还不知道，但是会抽
            self._rng.draw(2)
        wanting = [npc for npc in range(1, self._NPCS + 1) if self._rng.next_u32() % 2 == 0]
        member = 0 if swap else self._chosen(wanting)
        if caught:
            new = self._opponents.pop(0)
        elif member is None:
            return None
        else:
            row = Lair.shuffled_first(self._data, self._rng.next_u32(), self._used)
            self._used.append(row)
            new = self._data.rental_id(row)
        if member is not None:
            self._team[member] = new
        return member

    def _chosen(self, wanting: Sequence[int]) -> int | None:
        """想换的队友 wanting 里抽到哪个，都不想换是 None。"""
        while wanting:
            member = self._rng.draw(self._NPCS)
            if member in wanting:
                return member
        return None

    def _backpacker(self) -> None:
        """推过背包客：每个队友抽一样道具。"""
        self._events.pop(0)
        for _ in range(self._NPCS):
            self._rng.draw(4)

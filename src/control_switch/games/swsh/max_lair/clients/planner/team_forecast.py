"""TeamForecast：按 seed 推队伍一路上怎么变，定每次换不换。"""

from collections.abc import Mapping, Sequence
from typing import NamedTuple, Self

from ...types import SwapEvent
from ..pokemon_data import PokemonData
from .lair import Lair
from .route_map import RouteMap
from .scorer import Scorer


class ForecastSwap(NamedTuple):
    """推出来的一次可以换的地方。宝可梦都是 name_id。"""

    # catch 是抓到一只之后，scientist 是遇到研究员
    event: SwapEvent
    # 写法和 PokemonData.events 的位置一样
    place: str
    # 机器换的话换上哪只
    pokemon: str
    # 机器都不换的话（第几个位置的队友，换上哪只），位置从 1 开始；没有队友想换是 None
    if_skipped: tuple[int, str] | None
    # 推的时候是第几个位置换的，从 1 开始，没有人换是 0
    taker: int


class TeamForecast:
    """沿着一条路线往下推：抓到一只、遇到研究员时，电脑队友换不换、换成谁都由 seed 定。宝可梦都是 name_id。

    一台机器和几台机器组队抽的不一样，抽数的顺序见 docs/实测-大冒险seed.md。
    一台机器的和日志对过；两台机器组队的和 2026-12-26、27 的 64 局日志对过；三台、四台按两台的抽法推，没有核对过。
    没记录过的位置当成什么都没有，那里其实有研究员或者背包客的话，后面推的会错。
    """

    def __init__(
        self,
        data: PokemonData,
        lair: Lair,
        boss: str,
        path: tuple[int, ...],
        events: Mapping[str, list[str]],
        team: Sequence[str],
        machines: int,
        forks: Sequence[int],
    ):
        """path 是走的路线，events 是路上的事件（见 PokemonData.events），team 是开始时的四只，前面 machines 只是机器的。

        forks 是这条路线上三个岔路口各有几条路（见 RouteMap.forks）。
        """
        self._data = data
        self._machines = machines
        self._opponents = [row[col].name_id for row, col in zip(lair.encounters, path, strict=True)]
        # 依次遇到什么：（位置，事件）。树果不抽随机数，不算；打完一场是走到下一个节点之前；
        # 岔路口（fork）在节点上的研究员、背包客之后，只有组队时抽
        self._events: list[tuple[str, str]] = []
        for index, place in enumerate(RouteMap.positions(path)):
            is_node = index % 2 == 0
            if index and is_node:
                self._events.append((place, "catch"))
            self._events += [(place, event) for event in events.get(place, []) if event != "berry"]
            if machines > 1 and is_node and index // 2 < len(forks):
                self._events.append((place, "fork"))
        self._forks = list(forks)
        self._rng = lair.after()
        # 首领有两个属性的多用一个数。按首领自己的属性看：基格尔德在数据文件里的编号和遭遇表里的不一样，按编号查不到
        if len(data.pokemon(boss).type_ids) > 1:
            self._rng.next_u32()
        self._used = list(lair.picked)
        self._team = list(team)
        # 每次「一个座位抽一个」时是哪几个座位抽：组队时四个都抽，一台机器时只有三个电脑队友抽
        self._seats = range(0 if machines > 1 else 1, len(team))

    def swaps(self, scorer: Scorer) -> tuple[ForecastSwap, ...]:
        """推到最后，返回依次抓到的和遇到的研究员。

        机器换不换、哪台换都按队伍的分推（见 Scorer.best_machine）；实际没这样换，后面的就不一样了。
        """
        swaps: list[ForecastSwap] = []
        while self._events:
            place, event = self._events[0]
            if event == "backpacker":
                self._backpacker()
                continue
            if event == "fork":
                self._fork()
                continue
            swapped, kept = self._copy(), self._copy()
            swap, skip = swapped._advance(0), kept._advance(None)
            assert swap is not None
            pokemon = swap[1]
            if_skipped = None if skip is None else (skip[0] + 1, skip[1])
            taken = self._advance(
                scorer.best_machine(self._team, self._machines, scorer.pokemon(pokemon), skip)
            )
            swaps.append(
                ForecastSwap(
                    "catch" if event == "catch" else "scientist",
                    place,
                    pokemon,
                    if_skipped,
                    taker=0 if taken is None else taken[0] + 1,
                )
            )
        return tuple(swaps)

    def _copy(self) -> Self:
        other = object.__new__(type(self))
        other.__dict__.update(self.__dict__)
        other._events = list(self._events)
        other._forks = list(self._forks)
        other._opponents = list(self._opponents)
        other._rng = self._rng.copy()
        other._used = list(self._used)
        other._team = list(self._team)
        return other

    def _advance(self, machine: int | None) -> tuple[int, str] | None:
        """推过下一次抓到或者研究员，返回（队伍里第几只换了，换上哪只），第几只从 0 开始，没有人换是 None。

        machine 是哪台机器换，都不换是 None，这时想换的电脑队友里定一个换。
        """
        caught = self._events.pop(0)[1] == "catch"
        if caught:
            # 管什么的还不知道，但是会抽
            self._rng.draw(2)
        wanting = [seat for seat in self._wanting() if seat >= self._machines]
        if caught:
            member = self._chosen(wanting) if machine is None else machine
            new = self._opponents.pop(0)
        elif machine is None and not wanting:
            return None
        elif self._machines == 1:
            member = self._chosen(wanting) if machine is None else machine
            new = self._given()
        else:
            # 组队时研究员先定给哪只，再定给谁
            new = self._given()
            member = self._chosen(wanting) if machine is None else machine
        if member is None:
            return None
        self._team[member] = new
        return member, new

    def _wanting(self) -> list[int]:
        """每个座位抽一个数，偶数是想要，返回想要的座位。机器的座位也抽，抽了不用。"""
        return [seat for seat in self._seats if self._rng.next_u32() % 2 == 0]

    def _given(self) -> str:
        """研究员给的那只：没出现过的里面抽一只。"""
        row = Lair.shuffled_first(self._data, self._rng.next_u32(), self._used)
        self._used.append(row)
        return self._data.rental_id(row)

    def _chosen(self, wanting: Sequence[int]) -> int | None:
        """想换的电脑队友 wanting 里定哪个换，都不想换是 None。

        一台机器时反复抽座位，抽中想换的为止。组队时只有一个想换不抽，就是它；不止一个才抽一次，抽的是 wanting 里的第几个。
        """
        if not wanting:
            return None
        if self._machines == 1:
            while True:
                member = self._rng.draw(len(self._team) - 1)
                if member in wanting:
                    return member
        if len(wanting) == 1:
            return wanting[0]
        return wanting[self._rng.draw(len(wanting) - 1)]

    def _fork(self) -> None:
        """推过岔路口：每个座位抽一条路。"""
        self._events.pop(0)
        roads = self._forks.pop(0)
        for _ in self._seats:
            self._rng.draw(roads - 1)

    def _backpacker(self) -> None:
        """推过背包客：每个座位抽一样道具。"""
        self._events.pop(0)
        for _ in self._seats:
            self._rng.draw(4)

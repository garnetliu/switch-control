from typing import Literal, TypedDict

from .map import Maps

# 一局开始时有几条命
MAX_LIVES = 4

# 路上要做决定的事件：抓到一只，或者遇到研究员
Event = Literal["catch", "scientist"]
# 路上要做的一个决定：（事件，换不换）
Choice = tuple[Event, bool]


class Shiny(TypedDict):
    """刷这只 boss 以来出的一只闪光。"""

    time: str
    round: int
    stage: int
    pokemon: str


class GameStateSnapshot(TypedDict):
    """写进 YAML 的一局状态。"""

    boss: str
    lock_path: bool
    seed: int | None
    rental_pool: list[str]
    candidates: list[str]
    maps: Maps | None
    lock_pokemon_index: int | None
    lock_results: list[bool]
    path_results: list[bool]
    caught_total: int
    shinies: list[Shiny]
    dynite_ore: int
    ore_known: bool
    team: list[tuple[str, float]]
    num_caught: int
    caught: list[str]
    faints: list[int]
    fielded: list[str]
    choices: list[bool]
    planned: list[Choice]
    route_score: float
    stage_score: float
    boss_score: float
    balls: dict[str, int]
    started: float
    unspecified: bool

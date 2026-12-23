"""极巨大冒险用到的类型。"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum


class Game(StrEnum):
    """开着的是剑还是盾，值是 HOME 菜单上的名字。"""

    SWORD = "宝可梦 剑"
    SHIELD = "宝可梦 盾"


@dataclass(frozen=True)
class Round:
    """正在打的这一局，整个队伍一份。"""

    # 打到哪一步，写步骤名
    step: str
    # 打赢了几场，第 4 场是首领
    wins: int
    # 开始的时间（time.time()）
    started: float
    # 按顺序抓到了哪些宝可梦
    caught: tuple[str, ...] = ()
    # 打完的每一场倒下了几次
    faints: tuple[int, ...] = ()


@dataclass(frozen=True)
class KeepPath:
    """锁定的那张图：重启游戏后还打它。没有锁定时没有这份数据。"""

    # 首发选第几只，从 0 开始
    starter: int
    # 路线：三层各走第几列，从 0 开始
    route: tuple[int, ...]
    # 读不了内存时不知道 seed，是 None
    seed: int | None = None
    # 锁定以来每一局赢没赢
    results: tuple[bool, ...] = ()


@dataclass(frozen=True)
class Shiny:
    """出过的一只闪光。"""

    time: str
    # 第几局、第几场抓到的，都从 1 开始
    round: int
    battle: int
    pokemon: str


@dataclass(frozen=True)
class Record:
    """刷一只首领以来的战绩，整个队伍一份，换了首领从头记。"""

    boss: str
    # 每一局赢没赢
    results: tuple[bool, ...] = ()
    # 一共抓到多少只
    caught_total: int = 0
    shinies: tuple[Shiny, ...] = ()


@dataclass(frozen=True)
class Items:
    """一台机器上的极矿石和球。"""

    # 极矿石的数量，没读到过是 None
    ore: int | None = None
    # 球名 → 数量，只有读到过的
    balls: Mapping[str, int] = field(default_factory=dict)

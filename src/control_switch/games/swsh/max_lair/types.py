"""极巨大冒险用到的类型。"""

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal, NamedTuple, get_args

# 队伍用什么连接：local 本地连接，online 互联网
Connection = Literal["local", "online"]
CONNECTIONS: tuple[Connection, ...] = get_args(Connection)
# 路线图的类型，数字是第 1 层两个节点各能走到第 2 层的几个
MapType = Literal["2x2", "2x3", "3x2"]
# 路上要决定换不换的地方：抓到一只，或者遇到研究员
SwapEvent = Literal["catch", "scientist"]
# 剑盾里能用的球
BALLS = (
    "大师球", "高级球", "超级球", "精灵球", "狩猎球", "捕网球", "潜水球", "巢穴球", "重复球",
    "计时球", "豪华球", "纪念球", "黑暗球", "治愈球", "先机球", "贵重球", "速度球", "等级球",
    "诱饵球", "沉重球", "甜蜜球", "友友球", "月亮球", "竞赛球", "梦境球", "究极球",
)  # fmt: skip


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
    # 打完的每一场倒下了几次
    faints: tuple[int, ...] = ()


@dataclass(frozen=True)
class Route:
    """这一局的路线图和选的路线，整个队伍一份。宝可梦都写中文名。

    locked 是锁定了：重启游戏后还打这张图，下一局不清掉。
    """

    # 读不了内存时不知道 seed，是 None
    seed: int | None
    # 首领
    boss: str
    map_type: MapType
    # 三层各走第几列，从 0 开始
    path: tuple[int, ...]
    # 路线图上三层的对手，每层从左到右
    encounters: tuple[tuple[str, ...], ...]
    # 租借的六只：选首发的画面上是前三只，后面的是有人选走之后补上的
    rentals: tuple[str, ...]
    locked: bool = False
    # 锁定以来每一局赢没赢
    results: tuple[bool, ...] = ()

    @property
    def opponents(self) -> tuple[str, ...]:
        """选的路线上依次遇到的三只。"""
        return tuple(row[col] for row, col in zip(self.encounters, self.path, strict=True))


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

    # main.toml 里写的首领，不是实际打的：选「不指定」时是空的，每局打的首领不一样也接着记
    boss: str
    # 每一局赢没赢
    results: tuple[bool, ...] = ()
    # 一共抓到多少只
    caught_total: int = 0
    shinies: tuple[Shiny, ...] = ()


@dataclass(frozen=True)
class MachineData:
    """一台机器自己的数据。"""

    # 极矿石的数量，没读到过是 main.toml 里填的
    ore: int = 100
    # 抓 boss 用什么球，main.toml 里填的；还有几个，没读到过是 main.toml 里填的
    boss_ball: str = "究极球"
    boss_ball_count: int = 100
    # 抓普通的宝可梦用什么球、还有几个，同上
    pokemon_ball: str = "究极球"
    pokemon_ball_count: int = 100
    # 这一局的首发，中文名：按 seed 算好的，选完之后是实际选的；没算也没选是 None
    starter: str | None = None
    # 这一局算好的每抓到一只换不换，没算是空的
    swaps: tuple[bool, ...] = ()


@dataclass(frozen=True)
class Move:
    """一个招式。"""

    name_id: str
    type_id: str
    # physical、special、status
    category: str
    # 威力，变化招式和威力不固定的是 0
    base_power: float
    # 威力乘多少：打不出来、要蓄力这些
    correction: float
    accuracy: float

    @property
    def power(self) -> float:
        """修正后的威力。"""
        return self.base_power * self.correction


@dataclass(frozen=True)
class Pokemon:
    """一只租借宝可梦或者首领。name_id 是数据文件里的名字，不同样子的各一个。"""

    name_id: str
    # 中文名，同名不同样子的在后面标出来
    name: str
    # 全国图鉴的编号
    species: int
    ability: str
    # 卡片上写的名字和特性，中文，名字不带样子
    card_name: str
    ability_name: str
    type_ids: tuple[str, ...]
    level: int
    # 种族值、个体值、努力值：HP、攻击、防御、特攻、特防、速度
    base_stats: tuple[int, ...]
    ivs: tuple[int, ...]
    evs: tuple[int, ...]
    # 性格对每项能力的倍率
    nature: tuple[float, ...]
    moves: tuple[Move, ...]
    max_moves: tuple[Move, ...]
    # 正在极巨化
    dynamax: bool = False

    @property
    def stats(self) -> tuple[int, ...]:
        """能力值：HP、攻击、防御、特攻、特防、速度。"""
        hp, *others = (
            math.floor((2 * base + iv + ev // 4) * self.level / 100)
            for base, iv, ev in zip(self.base_stats, self.ivs, self.evs, strict=True)
        )
        return (
            hp + self.level + 10,
            *(
                math.floor((value + 5) * factor)
                for value, factor in zip(others, self.nature[1:], strict=True)
            ),
        )


class LairRow(NamedTuple):
    """遭遇表的一行：一只会出现的宝可梦。"""

    species: int
    form: int
    # 是不是首领
    is_boss: bool
    # 有两个属性
    dual_type: bool
    # 招式的编号
    moves: frozenset[int]

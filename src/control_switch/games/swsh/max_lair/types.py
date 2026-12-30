"""极巨大冒险用到的类型。"""

import math
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Literal, NamedTuple, get_args

# 队伍用什么连接：local 本地连接，online 互联网
Connection = Literal["local", "online"]
CONNECTIONS: tuple[Connection, ...] = get_args(Connection)
# 路线图的类型，数字是第 1 层两个节点各能走到第 2 层的几个
MapType = Literal["2x2", "2x3", "3x2"]
# 什么时候可以换宝可梦：catch 抓到一只之后，scientist 遇到研究员
SwapEvent = Literal["catch", "scientist"]
# 天气：大晴天、下雨、沙暴、冰雹
Weather = Literal["sunlight", "rain", "sandstorm", "hail"]
# 场地：电气场地、青草场地、薄雾场地、精神场地
Terrain = Literal["electric", "grassy", "misty", "psychic"]
# 宝可梦的属性：数据文件里的写法 → 中文名
TYPE_NAMES = {
    "normal": "一般", "fire": "火", "water": "水", "electric": "电", "grass": "草", "ice": "冰",
    "fighting": "格斗", "poison": "毒", "ground": "地面", "flying": "飞行", "psychic": "超能力", "bug": "虫",
    "rock": "岩石", "ghost": "幽灵", "dragon": "龙", "dark": "恶", "steel": "钢", "fairy": "妖精",
}  # fmt: skip
# 天气、场地的中文名
WEATHER_NAMES = {
    "sunlight": "大晴天",
    "rain": "下雨",
    "sandstorm": "沙暴",
    "hail": "冰雹",
}
TERRAIN_NAMES = {
    "electric": "电气场地",
    "grassy": "青草场地",
    "misty": "薄雾场地",
    "psychic": "精神场地",
}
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
class Member:
    """队伍里的一只。"""

    # 队伍里第几个位置，从 1 开始，1 是房主
    position: int
    # 是哪只宝可梦，中文名
    pokemon: str
    # 血量比例，1.0 是满血
    hp: float


@dataclass(frozen=True)
class ScientistGift:
    """路上的研究员实际给出的一只，照画面上写的记，用来核对按 seed 算的。"""

    # 在哪里，写法和 PokemonData.events 的位置一样，例如 "2-1"、"2-1>3-1"
    place: str
    # 换上哪只，中文名，不带样子；没认出来的是读到的字
    pokemon: str
    # 换给谁，训练家的名字，可能有读错的字
    trainer: str


@dataclass(frozen=True)
class Round:
    """正在打的这一局，整个队伍一份。"""

    # 打到哪一步，写步骤名
    step: str
    # 打赢了几场，第 4 场是首领
    wins: int
    # 开始的时间（time.time()）
    started: float
    # 房主在菜单里选的首领，中文名，空的是选了「不指定」
    chosen_boss: str = ""
    # 实际打的首领，中文名，空的是选了「不指定」、不知道是谁。这一局的还没定时是上一局的
    boss: str = ""
    # 队伍里有几个玩家，机器和真人都算，电脑队友不算
    player_count: int = 0
    # 每一场的对手，中文名，第 4 场是首领；战斗开头记，没认出来的是「没认出来」
    opponents: tuple[str, ...] = ()
    # 依次抓到的，中文名，没认出来的是「没认出来」
    caught: tuple[str, ...] = ()
    # 每一场倒下了几次，还没有倒下过的场次不写
    faints: tuple[int, ...] = ()
    # 每一场开头队伍里的四只，中文名，按位置排，没认出来的是「没认出来」；没读到队伍的场次是空的
    teams: tuple[tuple[str, ...], ...] = ()
    # 现在队伍里的四只，按位置排，还不知道是空的
    team: tuple[Member, ...] = ()
    # 路上的研究员依次给了哪只
    gifts: tuple[ScientistGift, ...] = ()


@dataclass(frozen=True)
class Node:
    """路线图上的一个节点。"""

    # 图上显示的属性，中文名，只显示一个；看画面没读到的是空的
    shown_type: str
    # 是哪只宝可梦，中文名，看画面读的不知道，是空的
    pokemon: str = ""
    # 这只宝可梦的全部属性，中文名，一个或者两个，不知道是哪只时是空的
    types: tuple[str, ...] = ()


@dataclass(frozen=True)
class Teammate:
    """机器都不换时，换上的那个队友。"""

    # 队伍里第几个位置，写法和 Member 的一样
    position: int
    # 换上哪只，中文名
    pokemon: str


@dataclass(frozen=True)
class Swap:
    """路上一次可以换宝可梦的地方。"""

    # 抓到一只之后，还是遇到研究员
    event: SwapEvent
    # 在哪里，写法和 PokemonData.events 的位置一样，例如 "2-1"、"2-1>3-1"
    place: str
    # 能换上哪只，中文名，不知道是空的
    pokemon: str
    # 机器都不换的话哪个队友换，没有队友想换是 None
    if_skipped: Teammate | None = None
    # 队伍里第几个位置换，从 1 开始，0 是没有人换；没记是 None，到了那里再算
    taker: int | None = None

    @property
    def taken(self) -> str:
        """记了的换法里换上的是哪只，中文名，没有人换、没记是空的。"""
        return self.pokemon_for(self.taker) if self.taker else ""

    def pokemon_for(self, taker: int) -> str:
        """第 taker 个位置换的话换上哪只，中文名，不知道是空的。"""
        teammate = self.if_skipped
        if teammate is not None and teammate.position == taker:
            return teammate.pokemon
        return self.pokemon


@dataclass(frozen=True)
class Route:
    """这一局的路线图和选的路线，整个队伍一份。"""

    # 读不了内存时不知道 seed，是 None
    seed: int | None
    map_type: MapType
    # 路上事件的布局编号，0 到 9，查 PokemonData.events 用；不知道 seed 时是 None
    layout: int | None
    # 路线图上首领的属性，看画面读的才有；按 seed 算的、没读到的是 None
    boss_type: str | None
    # 三层各走第几列，从 0 开始
    path: tuple[int, ...]
    # 路线图上三层的节点，每层从左到右
    nodes: tuple[tuple[Node, ...], ...]


class Plan(NamedTuple):
    """选首发时知道的这一局。宝可梦都写中文名。"""

    # 打的首领，空的是选了「不指定」、不知道是谁
    boss: str
    # 没有 seed 是 None
    route: Route | None
    # 租借的六只 → 打首领的分，没有 seed 是空的
    starters: dict[str, float]
    # 开始时的队伍，按位置排，没有 seed 是空的
    team: tuple[Member, ...] = ()
    # 路上依次可以换宝可梦的地方，没有 seed 是空的
    swaps: tuple[Swap, ...] = ()


class CaughtPokemon(NamedTuple):
    """一台机器在资料页上看到的一只抓到的宝可梦。"""

    # 画面上写的名字
    name: str
    is_shiny: bool
    # 资料页上星星那一块有颜色的占多少，0 到 1
    star_ratio: float


class RoundMessages(NamedTuple):
    """打完一局要发到 Discord 的。图都是 JPEG 字节。"""

    # 战报的字
    report: str
    # 每台机器最后一只在列表上的图，按队伍里的顺序
    last_lists: list[bytes]
    # 每只闪光一段：（哪台机器的第几只是闪光，它在列表上的图和资料页）
    shinies: list[tuple[str, list[bytes]]]


@dataclass(frozen=True)
class Shiny:
    """出过的一只闪光。"""

    time: str
    # 哪台机器出的，同一只在别的机器上不一定是闪光
    machine: str
    # 第几局、第几场抓到的，都从 1 开始
    round: int
    battle: int
    pokemon: str


@dataclass(frozen=True)
class Record:
    """刷一只首领以来的战绩，整个队伍一份，这一局打的和上一局不是同一只就从头记。"""

    # 用了 keep path：下一局还是上一局的路线图、首发和首领，不清掉
    keep_path: bool = False
    # 每一局赢没赢
    results: tuple[bool, ...] = ()
    # 正在用 keep path 的路线图每一局赢没赢，决定用它的那一局算第一局；没有用是空的
    path_results: tuple[bool, ...] = ()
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
    # 这一局用过哪些宝可梦，中文名，按使用的先后，第一个是首发，最后一个是现在用的；还没选首发是空的
    used_pokemon: tuple[str, ...] = ()
    # 这一局每一场这台看到了几次战斗菜单，还没打到的场次不写。用逆鳞、弹跳这类招式的下一回合不出菜单，会少一次
    turns: tuple[int, ...] = ()

    @property
    def balls(self) -> tuple[tuple[str, int], ...]:
        """抓 boss 和抓普通的宝可梦用的球，各还有几个。两个是同一种球、数量也一样时只有一个。"""
        return tuple(
            dict.fromkeys(
                (
                    (self.boss_ball, self.boss_ball_count),
                    (self.pokemon_ball, self.pokemon_ball_count),
                )
            )
        )


@dataclass(frozen=True)
class Move:
    """一个招式。"""

    name_id: str
    # 中文名
    name: str
    type_id: str
    # physical、special、status
    category: str
    # 威力，变化招式和威力不固定的是 0
    base_power: float
    # 威力乘多少：打不出来、要蓄力这些
    correction: float
    accuracy: float
    # 是不是范围招式，同时打对方全部
    is_spread: bool

    @property
    def power(self) -> float:
        """修正后的威力。"""
        return self.base_power * self.correction


@dataclass(frozen=True)
class Pokemon:
    """一只租借宝可梦或者首领。name_id 是数据文件里的名字，不同样子的各一个。"""

    name_id: str
    # 游戏里写的名字，中文，同名不同样子的在后面标出来
    name: str
    # 全国图鉴的编号
    species: int
    ability: str
    # 游戏里写的名字，中文，不带样子
    card_name: str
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

    def transform(self, target: "Pokemon") -> "Pokemon":
        """百变怪一上场就变成 target：HP 以外的能力、属性、特性、招式都照抄，招式最多 4 个。"""
        return replace(
            target,
            name_id=self.name_id,
            name=self.name,
            base_stats=(self.base_stats[0], *target.base_stats[1:]),
            moves=target.moves[:4],
            max_moves=target.max_moves[:4],
        )


@dataclass(frozen=True)
class Field:
    """战斗里场上的天气和场地，没有是 None。"""

    weather: Weather | None = None
    terrain: Terrain | None = None


@dataclass(frozen=True)
class MoveChoice:
    """这一回合用哪个招式。"""

    # 第几个招式，从 0 开始
    index: int
    # 中文名，极巨化时是极巨招式的名字；不知道自己或者对手是谁时是「第 1 个招式」
    name: str
    # 打出的伤害 ÷ 受到的伤害；不知道自己或者对手是谁、没法算的是 None
    score: float | None
    # 要不要先极巨化
    dynamax: bool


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

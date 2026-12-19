"""孵蛋刷闪用到的类型。"""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal, NamedTuple


class TeamType(StrEnum):
    """队伍是孵蛋队伍还是拿蛋用的野餐队伍，值和步骤名一样。"""

    HATCH = "hatch"
    FETCH = "fetch"


class Boxes(NamedTuple):
    """用到的三个相邻的盒子编号。"""

    # 锚点：放亲代和带队宝可梦的盒子
    anchor: int
    # 放蛋的盒子，在锚点后面
    egg: int
    # 放留下来的（闪光）的盒子，在放蛋的盒子后面
    keep: int


class Cursor(NamedTuple):
    """盒子里光标的位置。place 是 party（队伍第 row 行，col 是 0）、slots（盒子第 row 行第 col 列）、
    other（格子外面，row 是第几个：0 盒子名、1「一览」、2「搜寻」，col 是 0）。"""

    place: Literal["party", "slots", "other"]
    row: int
    col: int


class Eggs(NamedTuple):
    """盒子画面上看到的蛋。"""

    # 盒子里是蛋的格子 (行, 列)
    slots: tuple[tuple[int, int], ...]
    # 队伍里有几个蛋
    party: int


class Mon(NamedTuple):
    """盒子里读到的一只宝可梦。只读了种类和闪光时，特性、性格、判定词是空的，matched 是 None。"""

    # 种类名
    name: str
    shiny: bool
    ability: str = ""
    nature: str = ""
    # 评定页六项的判定词，顺序和 iv_target 一样
    judgements: tuple[str, ...] = ()
    # 和目标一样的，比较时从前往后比：
    # （特性和 ability_target 一样是 1，不一样或者没设置 ability_target 是 0，
    #   iv_target 里不是「最棒」的对上几项，
    #   性格和 nature_target 一样或者没设置 nature_target 是 1，不一样是 0，
    #   iv_target 里是「最棒」的对上几项）
    matched: tuple[int, int, int, int] | None = None


@dataclass
class Progress:
    """一台机器孵到哪里了，initialize 读出来，各步骤接着改。"""

    # 当前队伍是孵蛋队伍还是拿蛋的野餐队伍
    team: TeamType = TeamType.FETCH
    # 用到的三个盒子
    boxes: Boxes = field(default_factory=lambda: Boxes(-1, -1, -1))
    # 还要孵的蛋：放蛋的盒子和队伍里的蛋
    eggs: int = 0
    # 队伍里还剩几个蛋：换蛋时数出来，每孵出一个减 1
    eggs_in_party: int = 0
    # 队伍里这一批是从放蛋的盒子哪一列装出来的，孵完放回这一列；队伍里没有装着一列时是 -1
    hatch_column: int = -1

"""孵蛋刷闪用到的类型。"""

from enum import StrEnum
from typing import Literal, NamedTuple


class TeamType(StrEnum):
    """队伍是孵蛋队伍还是拿蛋用的野餐队伍，值和步骤名一样。"""

    HATCH = "hatch"
    FETCH = "fetch"


class Judgement(StrEnum):
    """评定页上的判定词和对应的个体值：最棒 31、了不起 30、非常好 26~29、相当好 16~25、一般般 1~15、也许不行 0；
    锻炼了是这一项做过极限特训。"""

    BEST = "最棒"
    FANTASTIC = "了不起"
    VERY_GOOD = "非常好"
    PRETTY_GOOD = "相当好"
    DECENT = "一般般"
    NO_GOOD = "也许不行"
    HYPER_TRAINED = "锻炼了"


class Boxes(NamedTuple):
    """用到的三个相邻盒子的名字，按这个顺序从左往右。"""

    # 锚点：放亲代和带队宝可梦的盒子
    anchor: str
    # 放蛋的盒子，在锚点后面
    egg: str
    # 放留下来的（闪光）的盒子，在放蛋的盒子后面
    keep: str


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
    judgements: tuple[Judgement, ...] = ()
    # 和目标一样的，比较时从前往后比：
    # （特性和 ability_target 一样是 1，不一样或者没设置 ability_target 是 0，
    #   iv_target 里不是「最棒」的对上几项，
    #   性格和 nature_target 一样或者没设置 nature_target 是 1，不一样是 0，
    #   iv_target 里是「最棒」的对上几项）
    matched: tuple[int, int, int, int] | None = None

    # 评定页六项的名字，顺序和 judgements 一样
    STATS = ("HP", "攻击", "防御", "特攻", "特防", "速度")

    def __str__(self) -> str:
        """日志里的写法：和默认的一样，只是判定词写成「HP 最棒 / 攻击 最棒 / ……」；只读了种类和闪光时判定词是空的。"""
        judgements = " / ".join(
            f"{stat} {judgement}"
            for stat, judgement in zip(self.STATS, self.judgements, strict=False)
        )
        return (
            f"Mon(name={self.name!r}, shiny={self.shiny}, ability={self.ability!r}, "
            f"nature={self.nature!r}, judgements=({judgements}), matched={self.matched})"
        )

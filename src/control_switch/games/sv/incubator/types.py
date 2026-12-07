"""孵蛋刷闪几个文件共用的类型。"""

from enum import StrEnum
from typing import NamedTuple


class TeamType(StrEnum):
    """队伍是孵蛋队伍还是拿蛋用的野餐队伍，值和步骤名一样。"""

    HATCH = "hatch"
    FETCH = "fetch"


class Mon(NamedTuple):
    """盒子里读到的一只宝可梦。"""

    # 种类名，蛋是「蛋」
    name: str
    # 和目标一样的：（特性和 ability_target 一样是 1 不一样是 0，没设置 ability_target 都是 0，
    # iv_target 里不是「最棒」的对上几项，性格和 nature_target 一样是 1 不一样是 0，
    # iv_target 里是「最棒」的对上几项）。比较时从前往后比；
    # 蛋、游戏里评定功能没解锁读不到是 (-1, -1, -1, -1)
    matched: tuple[int, int, int, int]
    shiny: bool
    # 性格，蛋是空的
    nature: str
    # 特性，蛋是空的
    ability: str


class Boxes(NamedTuple):
    """用到的三个相邻的盒子编号。"""

    # 锚点：放亲代和带队宝可梦的盒子
    anchor: int
    # 放蛋的盒子，在锚点后面
    egg: int
    # 放留下来的（闪光）的盒子，在放蛋的盒子后面
    keep: int


# 盒子里光标的位置：("party", 队伍第几行, 0) 或 ("slots", 行, 列)
Cursor = tuple[str, int, int]

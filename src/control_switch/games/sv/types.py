"""朱紫几个脚本共用的类型。"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class MenuCursor:
    """主菜单（按 X）里光标的位置。

    左边一列从上到下是队伍 6 格（"party"，number 0~5，没有宝可梦的格子光标停不上去）和坐骑那一格（"ride"）；
    右边一列从上到下是六行（"row"，number 0~5：包包、盒子、野餐、宝可入口站、设置、记录）和「付费新增内容」（"paid"）。
    "ride" 和 "paid" 只有一个，number 是 0。不存在的位置（比如 row 6）造不出来，抛 ValueError。
    """

    area: Literal["party", "ride", "row", "paid"]
    number: int

    def __post_init__(self) -> None:
        # 每一块最大的 number：队伍和右边的行各 6 个，坐骑、付费新增内容只有一个
        largest = {"party": 5, "row": 5, "ride": 0, "paid": 0}
        if self.area not in largest:
            raise ValueError(f"主菜单光标没有「{self.area}」这一块，只有 {'、'.join(largest)}")
        if not 0 <= self.number <= largest[self.area]:
            raise ValueError(
                f"主菜单光标的 {self.area} 只能是 0~{largest[self.area]}，不能是 {self.number}"
            )

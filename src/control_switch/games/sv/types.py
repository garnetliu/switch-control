"""朱紫几个脚本共用的类型。"""

from typing import Literal, NamedTuple


class MainMenuCursor(NamedTuple):
    """主菜单里光标的位置。side 是 left（第 0～5 行是队伍，第 6 行是坐骑）
    或 right（第 0～5 行是包包到付费新增内容之前的六行，第 6 行是「付费新增内容」）。"""

    side: Literal["left", "right"]
    row: int

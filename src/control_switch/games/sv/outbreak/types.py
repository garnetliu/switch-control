"""大量出现刷闪用到的类型。"""

from enum import Enum
from typing import NamedTuple, Self


class Region(Enum):
    """地图。值是存档里「人在哪张地图」那个块存的编号，label 是中文名，只用来写日志和报错。

    main.toml 里写成员名的小写，比如 kitakami。
    """

    label: str

    PALDEA = (0, "帕底亚")
    KITAKAMI = (1, "北上乡")
    BLUEBERRY = (2, "蓝莓学园")

    def __new__(cls, number: int, label: str) -> Self:
        region = object.__new__(cls)
        region._value_ = number
        region.label = label
        return region


class SandwichRecipe(NamedTuple):
    """自由模式做三明治用的一种馅料和几样调味料（中文名，和游戏里列表上写的一样）。"""

    filling: str
    condiments: tuple[str, ...]

"""大量出现刷闪用到的类型。"""

from enum import Enum
from typing import Self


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
